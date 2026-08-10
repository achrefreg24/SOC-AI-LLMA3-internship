"""
api_v1/routes.py
----------------
Internal REST API endpoints for real-time AJAX polling, Chart.js updates,
and programmatic alert submission to the Flask Dashboard.
"""

from flask import Blueprint, jsonify, request
from app.flask_dashboard.services.system_health_service import get_system_health
from app.flask_dashboard.services.stats_service import get_kpi_summary, get_chart_data, get_paginated_alerts
from app.agent import soc_agent

api_v1_bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")

@api_v1_bp.route("/status")
def status():
    """GET /api/v1/status - System Health JSON."""
    return jsonify(get_system_health())

@api_v1_bp.route("/stats")
def stats():
    """GET /api/v1/stats - Real-time KPIs & Chart datasets JSON."""
    time_filter = request.args.get("time_filter", "All Time")
    return jsonify({
        "kpis": get_kpi_summary(time_filter),
        "charts": get_chart_data(time_filter)
    })

@api_v1_bp.route("/alerts")
def alerts():
    """GET /api/v1/alerts - Searchable, paginated alert list JSON."""
    search = request.args.get("search", "").strip()
    severity = request.args.get("severity", "All")
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 15, type=int)
    
    return jsonify(get_paginated_alerts(search=search, severity=severity, page=page, per_page=per_page))

@api_v1_bp.route("/analyze", methods=["POST"])
def analyze():
    """POST /api/v1/analyze - Programmatically submit alert JSON for AI qualification."""
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Invalid or missing JSON payload"}), 400
        
    try:
        result = soc_agent.qualify_alert(payload, soc_agent.build_system_prompt())
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
