"""
rag_playbooks/routes.py
-----------------------
Blueprint for Page 4: RAG & Playbooks Explorer.
Queries ChromaDB persistent vector database and displays matching SOC playbooks.
"""

import json
from flask import Blueprint, render_template, request
from app.flask_dashboard.services.system_health_service import get_system_health
from app.flask_dashboard.config import Config

try:
    from app.agent import rag_module
except Exception:
    rag_module = None


rag_playbooks_bp = Blueprint("rag_playbooks", __name__, template_folder="../../templates")

@rag_playbooks_bp.route("/rag-playbooks", methods=["GET", "POST"])
def index():
    health = get_system_health()
    query = request.args.get("q", "").strip() or request.form.get("query", "").strip()
    
    rag_result = None
    search_results = []
    
    if query and rag_module:
        # Get formatted RAG context
        rag_result = rag_module.get_rag_context_vector(query, threshold=0.35)
        
        # Raw ChromaDB query for detailed display
        try:
            results = rag_module.collection.query(
                query_texts=[query],
                n_results=3,
                include=["metadatas", "distances", "documents"]
            )
            if results and results.get("metadatas") and results["metadatas"][0]:
                for i in range(len(results["metadatas"][0])):
                    meta = results["metadatas"][0][i]
                    dist = results["distances"][0][i]
                    sim = max(0.0, round((1.0 - dist) * 100, 1))
                    search_results.append({
                        "name": meta.get("name", "Unknown Playbook"),
                        "mitre_tactic": meta.get("mitre_tactic", "N/A"),
                        "procedure": meta.get("procedure", ""),
                        "similarity": sim,
                        "document": results["documents"][0][i]
                    })
        except Exception as e:
            print(f"Error querying ChromaDB: {e}")


    # Load list of all playbooks from JSON file
    all_playbooks = []
    if Config.PLAYBOOKS_PATH.exists():
        try:
            with open(Config.PLAYBOOKS_PATH, "r", encoding="utf-8") as f:
                all_playbooks = json.load(f)
        except Exception:
            all_playbooks = []

    return render_template(
        "rag_playbooks.html",
        query=query,
        rag_result=rag_result,
        search_results=search_results,
        all_playbooks=all_playbooks,
        health=health,
        active_page="rag_playbooks"
    )
