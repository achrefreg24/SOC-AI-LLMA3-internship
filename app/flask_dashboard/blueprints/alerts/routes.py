"""
alerts/routes.py
----------------
Blueprint for Page 2: Live Alerts Explorer & Alert Details.
"""

from flask import Blueprint, render_template, request, flash, redirect, url_for
from app.flask_dashboard.services.stats_service import get_paginated_alerts, get_alert_by_id
from app.flask_dashboard.services.system_health_service import get_system_health

alerts_bp = Blueprint("alerts", __name__, template_folder="../../templates")

@alerts_bp.route("/alerts")
def alert_list():
    search = request.args.get("search", "").strip()
    severity = request.args.get("severity", "All")
    sort_by = request.args.get("sort_by", "newest")
    page = request.args.get("page", 1, type=int)
    
    data = get_paginated_alerts(search=search, severity=severity, sort_by=sort_by, page=page, per_page=15)
    health = get_system_health()
    
    return render_template(
        "alerts.html",
        alerts=data["alerts"],
        total=data["total"],
        page=data["page"],
        pages=data["pages"],
        search=search,
        severity=severity,
        sort_by=sort_by,
        health=health,
        active_page="alerts"
    )

@alerts_bp.route("/alerts/<int:alert_id>")
def alert_detail(alert_id):
    alert = get_alert_by_id(alert_id)
    if not alert:
        flash(f"Alert ID #{alert_id} not found.", "warning")
        return redirect(url_for("alerts.alert_list"))
        
    health = get_system_health()
    return render_template(
        "alert_detail.html",
        alert=alert,
        health=health,
        active_page="alerts"
    )

@alerts_bp.route("/alerts/clear", methods=["POST"])
def clear_alerts():
    """Clear all alerts from the database."""
    from app import database
    from app.database import Alert
    from sqlalchemy.orm import Session
    
    try:
        with Session(database.engine) as session:
            # ONLY delete alerts that haven't been corrected by a human
            session.query(Alert).filter(Alert.human_feedback == False).delete()
            session.commit()
        flash("Dashboard successfully cleared! (Human-corrected alerts were preserved for ML training).", "success")
    except Exception as e:
        flash(f"Failed to clear dashboard: {e}", "danger")
        
    return redirect(url_for("alerts.alert_list"))

@alerts_bp.route("/alerts/<int:alert_id>/feedback", methods=["POST"])
def submit_feedback(alert_id):
    """Active Learning: SOC analyst corrects the AI's classification."""
    from app import database
    from app.database import Alert
    from sqlalchemy.orm import Session
    
    corrected = request.form.get("corrected_classification", "").strip()
    valid_labels = ["Critical", "Suspicious", "Faux positif"]
    
    if corrected not in valid_labels:
        flash(f"Invalid classification: '{corrected}'. Must be one of {valid_labels}.", "danger")
        return redirect(url_for("alerts.alert_detail", alert_id=alert_id))
    
    try:
        with Session(database.engine) as session:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if alert:
                alert.human_feedback = True
                alert.corrected_classification = corrected
                session.commit()
                flash(f"✅ Feedback saved! AI said '{alert.ai_classification}' → Analyst corrected to '{corrected}'. This will be used for retraining.", "success")
            else:
                flash(f"Alert #{alert_id} not found.", "warning")
    except Exception as e:
        flash(f"Error saving feedback: {e}", "danger")
    
    return redirect(url_for("alerts.alert_detail", alert_id=alert_id))
