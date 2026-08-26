from flask import Blueprint, render_template
from app.flask_dashboard.services.stats_service import get_blue_team_actions

blue_team_bp = Blueprint("blue_team", __name__, template_folder="../../templates")

@blue_team_bp.route("/blue-team")
def index():
    actions = get_blue_team_actions()
    return render_template(
        "blue_team.html",
        blue_team_actions=actions,
        active_page="blue_team"
    )
