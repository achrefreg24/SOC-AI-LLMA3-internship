# Architecture & Déploiement du Modèle IA (SOC Agent)
*Auteur : Reguiai Achref — Stage Ingénieur Tunisie Telecom 2026*

Ce document détaille la conception, l'entraînement et le déploiement de l'architecture d'intelligence artificielle (IA) à double moteur (Dual-Engine) conçue pour la qualification et la réponse automatique aux alertes SIEM (Wazuh).

---

## 1. Vue d'Ensemble de l'Architecture (Dual-Engine)
Le système utilise une approche hybride à deux niveaux pour garantir à la fois une vitesse de traitement extrême (Engine 1) et une capacité d'analyse profonde (Engine 2).

* **Engine 1 (Machine Learning & NLP) :** Un classificateur XGBoost couplé à des embeddings sémantiques (MiniLM) pour filtrer instantanément les faux positifs connus.
* **Engine 2 (Generative AI & RAG) :** Un LLM local (LLaMA 3) utilisant Ollama, couplé à une base vectorielle ChromaDB (RAG) pour analyser les menaces complexes et générer des actions défensives.

---

## 2. Engine 1 : Pipeline de Machine Learning (XGBoost + MiniLM)

### A. Génération des Embeddings (NLP)
Pour permettre à l'algorithme XGBoost de comprendre le texte libre des alertes Wazuh, nous avons intégré un modèle de traitement du langage naturel (NLP).
* **Modèle :** ll-MiniLM-L6-v2 (SentenceTransformers).
* **Fonctionnement :** Chaque description d'alerte est transformée en un vecteur dense de 384 dimensions. Cela permet au modèle de capturer le sens de l'alerte ("SSH Brute Force" est mathématiquement proche de "Login Failed").

### B. Prétraitement des Données
* **Catégorisation :** Utilisation de LabelEncoder (Scikit-learn) pour transformer les données catégorielles (ex: nom de l'agent, tactique MITRE).
* **Données Temporelles :** L'heure de l'alerte est extraite pour créer des features supplémentaires (heure de la journée, jour de la semaine).

### C. Entraînement et Active Learning
* **Modèle Core :** XGBClassifier (XGBoost).
* **Déséquilibre des classes :** Utilisation du paramètre sample_weight='balanced' pour que le modèle accorde plus d'importance aux attaques rares (Critical) face aux faux positifs fréquents.
* **Active Learning :** Implémentation d'un pipeline MLOps (etrain_engine1.py). Les analystes peuvent corriger les erreurs de classification de l'IA via le Dashboard. Un script extrait ensuite ces corrections de la base de données PostgreSQL (soc_db) et ré-entraîne le modèle XGBoost avec les nouvelles données de vérité terrain.

### D. Explicabilité (Explainable AI)
* **Technologie :** Remplacement de SHAP par la méthode native pred_contribs d'XGBoost pour des raisons de performance (calcul ultra-rapide des contributions des features sans ralentir l'API).

---

## 3. Engine 2 : Modèle Génératif & RAG (LLaMA 3)

### A. Installation et Configuration d'Ollama
* L'Engine 2 nécessite un LLM local pour des raisons de confidentialité des données (aucune alerte n'est envoyée dans le cloud).
* **Technologie :** Déploiement de **Ollama** tournant le modèle **LLaMA 3**.
* L'API communique avec le LLM via le client Python local (http://localhost:11434).

### B. Retrieval-Augmented Generation (RAG)
Pour que LLaMA 3 prenne des décisions basées sur les procédures de Tunisie Telecom, nous avons implémenté un système RAG :
* **Base de données Vectorielle :** ChromaDB stocke les Playbooks SOC (ex: procédure face à un ransomware, procédure face à un brute-force SSH).
* **Extraction :** Lors d'une alerte, le système cherche les 2 playbooks les plus pertinents et les injecte dans le prompt du LLM.

### C. Contextualisation (Prompt Engineering)
Le prompt injecté dans LLaMA 3 est dynamiquement construit par l'API avec :
1. **L'historique de l'IP :** Requête vers PostgreSQL pour voir si l'IP a déjà attaqué au cours des dernières 24h.
2. **Threat Intelligence :** Injection des résultats de MISP / OpenCTI (ex: IP confirmée malveillante).
3. **Vélocité :** Requête vers Redis pour calculer le nombre d'attaques par minute.

### D. Parsing et Tolérance aux Pannes
Le LLM est forcé de répondre avec un schéma JSON strict. Un parseur robuste extrait ce JSON (en utilisant des expressions régulières pour éviter les erreurs de formatage du LLM) et l'envoie à la logique de contrôle.

---

## 4. Logique Déterministe et Sécurité (Backend API)

Bien que l'IA prenne la décision de classification, l'exécution des actions (Bloquer une IP, isoler un poste) est soumise à un **contrôle déterministe strict** en Python (pp/api.py) :
1. **Séparation Interne/Externe :** Si l'IP source est externe (ex: 45.120.x.x), le système autorise l'action BLOCK_IP. Si l'IP est interne (ex: 10.0.x.x), le système modifie l'action en ISOLATE_ENDPOINT pour éviter qu'un serveur compromis de Tunisie Telecom ne bloque son propre réseau.
2. **Override Threat Intel :** Si MISP confirme que l'IP est malveillante, le backend Python force la classification en "Critical", écrasant toute potentielle hallucination du LLM.

---

## 5. Déploiement et Intégration
* **Serveur API :** L'intelligence artificielle est exposée via une API asynchrone **FastAPI** (uvicorn), capable de traiter les requêtes en parallèle (idéal pour absorber des pics d'attaques).
* **Orchestration :** N8N envoie les payloads JSON à l'API (/qualifier-alerte), attend la réponse JSON (le verdict de l'IA et les actions à mener), puis déclenche les actions sur Wazuh.
* **Dashboard :** Les résultats sont sauvegardés via SQLAlchemy (PostgreSQL) et exposés sur un Dashboard analytique Flask en temps réel.
