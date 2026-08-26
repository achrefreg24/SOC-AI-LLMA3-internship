"""
__init__.py
-----------
Flask Application Factory for the Enterprise SOC AI Agent Dashboard.
Configures blueprints, template folders, static assets, and database connections.
"""

from flask import Flask
from pathlib import Path
from app.flask_dashboard.config import Config

def create_app(config_class=Config):
    base_dir = Path(__file__).parent
    app = Flask(
        __name__,
        template_folder=str(base_dir / "templates"),
        static_folder=str(base_dir / "static")
    )
    
    app.config.from_object(config_class)

    # Register Blueprints
    from app.flask_dashboard.blueprints.overview.routes import overview_bp
    from app.flask_dashboard.blueprints.alerts.routes import alerts_bp
    from app.flask_dashboard.blueprints.ai_analysis.routes import ai_analysis_bp
    from app.flask_dashboard.blueprints.rag_playbooks.routes import rag_playbooks_bp
    from app.flask_dashboard.blueprints.mitre.routes import mitre_bp
    from app.flask_dashboard.blueprints.threat_intel.routes import threat_intel_bp
    from app.flask_dashboard.blueprints.reports.routes import reports_bp
    from app.flask_dashboard.blueprints.settings.routes import settings_bp
    from app.flask_dashboard.blueprints.api_v1.routes import api_v1_bp
    from app.flask_dashboard.blueprints.blue_team.routes import blue_team_bp

    app.register_blueprint(overview_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(ai_analysis_bp)
    app.register_blueprint(rag_playbooks_bp)
    app.register_blueprint(mitre_bp)
    app.register_blueprint(threat_intel_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(api_v1_bp)
    app.register_blueprint(blue_team_bp)

    return app
