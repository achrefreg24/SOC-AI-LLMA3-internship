"""
reports/routes.py
-----------------
Blueprint for Page 7: Reports & Data Exports (CSV, HTML, PDF).
"""

from flask import Blueprint, render_template, Response, make_response
from app.flask_dashboard.services.report_service import generate_csv_report, generate_html_report
from app.flask_dashboard.services.system_health_service import get_system_health

reports_bp = Blueprint("reports", __name__, template_folder="../../templates")

@reports_bp.route("/reports")
def index():
    health = get_system_health()
    return render_template(
        "reports.html",
        health=health,
        active_page="reports"
    )

@reports_bp.route("/reports/export/csv")
def export_csv():
    csv_data = generate_csv_report()
    response = make_response(csv_data)
    response.headers["Content-Disposition"] = "attachment; filename=soc_ai_alerts_report.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    return response

@reports_bp.route("/reports/export/html")
def export_html():
    html_data = generate_html_report()
    response = make_response(html_data)
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    return response
