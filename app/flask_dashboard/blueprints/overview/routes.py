"""
overview/routes.py
------------------
Blueprint for Page 1: SOC Overview & System Status Header.
"""

from flask import Blueprint, render_template, request
from app.flask_dashboard.services.stats_service import get_kpi_summary, get_top_attackers, get_chart_data
from app.flask_dashboard.services.system_health_service import get_system_health

overview_bp = Blueprint("overview", __name__, template_folder="../../templates")

@overview_bp.route("/")
@overview_bp.route("/overview")
def index():
    time_filter = request.args.get("time_filter", "All Time")
    kpis = get_kpi_summary(time_filter)
    top_attackers = get_top_attackers(limit=8)
    health = get_system_health()
    chart_data = get_chart_data(time_filter)
    
    return render_template(
        "overview.html",
        kpis=kpis,
        top_attackers=top_attackers,
        health=health,
        chart_data=chart_data,
        active_page="overview",
        time_filter=time_filter
    )
