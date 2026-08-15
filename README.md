<div align="center">

<img src="https://img.shields.io/badge/SOC-AI%20Agent-blue?style=for-the-badge&logo=shield&logoColor=white" alt="SOC AI Agent"/>
<img src="https://img.shields.io/badge/Python-3.11-yellow?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
<img src="https://img.shields.io/badge/LLaMA%203-Ollama-green?style=for-the-badge&logo=meta&logoColor=white" alt="LLaMA 3"/>
<img src="https://img.shields.io/badge/License-CC%20BY--NC--ND%204.0-lightgrey?style=for-the-badge" alt="License"/>
<img src="https://img.shields.io/badge/Status-Internship%20Project-orange?style=for-the-badge" alt="Status"/>

# 🛡️ SOC AI Agent — Enterprise Dual-Engine Security Operations Center

> **An AI-powered Security Operations Center (SOC) system built for Tunisie Telecom.**  
> Ingests real-time Wazuh SIEM alerts enriched with MISP and OpenCTI threat intelligence,  
> qualifies them using a two-stage ML + LLM pipeline, and executes automated defensive actions.

**Developed by [Reguiai Achref](https://github.com/achrefreg24) — 3rd Year Engineering Internship @ Tunisie Telecom, 2026**

</div>

---

## 📖 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Automated Actions](#automated-actions)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Testing](#testing)
- [License](#license)

---

## 🔍 Overview

The **SOC AI Agent** is a fully local, privacy-first AI system that replaces manual Tier-1 SOC analyst triage. It receives enriched JSON security alerts from an N8N automation pipeline (Wazuh → MISP → OpenCTI → N8N → This API), classifies them in real-time, and automatically executes defensive actions.

The system operates on a **Dual-Engine Architecture**:
- **Engine 1 (XGBoost + MiniLM NLP):** A blazing-fast ML pre-filter that catches obvious false positives in under 50ms.
- **Engine 2 (LLaMA 3 via Ollama):** A locally-hosted Large Language Model that performs deep reasoning, MITRE ATT&CK mapping, and playbook-aware threat analysis for complex threats that Engine 1 escalates.

The AI classifies the **threat**. Deterministic Python code decides the **action** — using RFC-compliant IP classification, ground-truth extraction from Wazuh, and deterministic port extraction. The LLM is never trusted for network topology decisions.

All data stays 100% on-premise. No data is ever sent to external AI APIs.

---

## 🏗️ Architecture

```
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
  │  │  • Time-based features (hour, weekend)      │   │
  │  │  • Velocity tracking (alerts/minute, Redis) │   │
  │  │  • Confidence ≥ 90% → Short-circuit         │   │
  │  └────────────────────────┬────────────────────┘   │
  │    False Positive (<50ms)  │  Threat Escalated      │
  │    ◄────────────────────────                        │
  │                            ▼                        │
  │  ┌─────────────────────────────────────────────┐   │
  │  │ ENGINE 2 — LLaMA 3 (Ollama, fully local)   │   │
  │  │  • RAG with SOC playbook context (ChromaDB) │   │
  │  │  • IP history awareness (PostgreSQL)        │   │
  │  │  • MITRE ATT&CK tactic extraction           │   │
  │  │  • Deterministic Wazuh ground-truth override│   │
  │  │  • Automated action recommendation          │   │
  │  └─────────────────────────────────────────────┘   │
  │                            │                        │
  │  ┌─────────────────────────▼───────────────────┐   │
  │  │ DETERMINISTIC PYTHON OVERRIDES              │   │
  │  │  • RFC 1918 IP classification (ipaddress)   │   │
  │  │  • Ground-truth attack_type from Wazuh rule │   │
  │  │  • Port extraction from nested payload      │   │
  │  │  • Action type: block-ip / isolate-endpoint │   │
  │  └─────────────────────────────────────────────┘   │
  │                                                     │
  └─────────────────────────────────────────────────────┘
       │  (Structured JSON Response)
       ▼
  N8N receives action → executes block-ip / isolate-endpoint
       │
       ▼
  PostgreSQL (persistent storage)
       │
       ├──► Flask Enterprise Dashboard (Waitress)
       │     • Live Alerts with Search / Filter / Sort
       │     • Alert Details with AI Reasoning
       │     • Active Learning: "Correct AI's Mistake" button
       │     • MITRE ATT&CK Mapping
       │     • RAG Playbook Viewer
       │
       └──► MLOps Retraining Pipeline
             • Human-corrected labels prioritized (COALESCE)
             • XGBoost retrained with Active Learning data
             • Rare attack types preserved (no data loss)
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🤖 **Dual-Engine AI** | XGBoost ML pre-filter + LLaMA 3 LLM deep analysis |
| ⚡ **Real-time Classification** | False positives filtered in <50ms via Engine 1 |
| 🧠 **RAG Playbook System** | ChromaDB vector search retrieves relevant SOC playbooks |
| 🔎 **Threat Intel Integration** | Parses MISP events and OpenCTI scores from enriched payloads |
| 🗺️ **MITRE ATT&CK Mapping** | Deterministic extraction from Wazuh + LLM fallback |
| 🔒 **100% On-Premise** | LLaMA 3 runs locally via Ollama. Zero data leaves your network |
| 📊 **Enterprise Dashboard** | Live alerts, search, filter by severity, sort by date |
| 🗄️ **PostgreSQL Backend** | Production-grade persistent storage with full alert history |
| 🚀 **Production Server** | Waitress WSGI server, zero Flask dev server warnings |
| 🛡️ **Deterministic IP Classification** | Python `ipaddress` module (RFC 1918) — LLM never decides internal vs external |
| 🎯 **Deterministic Ground Truth** | Wazuh rule data overrides LLM hallucinations for attack_type & MITRE |
| 🔁 **Active Learning / MLOps** | Human-in-the-loop feedback retrains XGBoost model automatically |
| 🧹 **LLM Hallucination Shield** | Regex JSON extraction, context truncation, confidence validation |
| ⏱️ **Redis Velocity Tracking** | O(1) sliding window alert-rate tracking per IP |

---

## 🎯 Automated Actions

The system returns one of **3 deterministic action types** to N8N, decided by Python (never by the LLM):

| Action Type | Trigger | What N8N Executes |
|---|---|---|
| `block-ip` | External IP (RFC 1918 check fails) | `iptables -A INPUT -s <IP> -j DROP` — blocks all traffic from attacker |
| `isolate-endpoint` | Internal IP (RFC 1918 private range) | Wazuh Active Response isolates the host from the network |
| `null` (no action) | Suspicious or False Positive classification | No automated action — human analyst review required |

The `port` field always carries the targeted service port (e.g., `22` for SSH) as forensic metadata, regardless of action type.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **API** | FastAPI + Uvicorn |
| **Dashboard** | Flask + Waitress + Bootstrap 5 |
| **LLM (Engine 2)** | LLaMA 3 via [Ollama](https://ollama.com) |
| **ML (Engine 1)** | XGBoost + scikit-learn + sentence-transformers (MiniLM) |
| **Vector DB (RAG)** | ChromaDB |
| **Database** | PostgreSQL + SQLAlchemy |
| **Cache / Velocity** | Redis |
| **IP Classification** | Python `ipaddress` (RFC 1918 / RFC 6598) |
| **Language** | Python 3.11 |

---

## 📁 Project Structure

```
combined work ai soc/
├── app/
│   ├── api.py                        # 🚀 Main FastAPI app (Dual-Engine + Deterministic Overrides)
│   ├── database.py                   # 🗄️ PostgreSQL schema & query helpers (SQLAlchemy)
│   ├── agent/
│   │   ├── soc_agent.py              # 🧠 LLaMA 3 Engine 2 prompt & classification logic
│   │   ├── rag_module.py             # 📚 ChromaDB semantic vector search (RAG)
│   │   └── soc_playbooks.json        # 📖 SOC playbook knowledge base (13 playbooks)
│   └── flask_dashboard/
│       ├── run_dashboard.py          # 🌐 Waitress production server entry point
│       ├── blueprints/               # Flask route blueprints (alerts, overview, MITRE, feedback)
│       ├── services/                 # Business logic (stats, health, pagination)
│       ├── templates/                # Jinja2 HTML templates
│       └── static/                   # CSS, JS, assets
├── data/
│   ├── models/                       # Trained XGBoost model + LabelEncoder (.pkl files)
│   └── chroma_db/                    # ChromaDB persistent vector index
├── mlops/
│   ├── retrain_engine1.py            # 🔁 Active Learning MLOps pipeline (human labels → XGBoost)
│   ├── pump_irl_data.py              # 📥 Batch-pump real alerts to train Engine 2
│   ├── distill_knowledge.py          # 🧪 Knowledge distillation from Engine 2 → Engine 1
│   └── migrate_csv_to_pg.py          # 🔄 CSV-to-PostgreSQL migration utility
├── tests/
│   ├── test_engine2.py               # 🧪 8-scenario stress test for both engines
│   └── test_ultimate.py              # 🚀 Real-world N8N Suricata payload test
├── requirements.txt
└── LICENSE
```

---

## 🚀 Getting Started

### Step 1 — System Prerequisites

Install the following before anything else:

#### 🐘 PostgreSQL 15+
Download from [postgresql.org/download](https://www.postgresql.org/download/windows/)

During installation, set the **password for the `postgres` superuser** to anything you like.
After installation, open **pgAdmin** or **psql** and run:

```sql
CREATE USER soc_user WITH PASSWORD 'soc_secret';
CREATE DATABASE soc_db OWNER soc_user;
GRANT ALL PRIVILEGES ON DATABASE soc_db TO soc_user;
```

The app will connect to: `postgresql://soc_user:soc_secret@localhost:5432/soc_db`

---

#### 🔴 Redis
Download the Windows port from [GitHub: tporadowski/redis](https://github.com/tporadowski/redis/releases)

Install and start it. Verify it's running:
```powershell
redis-cli ping
# Should respond: PONG
```

Redis is used for real-time **alert velocity tracking** (alerts per minute per IP).

---

#### 🦙 Ollama (Local LLM — Engine 2)
Download from [ollama.com](https://ollama.com)

After installing, pull the LLaMA 3 model (this downloads ~4.7GB):
```powershell
ollama pull llama3
```

Verify it works:
```powershell
ollama run llama3 "hello"
```

Ollama must be running in the background for Engine 2 to work.

---

#### 🐍 Python 3.11 (Anaconda recommended)
Download Anaconda from [anaconda.com](https://www.anaconda.com/download).
This project was developed and tested on **Python 3.11 / 3.13**.

---

### Step 2 — Clone & Install Python Dependencies

```bash
git clone https://github.com/achrefreg24/SOC-AI-Agent-internship.git
cd SOC-AI-Agent-internship

pip install -r requirements.txt
```

> **Note on ChromaDB & sentence-transformers:** On first startup, the system will
> download the MiniLM embedding model (~22MB) automatically. After that, it works fully offline.

---

### Step 3 — Start the API

```powershell
cd "path\to\SOC-AI-Agent-internship"
python -m uvicorn app.api:app --reload --port 8000
```

You should see:
```
✅ Engine 1 (Enterprise XGBoost NLP v4 + Embeddings) charge !
✅ PostgreSQL schema ready.
✅ Connecte a Redis (Velocity Tracking).
INFO: Application startup complete.
```

---

### Step 4 — Start the Dashboard

Open a **second terminal**:

```powershell
python -m app.flask_dashboard.run_dashboard
```

You should see:
```
[SERVER] Production server: Waitress
[URL]    http://localhost:5050
```

Open your browser at **[http://localhost:5050](http://localhost:5050)**

---

### Full Service Checklist

| Service | How to start | Default port |
|---|---|---|
| PostgreSQL | Auto-starts after install | 5432 |
| Redis | `redis-server` | 6379 |
| Ollama | Auto-starts after install | 11434 |
| FastAPI | `python -m uvicorn app.api:app --reload --port 8000` | 8000 |
| Flask Dashboard | `python -m app.flask_dashboard.run_dashboard` | 5050 |

---

## 🧪 Testing

```bash
# Run the full 8-scenario dual-engine stress test
python tests/test_engine2.py

# Run the ultimate test with a real N8N enriched Suricata payload
python tests/test_ultimate.py
```

---

## ⚠️ License

This project is licensed under the **Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International (CC BY-NC-ND 4.0)** license.

**© 2026 Reguiai Achref — All rights reserved.**

This work was created exclusively as part of a 3rd-year engineering internship at **Tunisie Telecom (TT)**, Tunisia.

- ✅ You **may** view and study this code.
- ❌ You **may not** use it commercially or in production.
- ❌ You **may not** redistribute or modify it.
- ❌ You **may not** claim authorship or ownership.

See the [LICENSE](./LICENSE) file for the full legal text.

---

<div align="center">
  <sub>Built with ❤️ by <strong>Reguiai Achref</strong> — Internship @ Tunisie Telecom, 2026</sub>
</div>
