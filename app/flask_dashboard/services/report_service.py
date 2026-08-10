"""
report_service.py
-----------------
Report generation service. Produces CSV dataset exports, standalone HTML reports,
and printable PDF-ready summary layouts for security executives.
"""

import io
import csv
from datetime import datetime
from app.flask_dashboard.services.stats_service import get_alerts_dataframe, get_kpi_summary

def generate_csv_report() -> str:
    """Generate CSV text string containing all processed alerts."""
    df = get_alerts_dataframe()
    if df.empty:
        return "ID,Timestamp,Source IP,Description,Rule Level,Classification,Attack Type,Confidence,MITRE Tactic,Action,Engine\n"

    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow([
        "ID", "Timestamp", "Source IP", "Description", "Rule Level",
        "AI Classification", "AI Attack Type", "Confidence (%)",
        "MITRE Tactic", "Action Executed", "Engine Used", "Alerts/Min"
    ])
    
    for _, row in df.iterrows():
        writer.writerow([
            row["id"],
            row["timestamp"].strftime("%Y-%m-%d %H:%M:%S") if pd_not_null(row["timestamp"]) else "",
            row.get("src_ip", ""),
            row.get("description", ""),
            row.get("rule_level", ""),
            row.get("ai_classification", ""),
            row.get("ai_attack_type", ""),
            row.get("ai_confidence", ""),
            row.get("mitre_tactic", ""),
            row.get("action_executed", ""),
            row.get("engine_used", ""),
            row.get("alerts_per_minute", 0)
        ])
        
    return output.getvalue()

def pd_not_null(val):
    return val is not None and str(val) != "nan" and str(val) != "NaT"

def generate_html_report() -> str:
    """Generate standalone HTML Executive Security Summary Report."""
    kpis = get_kpi_summary()
    df = get_alerts_dataframe()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    critical_rows = df[df["ai_classification"].isin(["Critical", "Critique"])].head(15) if not df.empty else []

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>SOC AI Agent — Executive Security Report</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 40px; color: #222; background: #fff; }}
        .header {{ border-bottom: 3px solid #ff4b4b; padding-bottom: 15px; margin-bottom: 30px; }}
        .header h1 {{ margin: 0; color: #111; font-size: 26px; }}
        .header p {{ margin: 5px 0 0 0; color: #666; font-size: 14px; }}
        .kpi-grid {{ display: flex; gap: 20px; margin-bottom: 30px; }}
        .kpi-card {{ flex: 1; border: 1px solid #ddd; padding: 15px; border-radius: 6px; background: #f9f9f9; text-align: center; }}
        .kpi-card .val {{ font-size: 24px; font-weight: bold; color: #ff4b4b; }}
        .kpi-card .lbl {{ font-size: 12px; color: #555; text-transform: uppercase; margin-top: 5px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 13px; }}
        th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
        th {{ background: #222; color: #fff; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        .badge-critical {{ background: #ff4b4b; color: #fff; padding: 3px 8px; border-radius: 4px; font-weight: bold; }}
        .footer {{ margin-top: 50px; font-size: 12px; color: #888; border-top: 1px solid #eee; padding-top: 15px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🛡️ SOC AI Agent — Executive Security Report</h1>
        <p>Generated on: {now_str} | Dual-Engine AI Architecture (XGBoost ML + LLaMA 3 LLM)</p>
    </div>

    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="val" style="color: #4f8ef7;">{kpis['total_alerts']}</div>
            <div class="lbl">Total Alerts Processed</div>
        </div>
        <div class="kpi-card">
            <div class="val">{kpis['critical_alerts']}</div>
            <div class="lbl">Critical Threats</div>
        </div>
        <div class="kpi-card">
            <div class="val" style="color: #ffa726;">{kpis['suspicious_alerts']}</div>
            <div class="lbl">Suspicious Events</div>
        </div>
        <div class="kpi-card">
            <div class="val" style="color: #00d26a;">{kpis['false_positives']}</div>
            <div class="lbl">False Positives (Filtered)</div>
        </div>
        <div class="kpi-card">
            <div class="val" style="color: #111;">{kpis['avg_confidence']}%</div>
            <div class="lbl">Average AI Confidence</div>
        </div>
    </div>

    <h2>🚨 Recent Critical Incident Escalations</h2>
    <table>
        <thead>
            <tr>
                <th>Timestamp</th>
                <th>Source IP</th>
                <th>Description</th>
                <th>Attack Type</th>
                <th>MITRE Tactic</th>
                <th>Action Executed</th>
            </tr>
        </thead>
        <tbody>
"""

    if not df.empty and not critical_rows.empty:
        for _, r in critical_rows.iterrows():
            html += f"""
            <tr>
                <td>{r['timestamp'].strftime("%Y-%m-%d %H:%M:%S") if pd_not_null(r['timestamp']) else ''}</td>
                <td><strong>{r.get('src_ip', '')}</strong></td>
                <td>{r.get('description', '')}</td>
                <td><span class="badge-critical">{r.get('ai_attack_type', '')}</span></td>
                <td>{r.get('mitre_tactic', '')}</td>
                <td>{r.get('action_executed', 'None')}</td>
            </tr>
            """
    else:
        html += """<tr><td colspan="6" style="text-align:center;">No critical threats logged in this window.</td></tr>"""

    html += f"""
        </tbody>
    </table>

    <div class="footer">
        SOC AI Agent Dashboard System — Dual Engine Architecture v3.0 | PostgreSQL + Ollama + ChromaDB RAG
    </div>
</body>
</html>"""

    return html
