"""
run_dashboard.py
----------------
Launcher script for the Enterprise SOC Flask Dashboard.
Runs on port 5050 so it operates independently alongside FastAPI (8000) and Streamlit (8501).

Usage:
    python -m app.flask_dashboard.run_dashboard
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Fix: Prevent Intel Fortran runtime from hard-killing the process on Windows
# when Werkzeug/watchdog triggers a reload on file change.
os.environ["FOR_DISABLE_CONSOLE_CTRL_HANDLER"] = "1"

# Fix: Stop sentence-transformers from pinging Hugging Face on every startup.
# The model is already cached locally — no network needed.
os.environ["TRANSFORMERS_OFFLINE"] = "1"

# Ensure root workspace directory is in sys.path
root_dir = Path(__file__).parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from app.flask_dashboard import create_app

app = create_app()

if __name__ == "__main__":
    print("=" * 65)
    print(" [SOC] SOC AI AGENT - ENTERPRISE FLASK DASHBOARD RUNNING")
    print(" [URL] http://localhost:5050")
    print("=" * 65)
    try:
        from waitress import serve
        print(" [SERVER] Production server: Waitress")
        print("=" * 65)
        serve(app, host="0.0.0.0", port=5050, threads=4)
    except ImportError:
        print(" [WARN] waitress not found, falling back to Flask dev server.")
        print(" [WARN] Run: pip install waitress")
        print("=" * 65)
        app.run(host="0.0.0.0", port=5050, debug=False)
