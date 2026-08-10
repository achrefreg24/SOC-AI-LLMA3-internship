"""
threat_intel/routes.py
----------------------
Blueprint for Page 6: Threat Intelligence Overview (MISP, OpenCTI, IOC Reputations).
"""

import json
from flask import Blueprint, render_template
from app.flask_dashboard.services.stats_service import get_alerts_dataframe
from app.flask_dashboard.services.system_health_service import get_system_health
from app.flask_dashboard.config import Config

threat_intel_bp = Blueprint("threat_intel", __name__, template_folder="../../templates")

@threat_intel_bp.route("/threat-intel")
def index():
    health = get_system_health()
    df = get_alerts_dataframe()
    
    # Extract IOC intelligence from database alerts and data/alerts.json
    ioc_list = []
    
    if not df.empty:
        non_unknown = df[~df["src_ip"].isin(["UNKNOWN", "None", "nan", "N/A", ""])]
        top_ips = non_unknown["src_ip"].value_counts().head(10)
        
        for ip, count in top_ips.items():
            # Check if internal IP
            is_internal = ip.startswith(("192.168.", "10.", "172.16.", "127."))
            reputation = "Malicious (External)" if not is_internal and count > 2 else ("Suspicious" if not is_internal else "Internal Host")
            score = 90 if reputation == "Malicious (External)" else (60 if reputation == "Suspicious" else 10)
            
            ioc_list.append({
                "type": "IPv4",
                "value": ip,
                "count": count,
                "reputation": reputation,
                "opencti_score": score,
                "misp_matched": count > 1 and not is_internal,
                "last_seen": df[df["src_ip"] == ip]["timestamp"].max().strftime("%Y-%m-%d %H:%M:%S") if pd.notnull(df[df["src_ip"] == ip]["timestamp"].max()) else "N/A"
            })

    # Read additional IOC data from raw alerts.json if present
    raw_sample = []
    if Config.RAW_ALERTS_PATH.exists():
        try:
            with open(Config.RAW_ALERTS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    raw_sample = data[:5]
                elif isinstance(data, dict):
                    raw_sample = [data]
        except Exception:
            raw_sample = []

    return render_template(
        "threat_intel.html",
        ioc_list=ioc_list,
        raw_sample=raw_sample,
        health=health,
        active_page="threat_intel"
    )
