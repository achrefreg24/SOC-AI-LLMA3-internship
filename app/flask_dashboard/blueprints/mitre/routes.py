"""
mitre/routes.py
---------------
Blueprint for Page 5: MITRE ATT&CK Matrix & Tactics Heatmap.
"""

from flask import Blueprint, render_template
from app.flask_dashboard.services.stats_service import get_alerts_dataframe
from app.flask_dashboard.services.system_health_service import get_system_health

mitre_bp = Blueprint("mitre", __name__, template_folder="../../templates")

MITRE_MATRIX_TACTICS = [
    {"id": "TA0001", "name": "Initial Access", "techniques": ["T1190 Exploit Public-Facing App", "T1078 Valid Accounts", "T1566 Phishing"]},
    {"id": "TA0002", "name": "Execution", "techniques": ["T1059 Command & Scripting Interpreter", "T1204 User Execution", "T1053 Scheduled Task/Job"]},
    {"id": "TA0003", "name": "Persistence", "techniques": ["T1547 Boot or Logon Autostart", "T1098 Account Manipulation", "T1136 Create Account"]},
    {"id": "TA0004", "name": "Privilege Escalation", "techniques": ["T1068 Exploitation for Privilege Escalation", "T1548 Abuse Elevation Control"]},
    {"id": "TA0005", "name": "Defense Evasion", "techniques": ["T1070 Indicator Removal", "T1036 Masquerading", "T1562 Impair Defenses"]},
    {"id": "TA0006", "name": "Credential Access", "techniques": ["T1110 Brute Force", "T1003 OS Credential Dumping", "T1555 Credentials from Store"]},
    {"id": "TA0007", "name": "Discovery", "techniques": ["T1046 Network Service Discovery", "T1082 System Information Discovery"]},
    {"id": "TA0008", "name": "Lateral Movement", "techniques": ["T1021 Remote Services", "T1570 Lateral Tool Transfer"]},
    {"id": "TA0009", "name": "Collection", "techniques": ["T1005 Data from Local System", "T1114 Email Collection"]},
    {"id": "TA0011", "name": "Command & Control", "techniques": ["T1071 Application Layer Protocol", "T1573 Encrypted Channel"]},
    {"id": "TA0010", "name": "Exfiltration", "techniques": ["T1041 Exfiltration Over C2 Channel", "T1020 Automated Exfiltration"]},
    {"id": "TA0040", "name": "Impact", "techniques": ["T1486 Data Encrypted for Impact (Ransomware)", "T1498 Network Denial of Service (DDoS)", "T1489 Service Stop"]}
]

@mitre_bp.route("/mitre")
def index():
    health = get_system_health()
    df = get_alerts_dataframe()
    
    tactic_counts = {}
    if not df.empty and "mitre_tactic" in df.columns:
        tactic_counts = df["mitre_tactic"].dropna().value_counts().to_dict()
        
    return render_template(
        "mitre.html",
        matrix=MITRE_MATRIX_TACTICS,
        tactic_counts=tactic_counts,
        health=health,
        active_page="mitre"
    )
