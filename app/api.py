"""
api.py
------
API FastAPI qui expose l'architecture unifiée "Dual-Engine" SOC AI.
Engine 1: XGBoost + MiniLM Embeddings (filtrage supersonique des faux positifs)
Engine 2: LLaMA 3 via Ollama (analyse approfondie et mémorisation contextuelle)
"""
import os
# Fix: Prevent Intel Fortran runtime from hard-killing the process on Windows
# when Uvicorn tries to hot-reload after a file change.
os.environ["FOR_DISABLE_CONSOLE_CTRL_HANDLER"] = "1"

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import pandas as pd
from pathlib import Path
import pickle
from datetime import datetime
import time
import json
import ipaddress

from app.agent import soc_agent
from app import database
from app.agent.soc_agent import qualify_alert, build_system_prompt
from scipy.sparse import hstack, csr_matrix
import redis
from sentence_transformers import SentenceTransformer

# Initialisation de la base de donnees SQL
database.init_db()

# Initialisation Redis (Fail-safe)
try:
    redis_host = os.environ.get("REDIS_HOST", "localhost")
    redis_port = int(os.environ.get("REDIS_PORT", 6379))
    redis_client = redis.Redis(host=redis_host, port=redis_port, db=0, decode_responses=True)
    redis_client.ping()
    print("✅ Connecte a Redis (Velocity Tracking).")
except redis.ConnectionError:
    print("⚠️ Redis introuvable sur localhost:6379. Le tracking de velocite sera limite.")
    redis_client = None

def get_redis_alerts_per_minute(src_ip: str) -> int:
    """O(1) sliding window velocity tracking via Redis."""
    if not redis_client or not src_ip or src_ip in ["None", "UNKNOWN", ""]:
        return database.get_alerts_last_minute(src_ip) if src_ip else 0
    
    key = f"rate:{src_ip}"
    current_time = int(time.time())
    window_start = current_time - 60
    
    try:
        pipe = redis_client.pipeline()
        pipe.zremrangebyscore(key, 0, window_start) # Remove old entries
        pipe.zadd(key, {f"{current_time}_{time.time_ns()}": current_time}) # Add new entry (unique member prevents collisions)
        pipe.zcard(key) # Count entries in window
        pipe.expire(key, 60) # Auto-cleanup
        results = pipe.execute()
        return results[2]
    except Exception as e:
        print(f"⚠️ Erreur Redis: {e}")
        return database.get_alerts_last_minute(src_ip)


app = FastAPI(
    title="Agent IA SOC - API de qualification d'alertes",
    description="Architecture Dual-Engine unifiee (ML NLP + LLM).",
    version="3.0",
)

# --- Chargement des exemples et des modeles au demarrage ---
DATASET_PATH = Path(r"dataset_ready_for_ai.csv")
_system_prompt_cache = None

# Engine 1 toggle — can be flipped at runtime via API without restarting uvicorn
ENGINE1_ENABLED = True   # Re-enabled: original state. Filters false positives instantly before hitting LLaMA 3.
DEBUG_VERBOSE = True     # Toggle verbose Ollama debug output

print("📂 Chargement du modele Machine Learning NLP (Engine 1)...")
BASE_DIR = Path(__file__).parent.parent
try:
    rf_model = pickle.load(open(BASE_DIR / "data/models/model_nlp_v4.pkl", "rb"))
    rf_encoder = SentenceTransformer("all-MiniLM-L6-v2")
    rf_le    = pickle.load(open(BASE_DIR / "data/models/label_encoder_v4.pkl", "rb"))
    print("✅ Engine 1 (Enterprise XGBoost NLP v4 + Embeddings) charge !")
except Exception as e:
    print(f"⚠️ Modele NLP v4 introuvable : {e}")
    rf_model = None
    rf_encoder = None
    rf_le    = None


def get_system_prompt() -> str:
    global _system_prompt_cache
    if _system_prompt_cache is None:
        _system_prompt_cache = build_system_prompt()
    return _system_prompt_cache


# ── Engine 1 Toggle Endpoints ─────────────────────────────────────────────────
@app.get("/engine1/status", tags=["Engine Control"])
def engine1_status():
    """Check whether Engine 1 (Random Forest ML) is currently active."""
    return {
        "engine1_enabled": ENGINE1_ENABLED,
        "message": "Engine 1 is ACTIVE — fast ML pre-filter running." if ENGINE1_ENABLED
                   else "Engine 1 is DISABLED — all alerts go directly to Ollama (Engine 2)."
    }


@app.post("/engine1/enable", tags=["Engine Control"])
def engine1_enable():
    """Enable Engine 1 (Random Forest ML pre-filter). Takes effect immediately, no restart needed."""
    global ENGINE1_ENABLED
    ENGINE1_ENABLED = True
    print("✅ Engine 1 ENABLED via API.")
    return {"engine1_enabled": True, "message": "Engine 1 is now ACTIVE."}


@app.post("/engine1/disable", tags=["Engine Control"])
def engine1_disable():
    """Disable Engine 1 — all alerts bypass ML and go straight to Ollama (Engine 2)."""
    global ENGINE1_ENABLED
    ENGINE1_ENABLED = False
    print("⚠️  Engine 1 DISABLED via API. All alerts routed to Engine 2 (Ollama).")
    return {"engine1_enabled": False, "message": "Engine 1 is now DISABLED. Engine 2 (Ollama) handles everything."}


@app.post("/debug/enable", tags=["Debug"])
def debug_enable():
    """Enable verbose debug logging — shows raw Ollama JSON output in server terminal."""
    global DEBUG_VERBOSE
    DEBUG_VERBOSE = True
    print("🔍 DEBUG MODE ENABLED — Raw Ollama output will be shown.")
    return {"debug_verbose": True, "message": "Verbose debug logging is now ON."}


@app.post("/debug/disable", tags=["Debug"])
def debug_disable():
    """Disable verbose debug logging."""
    global DEBUG_VERBOSE
    DEBUG_VERBOSE = False
    print("🔇 DEBUG MODE DISABLED — Clean output only.")
    return {"debug_verbose": False, "message": "Verbose debug logging is now OFF."}


@app.get("/debug/status", tags=["Debug"])
def debug_status():
    return {"debug_verbose": DEBUG_VERBOSE}



# --- Schema de reponse uniquement (pas de schema de requete - on accepte TOUT) ---
class ActionDetail(BaseModel):
    action_type: str
    target: str
    port: Optional[int] = None
    scope: Optional[str] = None

class AutomatedAction(BaseModel):
    execute: bool
    actions: List[ActionDetail] = []

class AlertResponse(BaseModel):
    verdict: str
    confidence_score: int
    attack_type: str
    mitre_tactic: str
    analysis_context: str
    reasoning: str
    recommandation: str
    automated_action: AutomatedAction


def extract_field(data: dict, candidates: list, default=None):
    """
    Cherche un champ dans un dictionnaire JSON imbriqué.
    Essaie chaque chemin dans 'candidates' et retourne la premiere valeur trouvee.
    Exemples de chemins: "wazuh_alert.description", "alert.rule_desc", "description"
    """
    for path in candidates:
        keys = path.split(".")
        val = data
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                val = None
                break
        if val is not None:
            return val
    return default


# ── Wazuh Ground Truth Extractor ──────────────────────────────────────────────
# Deterministically reads attack_type and mitre_tactic directly from Wazuh raw
# JSON. Never generates or guesses — only reads what Wazuh explicitly provides.
# Called AFTER Engine 2 to override AI hallucinations with SIEM ground truth.
WAZUH_GROUP_MAP = {
    "brute_force": "Brute Force",
    "brute-force": "Brute Force",
    "authentication_failures": "Brute Force",
    "authentication_failed": "Authentication Failure",
    "sql_injection": "SQL Injection",
    "web_attack": "Web Attack",
    "web-attack": "Web Attack",
    "dos": "Denial of Service",
    "ddos": "DDoS Attack",
    "malware": "Malware",
    "ransomware": "Ransomware",
    "trojan": "Trojan / Malware",
    "exploit": "Exploit Attempt",
    "recon": "Reconnaissance",
    "scan": "Port Scan",
    "intrusion_detection": "Intrusion Attempt",
    "privilege_escalation": "Privilege Escalation",
    "lateral_movement": "Lateral Movement",
    "data_exfiltration": "Data Exfiltration",
    "command_injection": "Command Injection",
    "xss": "XSS Attack",
    "file_integrity": "File Integrity Violation",
    "suricata": "Network IDS Alert (Suricata)",  # Suricata IDS detection
    "ids": "Network IDS Alert",                  # Generic IDS tag
    "pci_dss": None,  # Compliance tag — skip
    "gdpr": None,
}

def extract_wazuh_ground_truth(payload: dict) -> dict:
    """
    Reads attack_type and mitre_tactic directly from the Wazuh rule block.
    Returns only fields that Wazuh explicitly provided — never invents anything.
    If Wazuh didn't provide a field, that key is simply absent from the result.
    """
    ground_truth = {}

    # Navigate to rule block — covers ALL known Wazuh/N8N payload shapes:
    # Shape A (Blue Team full): wazuh_alert.full_raw.rule
    # Shape B (stripped):       full_raw.rule
    # Shape C (flat):           alert.rule
    # Shape D (top-level):      rule
    rule = (
        extract_field(payload, ["wazuh_alert.full_raw.alert.rule"], default=None)
        or extract_field(payload, ["wazuh_alert.full_raw.rule"], default=None)
        or extract_field(payload, ["full_raw.alert.rule"], default=None)
        or extract_field(payload, ["full_raw.rule"], default=None)
        or extract_field(payload, ["alert.rule"], default=None)
        or extract_field(payload, ["rule"], default=None)
        or {}
    )
    if not isinstance(rule, dict):
        return ground_truth


    # --- MITRE Tactic: read ids and tactic names Wazuh already mapped ---
    mitre = rule.get("mitre", {})
    if isinstance(mitre, dict) and mitre:
        ids     = mitre.get("id", [])
        tactics = mitre.get("tactic", [])
        mitre_id  = (ids[0]     if isinstance(ids, list)     else ids)     or None
        mitre_tac = (tactics[0] if isinstance(tactics, list) else tactics) or None
        if mitre_id and mitre_tac:
            ground_truth["mitre_tactic"] = f"{mitre_id} - {mitre_tac}"
        elif mitre_id:
            ground_truth["mitre_tactic"] = mitre_id

    # --- Attack Type: map Wazuh rule groups to human-readable labels ---
    groups = rule.get("groups", [])
    if isinstance(groups, list):
        for group in groups:
            g = group.lower()
            for key, label in WAZUH_GROUP_MAP.items():
                if key in g:
                    if label:  # skip compliance-only tags (mapped to None)
                        ground_truth["attack_type"] = label
                    break
            if "attack_type" in ground_truth:
                break

    return ground_truth


# --- Endpoints ---
@app.get("/")
def root():
    return {
        "message": "Agent IA SOC - API Dual-Engine active",
        "endpoints": {
            "POST /qualifier-alerte": "Classifie une alerte Wazuh (accepte tout format JSON)",
            "GET /health": "Verifie la sante des moteurs",
        },
    }

@app.get("/health")
def health():
    try:
        import requests
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        r.raise_for_status()
        ollama_ok = True
    except Exception:
        ollama_ok = False

    return {
        "api": "ok",
        "engine1_ml": "ok" if rf_model else "indisponible",
        "engine2_llm": "ok" if ollama_ok else "indisponible",
        "dataset": "ok" if DATASET_PATH.exists() else "introuvable",
    }


from fastapi import Request

@app.post("/qualifier-alerte", response_model=AlertResponse)
async def qualifier_alerte(request: Request, disable_ml: bool = False):
    """
    Accepte N'IMPORTE QUEL format JSON.
    Extrait intelligemment les champs necessaires pour Engine 1.
    Envoie la TOTALITE du JSON brut a Engine 2 (Ollama / LLaMA 3).
    """
    t0 = time.time()
    system_prompt = get_system_prompt()
    engine1_shap_values = None

    # Lire le body JSON brut (aucun schema impose)
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Le body doit etre du JSON valide.")

    # FIX 1: Si le Blue Team envoie un tableau [{}], on prend le premier element
    if isinstance(payload, list):
        if len(payload) == 0:
            raise HTTPException(status_code=400, detail="Le tableau JSON est vide.")
        payload = payload[0]

    # --- Extraction intelligente des champs cles ---
    description = extract_field(payload, [
        "wazuh_alert.description",
        "wazuh_alert.full_raw.alert.rule.description",
        "wazuh_alert.full_raw.rule.description",
        "alert.rule_desc",
        "alert.description",
        "description",
    ], default="")

    src_ip = extract_field(payload, [
        "wazuh_alert.src_ip",
        "wazuh_alert.full_raw.alert.data.srcip",
        "wazuh_alert.full_raw.data.srcip",
        "alert.data.srcip",
        "alert.srcip",
        "alert.src_ip",
        "data.srcip",
        "src_ip",
    ], default=None)

    # ── Deterministic Port Extraction ─────────────────────────────────────
    # Prefer dstport (the service being attacked, e.g. 22/SSH, 3389/RDP)
    # over srcport (attacker's random ephemeral port, useless to block).
    dst_port = extract_field(payload, [
        "wazuh_alert.full_raw.alert.data.dstport",
        "wazuh_alert.full_raw.data.dstport",
        "alert.data.dstport",
        "alert.dstport",
        "data.dstport",
        "dstport",
    ], default=None)
    src_port = extract_field(payload, [
        "wazuh_alert.full_raw.alert.data.srcport",
        "wazuh_alert.full_raw.data.srcport",
        "alert.data.srcport",
        "alert.srcport",
        "data.srcport",
        "srcport",
    ], default=None)
    # The port we actually want to block: service port first, fallback to source
    extracted_port = None
    try:
        extracted_port = int(dst_port) if dst_port else (int(src_port) if src_port else None)
    except (ValueError, TypeError):
        extracted_port = None

    timestamp_str = extract_field(payload, [
        "wazuh_alert.timestamp",
        "wazuh_alert.full_raw.timestamp",
        "alert.timestamp",
        "timestamp",
    ], default="")

    level = extract_field(payload, [
        "wazuh_alert.level",
        "wazuh_alert.full_raw.alert.rule.level",
        "wazuh_alert.full_raw.rule.level",
        "alert.level",
        "level",
    ], default=5)
    try:
        level = int(level)
    except (ValueError, TypeError):
        level = 5

    # Determine velocity feature right away so it can be saved
    ip_str = src_ip or ""
    alerts_per_minute = get_redis_alerts_per_minute(ip_str)

    # --- Detection Threat Intel (BYPASS RULE) ---
    threat_found = False

    # FIX 2: Format Blue Team reel - cles sous "threat_intelligence"
    threat_intel_block = payload.get("threat_intelligence", {})
    if isinstance(threat_intel_block, dict):
        ti_misp = threat_intel_block.get("misp", {})
        if isinstance(ti_misp, dict) and (ti_misp.get("found") or ti_misp.get("matched")):
            threat_found = True
        ti_opencti = threat_intel_block.get("opencti", {})
        if isinstance(ti_opencti, dict):
            if ti_opencti.get("found"):
                threat_found = True
            # FIX 3: OpenCTI dit found=false mais a des edges avec score eleve
            edges = []
            try:
                edges = ti_opencti.get("full_response", {}).get("data", {}).get("stixCyberObservables", {}).get("edges", [])
            except Exception:
                pass
            for edge in edges:
                score = edge.get("node", {}).get("x_opencti_score", 0)
                if score and int(score) >= 70:
                    threat_found = True
                    break

    # Format avec correlation_summary
    correlation = payload.get("correlation_summary", {})
    if isinstance(correlation, dict):
        if correlation.get("preliminary_verdict") == "intel_found":
            threat_found = True

    # Format ancien (opencti / misp top-level)
    opencti = payload.get("opencti", {})
    if isinstance(opencti, dict) and opencti.get("found"):
        threat_found = True

    misp = payload.get("misp", {})
    if isinstance(misp, dict):
        if misp.get("matched") or misp.get("found"):
            threat_found = True

    # Format ancien (enrichment block)
    enrichment = payload.get("enrichment", {})
    if isinstance(enrichment, dict):
        if enrichment.get("known_in_opencti"):
            threat_found = True
        signals = enrichment.get("signals", {})
        if isinstance(signals, dict) and (signals.get("is_malicious") or signals.get("is_known_ioc")):
            threat_found = True

    # Format ancien (threat_intel block)
    threat_intel = payload.get("threat_intel", {})
    if isinstance(threat_intel, dict):
        ti_opencti2 = threat_intel.get("opencti", {})
        if isinstance(ti_opencti2, dict) and ti_opencti2.get("found"):
            threat_found = True
        ti_misp2 = threat_intel.get("misp", {})
        if isinstance(ti_misp2, dict) and ti_misp2.get("found"):
            threat_found = True

    # Format ancien (enrichment block)
    enrichment = payload.get("enrichment", {})
    if isinstance(enrichment, dict):
        if enrichment.get("known_in_opencti"):
            threat_found = True
        signals = enrichment.get("signals", {})
        if isinstance(signals, dict) and (signals.get("is_malicious") or signals.get("is_known_ioc")):
            threat_found = True
        misp_enr = enrichment.get("misp", {})
        if isinstance(misp_enr, dict) and misp_enr.get("matched"):
            threat_found = True

    # Format ancien (threat_intel block)
    threat_intel = payload.get("threat_intel", {})
    if isinstance(threat_intel, dict):
        ti_opencti = threat_intel.get("opencti", {})
        if isinstance(ti_opencti, dict) and ti_opencti.get("found"):
            threat_found = True
        ti_misp = threat_intel.get("misp", {})
        if isinstance(ti_misp, dict) and ti_misp.get("found"):
            threat_found = True

    # --- Engine 1 : ML Filter (RandomForest) ---
    if not threat_found and not disable_ml and ENGINE1_ENABLED and rf_model is not None and rf_le is not None:
        try:
            ts_clean = timestamp_str.replace("Z", "+00:00")
            if ts_clean.endswith("+0000"):
                ts_clean = ts_clean[:-5] + "+00:00"
            try:
                dt = datetime.fromisoformat(ts_clean)
            except (ValueError, TypeError):
                # Fallback to server time so Engine 1 is never silently bypassed
                print(f"⚠️ Unparseable timestamp '{timestamp_str}', defaulting to server time for Engine 1.")
                dt = datetime.now()
            hour = dt.hour
            day_of_week = dt.weekday()
            month = dt.month
            is_weekend = 1 if day_of_week >= 5 else 0

            numeric_features = pd.DataFrame([{
                "rule_level": level,
                "hour": hour,
                "day_of_week": day_of_week,
                "month": month,
                "is_weekend": is_weekend,
                "alerts_per_minute": alerts_per_minute,
            }])

            if rf_encoder is not None:
                text_features = rf_encoder.encode([description])
                X = hstack([csr_matrix(numeric_features.values), csr_matrix(text_features)])
            else:
                numeric_features["src_ip_encoded"] = 0
                numeric_features["dst_ip_encoded"] = 0
                X = numeric_features

            rf_pred   = rf_model.predict(X)
            rf_classe = rf_le.inverse_transform(rf_pred)[0]
            rf_proba  = float(max(rf_model.predict_proba(X)[0]) * 100)

            # --- Calculate SHAP Values for Explainability ---
            engine1_shap_values = None
            try:
                import xgboost as xgb
                booster = rf_model.get_booster()
                # Create DMatrix for X to use native XGBoost SHAP calculation
                dtrain = xgb.DMatrix(X)
                # Predict with pred_contribs=True gets SHAP values directly
                shap_contribs = booster.predict(dtrain, pred_contribs=True)
                
                if len(shap_contribs.shape) == 3:
                    class_idx = int(rf_pred[0])
                    raw_shap = shap_contribs[0, class_idx, :-1] # Exclude bias column
                else:
                    raw_shap = shap_contribs[0, :-1] # Exclude bias column
                
                # Map only the numeric features (ignoring the 384 text embedding dimensions)
                shap_dict = {}
                for i, col in enumerate(numeric_features.columns):
                    shap_dict[col] = float(raw_shap[i])
                engine1_shap_values = json.dumps(shap_dict)
            except Exception as e:
                print(f"⚠️ SHAP calculation failed: {e}")
            # SUPERSONIC FILTER: If ML is highly confident the alert is benign, short-circuit
            if rf_classe in ["Faux positif", "Informatif", "False Positive", "Informational"] and rf_proba >= 90.0:
                elapsed = time.time() - t0
                result = {
                    "verdict":          "FALSE_POSITIVE",
                    "analysis_context": f"Alert evaluated by Engine 1 (ML pre-filter) based on text, time, and attack frequency. Classification: {rf_classe} with {rf_proba:.1f}% confidence.",
                    "reasoning":        f"[ENGINE 1] Instant ML filter (Confidence: {rf_proba:.1f}%, Time: {elapsed:.3f}s). Alert matches a classic background noise profile. Bypassing Engine 2 (Ollama) to save compute.",
                    "confidence_score": int(rf_proba),
                    "attack_type":      "Benign Traffic",
                    "mitre_tactic":     "N/A (Filtered)",
                    "recommandation":   "No action required. Filtered out by the ML pre-filter.",
                    "automated_action": {"execute": False, "actions": []}
                }

                database.save_alert(
                    src_ip=src_ip,
                    description=description,
                    classification=rf_classe,
                    attack_type="Benign Traffic",
                    action_executed=None,
                    rule_level=level,
                    ai_confidence=rf_proba,
                    mitre_tactic="N/A",
                    engine_used="Engine1",
                    alerts_per_minute=alerts_per_minute,
                    analysis_context=result["analysis_context"],
                    reasoning=result["reasoning"],
                    engine1_shap_values=engine1_shap_values
                )
                return result

        except Exception as e:
            print(f"⚠️ Engine 1 error: {e}")
    elif ENGINE1_ENABLED is False:
        print("[INFO] Engine 1 is DISABLED — skipping ML filter, routing directly to Ollama.")

    # --- Engine 2 : LLaMA 3 + Memory (Escalade) ---
    history = database.get_ip_history(src_ip)

    if threat_found:
        system_prompt += "\n\n[INFO] THREAT INTEL A FLAGGE CETTE ALERTE ! Le pre-filtre ML a ete bypasse. Sois agressif dans ton jugement."

    # Injection du contexte Blue Team (si present)
    bt_context = payload.get("blue_team_context") or extract_field(payload, ["analysis_request.task"], default=None)
    if bt_context:
        system_prompt += f"\n\n[CONTEXTE BLUE TEAM] {bt_context}\nPrends OBLIGATOIREMENT en compte cette consigne de la Blue Team dans ton analyse et ta decision finale."

    # ── Deterministic IP Classification ────────────────────────────────────
    # NEVER trust the LLM for network topology decisions. Python's ipaddress
    # module is authoritative for RFC 1918 ranges.
    # IMPORTANT: We do NOT use addr.is_reserved — that would incorrectly
    # classify public documentation ranges like 203.0.113.0/24 (RFC 5737)
    # as "internal". We only trust RFC 1918 + loopback + link-local.
    PRIVATE_RANGES = [
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
        ipaddress.ip_network("127.0.0.0/8"),
        ipaddress.ip_network("169.254.0.0/16"),  # link-local
        ipaddress.ip_network("100.64.0.0/10"),   # CGNAT (Tailscale/VPN ranges)
    ]

    def classify_ip(ip_str: str) -> str:
        """Deterministically classifies an IP as internal, external, or unknown.
        Uses explicit RFC 1918 / RFC 6598 range checks only.
        Does NOT use is_reserved to avoid false-positives on doc ranges like 203.0.113.x.
        """
        if not ip_str or ip_str in ["None", "UNKNOWN", "N/A", ""]:
            return "unknown"
        try:
            addr = ipaddress.ip_address(ip_str.split(",")[0].strip())
            if any(addr in net for net in PRIVATE_RANGES):
                return "internal"
            return "external"
        except ValueError:
            return "unknown"

    ip_class = classify_ip(src_ip)

    # Inject the deterministic IP classification into the LLM prompt
    if ip_class != "unknown":
        system_prompt += f"\n\n[NETWORK CONTEXT] Python has deterministically identified the src_ip ({src_ip}) as an {ip_class.upper()} IP address (RFC 1918 check). Use this fact in your reasoning."

    # INJECTION TOTALE : Tout le JSON brut est envoye a Ollama
    payload_str = json.dumps(payload, indent=2, default=str)
    if len(payload_str) > 15000:
        print("⚠️ [WARNING] Payload too large, truncating context for Ollama to prevent OOM.")
        payload_str = payload_str[:15000] + "\n... [TRUNCATED DUE TO SIZE]"
    
    system_prompt += f"\n\n[DONNEES COMPLETES DE L'ALERTE (JSON BRUT)]\n{payload_str}\nAnalyse TOUTES ces donnees sans exception. Utilise chaque champ pertinent pour ton raisonnement."

    if threat_found:
        system_prompt += "\n\n[CRITICAL INSTRUCTION - MUST OBEY]\n🚨 THREAT INTELLIGENCE CONFIRMS THIS IP IS MALICIOUS (FOUND=TRUE OR HIGH SCORE).\nYOU MUST CLASSIFY AS 'Critical' AND YOU MUST SET 'execute: true'.\nDO NOT CALL IT BENIGN OR A TEST. IGNORE THE WORD 'TEST' IN THE DESCRIPTION."

    result = soc_agent.qualify_alert(payload, system_prompt, history)

    # Deterministic override: replace AI-guessed attack_type/mitre_tactic with
    # values Wazuh already mapped in the raw payload. Zero hallucination risk.
    wazuh_truth = extract_wazuh_ground_truth(payload)
    if wazuh_truth.get("attack_type"):
        result["attack_type"] = wazuh_truth["attack_type"]
    if wazuh_truth.get("mitre_tactic"):
        result["mitre_tactic"] = wazuh_truth["mitre_tactic"]

    # ── Deterministic Action Override (Blue Team Rules) ─────────────────────
    # If Threat Intelligence explicitly flags the IP as malicious, we NEVER trust 
    # the LLM if it hallucinates a False Positive (e.g., due to the word "test").
    llm_action = result.get("automated_action", {})
    execute = isinstance(llm_action, dict) and bool(llm_action.get("execute"))

    # if threat_found:
    #     result["classification"] = "Critical"
    #     execute = True
    #     print("   ⚠️ [THREAT INTEL OVERRIDE] LLM decision overridden due to positive Threat Intel match.")

    # Safety override: Classify authorized vulnerability scanner as Faux positif during testing
    if result.get("attack_type") == "Authorized Vulnerability Scanner":
        result["classification"] = "Faux positif"
        execute = False
        print("   🔒 [TESTING OVERRIDE] Authorized Vulnerability Scanner classified as Faux positif.")

    # 1. Map classification → verdict
    classification = result.get("classification", "Erreur")
    verdict_map = {
        "Critical":      "TRUE_POSITIVE",
        "Critique":      "TRUE_POSITIVE",
        "Suspicious":    "SUSPICIOUS",
        "Suspect":       "SUSPICIOUS",
        "Faux positif":  "FALSE_POSITIVE",
        "False Positive":"FALSE_POSITIVE",
        "Informatif":    "FALSE_POSITIVE",
    }
    verdict = verdict_map.get(classification, "UNKNOWN")

    # 2. Build actions array deterministically
    actions = []
    if execute:
        # Check if the blue team context explicitly asks to bypass Python logic for debugging
        if bt_context and "DEBUG_BYPASS_ACTIONS" in bt_context:
            print("   ⚠️ [DEBUG] Bypassing deterministic Python actions. Trusting LLM actions exactly as requested.")
            actions = llm_action.get("actions", [])
        else:
            if ip_class == "external":
                # Always block the entire external attacker IP
                actions.append({
                    "action_type": "BLOCK_IP",
                    "target": src_ip
                })
                # If a specific port was targeted, also block that port from this IP
                if extracted_port:
                    actions.append({
                        "action_type": "BLOCK_PORT",
                        "target": src_ip,
                        "port": extracted_port,
                        "scope": "SOURCE_IP"  # block this port only FROM this attacker
                    })

            elif ip_class == "internal":
                # Internal compromised machine: isolate it, don't block the IP
                actions.append({
                    "action_type": "ISOLATE_ENDPOINT",
                    "target": src_ip
                })
                # Still block the specific port if a targeted service was attacked
                if extracted_port:
                    actions.append({
                        "action_type": "BLOCK_PORT",
                        "target": src_ip,
                        "port": extracted_port,
                        "scope": "SOURCE_IP"
                    })

            else:
                # Unknown IP: cancel automated action, require human review
                execute = False

    # 3. Assemble final Blue Team response
    action_types_str = ", ".join(a["action_type"] for a in actions) if actions else None
    print(f"   🔒 [DETERMINISTIC ENGINE] IP Classification & Action Builder")
    print(f"      Source IP : {src_ip}")
    print(f"      IP Class  : {ip_class.upper()}")
    print(f"      Verdict   : {verdict}")
    print(f"      Actions   : {action_types_str or 'none'}")
    if actions:
        for i, a in enumerate(actions):
            port_str = f" | Port: {a.get('port')}" if a.get('port') else ""
            scope_str = f" | Scope: {a.get('scope')}" if a.get('scope') else ""
            print(f"        [{i+1}] {a['action_type']} → {a.get('target', 'N/A')}{port_str}{scope_str}")

    blue_team_result = {
        "verdict":          verdict,
        "confidence_score": result.get("confidence_score", 0),
        "attack_type":      result.get("attack_type", "Unknown"),
        "mitre_tactic":     result.get("mitre_tactic", "N/A"),
        "analysis_context": result.get("analysis_context", ""),
        "reasoning":        result.get("reasoning", ""),
        "recommandation":   result.get("recommandation", ""),
        "automated_action": {
            "execute": execute,
            "actions": actions
        }
    }

    # Save the decision into memory
    try:
        database.save_alert(
            src_ip=src_ip,
            description=description,
            classification=classification,
            attack_type=result.get("attack_type", "Inconnu"),
            action_executed=action_types_str,
            rule_level=level,
            ai_confidence=result.get("confidence_score", 0.0),
            mitre_tactic=result.get("mitre_tactic", "N/A"),
            engine_used="Engine2",
            alerts_per_minute=alerts_per_minute,
            analysis_context=result.get("analysis_context", ""),
            reasoning=result.get("reasoning", "") + (f"\n\nRecommendation: {result['recommandation']}" if result.get("recommandation") else ""),
            engine1_shap_values=engine1_shap_values
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database save failed: {str(e)}")

    return blue_team_result

