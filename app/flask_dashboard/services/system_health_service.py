"""
system_health_service.py
------------------------
Service module to dynamically monitor and report the health of all SOC AI Agent components:
- FastAPI Gateway
- PostgreSQL Database
- Ollama LLaMA 3 LLM
- ChromaDB Vector Store
- Machine Learning Model (Engine 1)
"""

import requests
from pathlib import Path
from sqlalchemy import text
from app import database
from app.flask_dashboard.config import Config

try:
    from app.agent import rag_module
except Exception as _rag_err:
    rag_module = None


def check_fastapi() -> dict:
    try:
        r = requests.get(f"{Config.FASTAPI_URL}/health", timeout=3)
        if r.status_code == 200:
            data = r.json()
            return {
                "status": "online",
                "label": "Online",
                "badge": "success",
                "details": data
            }
        return {"status": "degraded", "label": f"HTTP {r.status_code}", "badge": "warning", "details": {}}
    except Exception as e:
        return {"status": "offline", "label": "Offline", "badge": "danger", "details": {"error": str(e)}}

def check_postgres() -> dict:
    try:
        with database.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "online", "label": "Connected", "badge": "success", "details": {"host": "localhost:5432", "db": "soc_db"}}
    except Exception as e:
        return {"status": "offline", "label": "Disconnected", "badge": "danger", "details": {"error": str(e)}}

def check_ollama() -> dict:
    try:
        r = requests.get(f"{Config.OLLAMA_URL}/api/tags", timeout=3)
        if r.status_code == 200:
            models = [m.get("name") for m in r.json().get("models", [])]
            return {
                "status": "online",
                "label": "Online",
                "badge": "success",
                "details": {"models": models}
            }
        return {"status": "degraded", "label": "Degraded", "badge": "warning", "details": {}}
    except Exception as e:
        return {"status": "offline", "label": "Offline", "badge": "danger", "details": {"error": str(e)}}

def check_chromadb() -> dict:
    try:
        if rag_module is None:
            return {"status": "offline", "label": "ChromaDB Module Missing", "badge": "danger", "details": {}}
        count = rag_module.collection.count()
        return {
            "status": "online",
            "label": f"Active ({count} playbooks)",
            "badge": "success",
            "details": {"playbook_count": count, "collection": "soc_playbooks"}
        }
    except Exception as e:
        return {"status": "offline", "label": "Error", "badge": "danger", "details": {"error": str(e)}}


def check_ml_model() -> dict:
    model_path = Config.MODELS_DIR / "model_nlp_v4.pkl"
    label_path = Config.MODELS_DIR / "label_encoder_v4.pkl"
    if model_path.exists() and label_path.exists():
        return {
            "status": "online",
            "label": "v4 Loaded",
            "badge": "success",
            "details": {"model": "model_nlp_v4.pkl", "type": "XGBoost / Random Forest + MiniLM"}
        }
    return {
        "status": "offline",
        "label": "Model Missing",
        "badge": "warning",
        "details": {"error": f"Model file not found at {model_path}"}
    }

def get_system_health() -> dict:
    """Return consolidated health status of all 5 system components."""
    fastapi_st = check_fastapi()
    postgres_st = check_postgres()
    ollama_st = check_ollama()
    chroma_st = check_chromadb()
    ml_st = check_ml_model()
    
    all_online = all(
        s["status"] == "online"
        for s in [fastapi_st, postgres_st, ollama_st, chroma_st, ml_st]
    )
    
    return {
        "overall_status": "OPERATIONAL" if all_online else "ATTENTION REQUIRED",
        "overall_badge": "success" if all_online else "warning",
        "components": {
            "fastapi": fastapi_st,
            "postgres": postgres_st,
            "ollama": ollama_st,
            "chromadb": chroma_st,
            "ml_engine": ml_st,
        }
    }
