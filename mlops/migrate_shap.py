import sys
import os

# Add the parent directory to sys.path so we can import app.database
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from app.database import Base, Alert

DB_URL = "postgresql+psycopg2://soc_user:soc_secret@localhost:5432/soc_db"
engine = create_engine(DB_URL)

def migrate():
    print("Dropping existing tables...")
    Base.metadata.drop_all(engine)
    print("Recreating tables with new schema (engine1_shap_values)...")
    Base.metadata.create_all(engine)
    print("✅ Migration complete.")

if __name__ == "__main__":
    migrate()
