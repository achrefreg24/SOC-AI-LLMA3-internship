<div align="center">

<img src="https://img.shields.io/badge/SOC-AI%20Agent-blue?style=for-the-badge&logo=shield&logoColor=white" alt="SOC AI Agent"/>
<img src="https://img.shields.io/badge/Python-3.11-yellow?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
<img src="https://img.shields.io/badge/LLaMA%203-Ollama-green?style=for-the-badge&logo=meta&logoColor=white" alt="LLaMA 3"/>
<img src="https://img.shields.io/badge/License-Proprietary-lightgrey?style=for-the-badge" alt="License"/>
<img src="https://img.shields.io/badge/Status-Internship%20Project-orange?style=for-the-badge" alt="Status"/>

# 🛡️ SOC AI Agent — Enterprise Dual-Engine Security Operations Center

> **An AI-powered Security Operations Center (SOC) system built for Tunisie Telecom.**  
> Ingests real-time Wazuh SIEM alerts enriched with MISP and OpenCTI threat intelligence,  
> qualifies them using a two-stage ML + LLM pipeline, and executes automated defensive actions.

**Lead Development by [Reguiai Achref](https://github.com/achrefreg24) — 3rd Year Engineering Internship @ Tunisie Telecom, 2026**

</div>

---

## 📖 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Automated Actions & Schema](#automated-actions--schema)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Testing](#testing)
- [Contributions](#contributions)
- [Future Contributors](#future-contributors)
- [License](#license)

---

## 🔍 Overview

The **SOC AI Agent** is a fully local, privacy-first AI system that replaces manual Tier-1 SOC analyst triage. It receives enriched JSON security alerts from an N8N automation pipeline (Wazuh → MISP → OpenCTI → N8N → This API), classifies them in real-time, and automatically executes defensive actions.

The system operates on a **Dual-Engine Architecture**:
- **Engine 1 (XGBoost + MiniLM NLP):** A blazing-fast ML pre-filter that catches obvious false positives in under 50ms, complete with SHAP explainability.
- **Engine 2 (LLaMA 3 via Ollama):** A locally-hosted Large Language Model that performs deep reasoning, MITRE ATT&CK mapping, playbook-aware threat analysis, and recommends automated defensive actions (BLOCK_IP, BLOCK_PORT, ISOLATE_ENDPOINT) for complex threats that Engine 1 escalates.

All data stays 100% on-premise. No data is ever sent to external AI APIs.

---

## 🏗️ Architecture

```text
Wazuh SIEM Alert
       │
       ▼
  N8N Workflow
  ┌─────────────────────────────────────────┐
  │  Enrichment: MISP + OpenCTI + GeoIP    │
  └─────────────────────────────────────────┘
       │  (Enriched JSON Payload)
       ▼
  FastAPI Endpoint (/qualifier-alerte)
  ┌─────────────────────────────────────────────────────┐
  │                                                     │
  │  ┌─────────────────────────────────────────────┐   │
  │  │ ENGINE 1 — XGBoost + MiniLM NLP            │   │
  │  │  • Sentence embeddings of alert description │   │
  │  │  • Velocity tracking (alerts/minute, Redis) │   │
  │  │  • SHAP explainability generation           │   │
  │  │  • Confidence ≥ 90% → Short-circuit         │   │
  │  └────────────────────────┬────────────────────┘   │
  │    False Positive (<50ms)  │  Threat Escalated      │
  │    ◄────────────────────────                        │
  │                            ▼                        │
  │  ┌─────────────────────────────────────────────┐   │
  │  │ ENGINE 2 — LLaMA 3 (Ollama, fully local)   │   │
  │  │  • RAG with SOC playbook context (ChromaDB) │   │
  │  │  • Threat Intel context enrichment (MISP/CTI)│   │
  │  │  • MITRE ATT&CK tactic extraction           │   │
  │  │  • Deterministic Wazuh ground-truth override│   │
  │  └─────────────────────────────────────────────┘   │
  │                            │                        │
  │  ┌─────────────────────────▼───────────────────┐   │
  │  │ DETERMINISTIC PYTHON OVERRIDES & ACTIONS    │   │
  │  │  • RFC 1918 IP classification (ipaddress)   │   │
  │  │  • Classification → Verdict Mapping         │   │
  │  │  • Action builder: BLOCK_IP, BLOCK_PORT,  │   │
  │  │    ISOLATE_ENDPOINT (RFC 1918-aware)       │   │
  │  └─────────────────────────────────────────────┘   │
  │                                                     │
  └─────────────────────────────────────────────────────┘
       │  (Structured JSON Response: actions array)
       ▼
  N8N receives action → executes Firewall/Wazuh blocks
       │
       ▼
  PostgreSQL (persistent storage)
       │
       ├──► Flask Enterprise Dashboard (Waitress)
       │     • 10 Pages: Alerts, Overview, Blue Team, MITRE, Reports...
       │     • Alert Details with AI Reasoning & SHAP
       │     • Active Learning: "Correct AI's Mistake"
       │
       └──► MLOps Retraining Pipeline
             • Human-corrected labels prioritized (COALESCE)
             • XGBoost retrained with Active Learning data
             • PSI Model Drift Monitoring
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🤖 **Dual-Engine AI** | XGBoost ML pre-filter + LLaMA 3 LLM deep analysis |
| ⚡ **Real-time Classification** | False positives filtered in <50ms via Engine 1 |
| 🧠 **RAG Playbook System** | ChromaDB vector search retrieves 19 relevant SOC playbooks |
| 📈 **SHAP Explainability** | Engine 1 generates feature-importance SHAP values for each decision |
| 📊 **Model Drift Monitoring** | PSI-based drift detection tracks data distribution shifts (drift_monitor.py) |
| 🔎 **Threat Intel Override** | Deterministic bypass: confirmed MISP/OpenCTI IoCs skip ML and force Critical classification |
| 🗺️ **MITRE ATT&CK Mapping** | Deterministic extraction from Wazuh + LLM fallback |
| 🔒 **100% On-Premise** | LLaMA 3 runs locally via Ollama. Zero data leaves your network |
| 📊 **Enterprise Dashboard** | 10 Pages including Live Alerts, Blue Team DB, MITRE mappings, RAG Playbooks, and Reports |
| 🗄️ **PostgreSQL Backend** | Production-grade persistent storage with full alert history |
| 🛡️ **Deterministic IP Classification** | Python ipaddress module (RFC 1918) — LLM never decides internal vs external |
| 🔄 **Verdict Mapping** | Maps human-readable classifications to strict Blue Team verdicts (TRUE_POSITIVE, SUSPICIOUS) |
| 🔁 **Active Learning / MLOps** | Human-in-the-loop dashboard feedback retrains XGBoost model automatically |

---

## 🎯 Automated Actions & Schema

The system returns a strict JSON schema containing an actions array to N8N. The actions are decided by Python based on the AI's classification and deterministic network topology (never by the LLM).

| Action Type | Trigger | What N8N Executes |
|---|---|---|
| BLOCK_IP | External attacker IP detected | Blocks all traffic from attacker IP |
| BLOCK_PORT | Specific port targeted (e.g., 22) | Blocks that specific port from the attacker (Scope: SOURCE_IP) |
| ISOLATE_ENDPOINT | Internal compromised machine | Wazuh Active Response isolates the host from the network |

### API Response Schema (Blue Team Format)
```json
{
  "verdict": "TRUE_POSITIVE",
  "confidence_score": 95,
  "attack_type": "SSH Brute Force",
  "mitre_tactic": "T1110 - Brute Force",
  "analysis_context": "...",
  "reasoning": "...",
  "recommandation": "...",
  "automated_action": {
    "execute": true,
    "actions": [
      {
        "action_type": "BLOCK_IP",
        "target": "45.120.216.232"
      },
      {
        "action_type": "BLOCK_PORT",
        "target": "45.120.216.232",
        "port": 22,
        "scope": "SOURCE_IP"
      }
    ]
  }
}
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **API** | FastAPI + Uvicorn |
| **Dashboard** | Flask + Waitress + Bootstrap 5 |
| **LLM (Engine 2)** | LLaMA 3 via [Ollama](https://ollama.com) |
| **ML (Engine 1)** | XGBoost + scikit-learn + sentence-transformers (MiniLM) |
| **Data Science** | SHAP (Explainability) + PSI (Drift Monitoring) |
| **Vector DB (RAG)** | ChromaDB |
| **Database** | PostgreSQL + SQLAlchemy |
| **Cache / Velocity** | Redis |
| **Language** | Python 3.11 |

---

## 📁 Project Structure

```text
soc-ai-agent/
├── app/
│   ├── api.py                        # 🚀 Main FastAPI app (Dual-Engine + Deterministic Overrides)
│   ├── database.py                   # 🗄️ PostgreSQL schema & query helpers (SQLAlchemy)
│   ├── agent/
│   │   ├── soc_agent.py              # 🧠 LLaMA 3 Engine 2 prompt & classification logic
│   │   ├── rag_module.py             # 📚 ChromaDB semantic vector search (RAG)
│   │   └── soc_playbooks.json        # 📖 SOC playbook knowledge base (19 playbooks)
│   └── flask_dashboard/
│       ├── run_dashboard.py          # 🌐 Waitress production server entry point
│       ├── blueprints/               # Flask routes: alerts, overview, blue_team, mitre, rag_playbooks, reports, ai_analysis, settings, threat_intel, api_v1
│       ├── services/                 # Business logic (stats, health, pagination, Blue Team DB)
│       ├── templates/                # Jinja2 HTML templates (10 pages)
│       └── static/                   # CSS, JS, images
├── mlops/
│   ├── retrain_engine1.py            # 🔁 Active Learning MLOps pipeline (human labels → XGBoost)
│   ├── drift_monitor.py              # 📊 PSI Model Drift detection for Engine 1
│   ├── debug_engine1.py              # 🐛 Engine 1 local testing utility
│   ├── migrate_shap.py               # 🔄 Database migration script for SHAP values
│   └── distill_knowledge.py          # 🧪 Knowledge distillation from Engine 2 → Engine 1
├── tests/
│   ├── test_engine2.py               # 🧪 Stress test for both engines
│   ├── test_ultimate.py              # 🚀 Real-world N8N Suricata payload test
│   ├── test_blue_team.py             # 🛡️ Blue Team schema validation test
│   ├── test_n8n_payload.py           # 🔄 End-to-end payload routing test
│   ├── test_custom.py                # 🛠️ Custom user-defined scenario testing
│   └── stress_test.py                # ⚡ High-throughput concurrent testing
├── MODELE_IA_ARCHITECTURE.md         # 📄 Detailed AI model architecture documentation (FR)
├── LICENSE                           # ⚖️ Proprietary Internship License
├── setup_postgres_db.py              # 🐘 Initial PostgreSQL creation script
└── commands.txt                      # 📜 Helpful terminal commands reference
```

---

## 🚀 Getting Started

### Step 1 — System Prerequisites

Install the following before anything else:

#### 🐘 PostgreSQL 15+
Download from [postgresql.org/download](https://www.postgresql.org/download/windows/)

During installation, set the **password for the postgres superuser** to anything you like.
After installation, open **pgAdmin** or **psql** and run:

```sql
CREATE USER soc_user WITH PASSWORD '<your_password>';
CREATE DATABASE soc_db OWNER soc_user;
GRANT ALL PRIVILEGES ON DATABASE soc_db TO soc_user;
```

Configure connection credentials in your `.env` file (see `.env.example`).

#### 🔴 Redis
Download the Windows port from [GitHub: tporadowski/redis](https://github.com/tporadowski/redis/releases)

Install and start it. Verify it's running:
```powershell
redis-cli ping
```

#### 🦙 Ollama (Local LLM — Engine 2)
Download from [ollama.com](https://ollama.com)

After installing, pull the LLaMA 3 model:
```powershell
ollama pull llama3
```

#### 🐍 Python 3.11 (Anaconda recommended)
This project was developed and tested on **Python 3.11 / 3.13**.

---

### Step 2 — Clone & Install Dependencies

```bash
git clone <repository_url>
cd SOC-AI-Agent

pip install -r requirements.txt
```

---

### Step 3 — Start the Services

**1. Start the API (Terminal 1):**
```powershell
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

**2. Start the Dashboard (Terminal 2):**
```powershell
python -m app.flask_dashboard.run_dashboard
```
Open your browser at **[http://localhost:5050](http://localhost:5050)**

---

## 🧪 Testing

The repository contains 7 testing scripts under /tests. 

```bash
# Run the real-world N8N enriched Suricata payload
python tests/test_ultimate.py

# Run the strict Blue Team JSON schema validation test
python tests/test_blue_team.py
```

---

## 👥 Contributions

This project was developed as part of an engineering internship at **Tunisie Telecom (TT)**, Tunisia (July - August 2026), supervised by **Mr. Ghazi Ouesleti**.

| Contributor / Team | Role | Work |
|---|---|---|
| **Reguiai Achref** | Lead Developer & AI Architect | Dual-Engine AI architecture (XGBoost + LLaMA 3), FastAPI backend, RAG system (ChromaDB + playbooks), deterministic action logic, SHAP explainability, PSI drift monitoring, Active Learning pipeline, database design, Redis velocity tracking, testing suite |
| **Ines Fehri** | Frontend & AI Engineer | Authored the Flask dashboard application (UI/UX, Chart.js, DataTables). Co-developed the initial Machine Learning pipeline (Random Forest), led dataset cleaning and feature engineering, and collaborated on early Engine 2 LLM research (Ollama). |
| **Équipe Blue Team** | Orchestration & Network Architecture | Designed the N8N automation workflow, established the Network Architecture, and defined the threat intelligence integration (Wazuh/MISP/OpenCTI) requirements. |

Each contributor may reference this project in their academic work (internship reports, theses, soutenances, CVs) for the portions they personally contributed as described above. See [LICENSE](./LICENSE) for full legal terms.

---

## 📋 Future Contributors

This project was designed to be continued and extended by future interns or employees at Tunisie Telecom. If you are continuing this project, the following rules apply:

1. **Preserve existing attribution.** Do not remove or modify existing entries in the contributions table above or in the [LICENSE](./LICENSE) file. Add your own name and contribution description to both.
2. **Claim only your own work.** Any academic work (internship report, thesis, CV, portfolio) that references this project must accurately distinguish between your contributions and the pre-existing work of prior authors.
3. **Respect the Git history.** The commit history is the authoritative record of who wrote what. Do not rewrite, squash, or force-push history.
4. **Read the LICENSE.** The full legal terms are in [LICENSE](./LICENSE).

---

## ⚖️ License

**Proprietary Internship License** — Tunisie Telecom retains economic rights. Original authors retain all moral rights (droit moral). See [LICENSE](./LICENSE) for full details.

---

<div align="center">
  <sub>Built by <strong>Reguiai Achref</strong> & <strong>Ines Fehri</strong> — Internship @ Tunisie Telecom, 2026</sub>
</div>
