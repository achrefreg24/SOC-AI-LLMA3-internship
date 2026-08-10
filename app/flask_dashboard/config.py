"""
config.py
---------
Configuration parameters for the Enterprise SOC Flask Dashboard.
Reuses existing project database connection and service endpoints.
"""

import os
from pathlib import Path
from app.database import DB_URL

BASE_DIR = Path(__file__).parent.parent.parent

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "soc_ai_agent_secret_key_2026_enterprise")
    SQLALCHEMY_DATABASE_URI = DB_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # External Services Integration
    FASTAPI_URL = os.environ.get("FASTAPI_URL", "http://localhost:8000")
    OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    
    # Paths to Data & Models
    CHROMA_DIR = BASE_DIR / "data" / "chroma_db"
    MODELS_DIR = BASE_DIR / "data" / "models"
    PLAYBOOKS_PATH = BASE_DIR / "app" / "agent" / "soc_playbooks.json"
    RAW_ALERTS_PATH = BASE_DIR / "data" / "alerts.json"
    
    # Dashboard Settings
    DEFAULT_AUTO_REFRESH_SECONDS = 30
