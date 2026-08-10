"""
ai_analysis/routes.py
---------------------
Blueprint for Page 3: AI Analysis Workbench.
Allows manual alert qualification testing via live LLaMA 3 & Engine 1 pipeline.
"""

import json
import requests
from flask import Blueprint, render_template, request, flash
from app.flask_dashboard.services.system_health_service import get_system_health
from app.flask_dashboard.config import Config
from app.agent import soc_agent

from sqlalchemy import create_engine, text
from app.flask_dashboard.config import Config

ai_analysis_bp = Blueprint("ai_analysis", __name__, template_folder="../../templates")

def get_recent_real_alerts():
    """Fetch 5 recent real alerts from the DB for dynamic testing."""
    engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT id, rule_level, description, src_ip, timestamp FROM alerts ORDER BY timestamp DESC LIMIT 5"))
            return [dict(row) for row in result.mappings()]
    except Exception:
        return []

@ai_analysis_bp.route("/ai-analysis", methods=["GET", "POST"])
def index():
    health = get_system_health()
    result = None
    
    # Fetch real dynamic samples from DB
    real_samples = get_recent_real_alerts()
    
    selected_sample_id = request.args.get("sample_id")
    
    # Default payload is an empty template
    payload = {
        "wazuh_alert": {
            "id": "Test",
            "level": 12,
            "description": "Describe the attack here...",
            "src_ip": "1.2.3.4",
            "timestamp": "2026-08-10T12:00:00Z"
        }
    }
    
    if selected_sample_id and real_samples:
        for s in real_samples:
            if str(s["id"]) == str(selected_sample_id):
                payload = {
                    "wazuh_alert": {
                        "id": str(s["id"]),
                        "level": int(s["rule_level"]) if s["rule_level"] else 5,
                        "description": s["description"] or "",
                        "src_ip": s["src_ip"] or "",
                        "timestamp": s["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ") if s["timestamp"] else ""
                    }
                }
                break
                
    input_json_str = json.dumps(payload, indent=2)

    if request.method == "POST":
        input_json_str = request.form.get("payload_json", "").strip()
        try:
            payload = json.loads(input_json_str)
            # Try to query via FastAPI server first, fallback to direct python qualification module
            try:
                r = requests.post(f"{Config.FASTAPI_URL}/qualifier-alerte", json=payload, timeout=10)
                if r.status_code == 200:
                    result = r.json()
                else:
                    flash(f"FastAPI returned HTTP {r.status_code}. Falling back to direct Python AI driver.", "warning")
                    result = soc_agent.qualify_alert(payload, soc_agent.build_system_prompt())
            except Exception:
                result = soc_agent.qualify_alert(payload, soc_agent.build_system_prompt())
                
            flash("Alert analyzed successfully!", "success")
        except json.JSONDecodeError as e:
            flash(f"Invalid JSON format: {e}", "danger")
        except Exception as e:
            flash(f"Error during AI analysis: {e}", "danger")

    return render_template(
        "ai_analysis.html",
        input_json_str=input_json_str,
        result=result,
        health=health,
        real_samples=real_samples,
        active_page="ai_analysis"
    )
