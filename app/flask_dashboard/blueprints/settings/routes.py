"""
settings/routes.py
------------------
Blueprint for Page 8: Settings, Theme & Live System Logs.
"""

from flask import Blueprint, render_template, request, flash, redirect, url_for
from app.flask_dashboard.services.system_health_service import get_system_health
from app.flask_dashboard.config import Config

settings_bp = Blueprint("settings", __name__, template_folder="../../templates")

@settings_bp.route("/settings", methods=["GET", "POST"])
def index():
    health = get_system_health()
    refresh_rate = request.args.get("refresh_rate", Config.DEFAULT_AUTO_REFRESH_SECONDS, type=int)
    
    if request.method == "POST":
        new_refresh = request.form.get("refresh_rate", 30, type=int)
        flash(f"Auto-refresh interval set to {new_refresh} seconds.", "success")
        return redirect(url_for("settings.index", refresh_rate=new_refresh))
        
    return render_template(
        "settings.html",
        health=health,
        config=Config,
        refresh_rate=refresh_rate,
        active_page="settings"
    )
