"""
stats_service.py
----------------
Analytics service reading live production metrics and security alerts from PostgreSQL.
Performs data aggregation for Chart.js charts, DataTables, and executive summaries.
"""

import os
import psycopg2
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, text
from app import database
from app.flask_dashboard.config import Config
import json

def get_alerts_dataframe(time_filter: str = "All Time") -> pd.DataFrame:
    """Retrieve filtered alerts DataFrame from PostgreSQL."""
    df = database.get_all_alerts_df()
    if df.empty:
        return pd.DataFrame()

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    
    if time_filter == "All Time":
        return df
        
    now = datetime.now(timezone.utc)
    time_map = {
        "1h": timedelta(hours=1),
        "6h": timedelta(hours=6),
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
    }
    delta = time_map.get(time_filter)
    if delta:
        cutoff = now - delta
        df = df[df["timestamp"] >= cutoff]
        
    return df

def get_kpi_summary(time_filter: str = "All Time") -> dict:
    df = get_alerts_dataframe(time_filter)
    if df.empty:
        return {
            "total_alerts": 0,
            "critical_alerts": 0,
            "suspicious_alerts": 0,
            "false_positives": 0,
            "attack_percentage": 0.0,
            "top_attacker_ip": "N/A",
            "avg_confidence": 0.0,
            "engine1_ratio": 0.0,
            "engine2_ratio": 0.0,
        }

    total = len(df)
    critical = len(df[df["ai_classification"].isin(["Critical", "Critique"])])
    suspicious = len(df[df["ai_classification"].isin(["Suspicious", "Suspect"])])
    false_pos = len(df[df["ai_classification"].isin(["False Positive", "Faux positif", "Informatif"])])
    
    attack_count = critical + suspicious
    attack_percentage = round((attack_count / total * 100), 1) if total > 0 else 0.0
    
    # Top Attacker IP
    non_unknown_ips = df[~df["src_ip"].isin(["UNKNOWN", "None", "nan", "N/A", ""])]
    if not non_unknown_ips.empty:
        top_ip_series = non_unknown_ips["src_ip"].value_counts()
        top_attacker_ip = f"{top_ip_series.index[0]} ({top_ip_series.iloc[0]} alerts)"
    else:
        top_attacker_ip = "N/A"
        
    # Avg Confidence
    valid_conf = df["ai_confidence"].dropna()
    avg_confidence = round(float(valid_conf.mean()), 1) if not valid_conf.empty else 0.0
    
    # Engine distribution
    engine1_count = len(df[df["engine_used"] == "Engine1"])
    engine2_count = len(df[df["engine_used"] == "Engine2"])
    engine1_ratio = round((engine1_count / total * 100), 1) if total > 0 else 0.0
    engine2_ratio = round((engine2_count / total * 100), 1) if total > 0 else 0.0

    return {
        "total_alerts": total,
        "critical_alerts": critical,
        "suspicious_alerts": suspicious,
        "false_positives": false_pos,
        "attack_percentage": attack_percentage,
        "top_attacker_ip": top_attacker_ip,
        "avg_confidence": avg_confidence,
        "engine1_ratio": engine1_ratio,
        "engine2_ratio": engine2_ratio,
    }

def get_chart_data(time_filter: str = "All Time") -> dict:
    """Prepare Chart.js compatible JSON structures for analytics visualizations."""
    df = get_alerts_dataframe(time_filter)
    if df.empty:
        return {
            "timeline": {"labels": [], "datasets": []},
            "severity_split": {"labels": [], "data": []},
            "attack_types": {"labels": [], "data": []},
            "mitre_tactics": {"labels": [], "data": []},
        }

    # 1. Timeline Data (Group by hour)
    df_time = df.copy()
    df_time["time_group"] = df_time["timestamp"].dt.strftime("%Y-%m-%d %H:00")
    
    time_pivot = df_time.groupby(["time_group", "ai_classification"]).size().unstack(fill_value=0)
    
    labels = time_pivot.index.tolist()
    datasets = []
    
    color_map = {
        "Critical": "#ff4b4b", "Critique": "#ff4b4b",
        "Suspicious": "#ffa726", "Suspect": "#ffa726",
        "False Positive": "#00d26a", "Faux positif": "#00d26a", "Informatif": "#4f8ef7"
    }
    
    for col in time_pivot.columns:
        datasets.append({
            "label": str(col),
            "data": [int(x) for x in time_pivot[col].tolist()],
            "backgroundColor": color_map.get(str(col), "#4f8ef7")
        })

    # 2. Severity/Classification Split
    class_counts = df["ai_classification"].value_counts()
    sev_labels = [str(x) for x in class_counts.index.tolist()]
    sev_data = [int(x) for x in class_counts.values.tolist()]

    # 3. Top Attack Types
    attack_counts = df["ai_attack_type"].dropna().value_counts().head(10)
    atk_labels = [str(x) for x in attack_counts.index.tolist()]
    atk_data = [int(x) for x in attack_counts.values.tolist()]

    # 4. MITRE ATT&CK Tactics
    mitre_counts = df["mitre_tactic"].dropna().value_counts().head(10)
    mitre_labels = [str(x) for x in mitre_counts.index.tolist()]
    mitre_data = [int(x) for x in mitre_counts.values.tolist()]

    return {
        "timeline": {"labels": labels, "datasets": datasets},
        "severity_split": {"labels": sev_labels, "data": sev_data},
        "attack_types": {"labels": atk_labels, "data": atk_data},
        "mitre_tactics": {"labels": mitre_labels, "data": mitre_data},
    }

def get_top_attackers(limit: int = 10) -> list:
    """Return top attacking source IPs aggregated by volume and classifications."""
    df = get_alerts_dataframe()
    if df.empty:
        return []

    valid_ips = df[~df["src_ip"].isin(["UNKNOWN", "None", "nan", "N/A", ""])]
    if valid_ips.empty:
        return []

    grouped = (
        valid_ips.groupby("src_ip")
        .agg(
            count=("id", "count"),
            classifications=("ai_classification", lambda x: ", ".join(set(x.dropna()))),
            last_seen=("timestamp", "max")
        )
        .sort_values("count", ascending=False)
        .head(limit)
        .reset_index()
    )

    results = []
    for _, row in grouped.iterrows():
        results.append({
            "src_ip": row["src_ip"],
            "count": int(row["count"]),
            "classifications": row["classifications"],
            "last_seen": row["last_seen"].strftime("%Y-%m-%d %H:%M:%S")
        })
    return results

def get_paginated_alerts(
    search: str = "",
    severity: str = "All",
    sort_by: str = "newest",
    page: int = 1,
    per_page: int = 15
) -> dict:
    """Fetch paginated, searchable, and filtered alert records natively via PostgreSQL."""
    engine = database.engine    
    # Build WHERE clauses
    conditions = []
    params = {}
    
    if severity != "All":
        if severity == "Critical":
            conditions.append("ai_classification IN ('Critical', 'Critique')")
        elif severity == "Suspicious":
            conditions.append("ai_classification IN ('Suspicious', 'Suspect')")
        elif severity == "False Positive":
            conditions.append("ai_classification IN ('False Positive', 'Faux positif', 'Informatif')")
            
    if search:
        search_lower = f"%{search.lower()}%"
        conditions.append("(LOWER(src_ip) LIKE :s OR LOWER(description) LIKE :s OR LOWER(ai_attack_type) LIKE :s OR LOWER(mitre_tactic) LIKE :s)")
        params["s"] = search_lower
        
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    
    # Count total records for pagination
    count_query = f"SELECT COUNT(*) FROM alerts {where_clause}"
    with engine.connect() as conn:
        total_records = conn.execute(text(count_query), params).scalar()
        
    total_pages = max(1, (total_records + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page
    
    order_clause = "ORDER BY timestamp ASC" if sort_by == "oldest" else "ORDER BY timestamp DESC"
    
    # Fetch actual page data
    data_query = f"""
        SELECT * FROM alerts 
        {where_clause} 
        {order_clause} 
        LIMIT :limit OFFSET :offset
    """
    params["limit"] = per_page
    params["offset"] = offset
    
    with engine.connect() as conn:
        result = conn.execute(text(data_query), params)
        rows = result.mappings().all()

    records = []
    for row in rows:
        records.append({
            "id": row["id"],
            "timestamp": row["timestamp"].strftime("%Y-%m-%d %H:%M:%S") if row["timestamp"] else "",
            "src_ip": row["src_ip"] or "",
            "description": row["description"] or "",
            "rule_level": row["rule_level"] or 5,
            "ai_classification": row["ai_classification"] or "Unknown",
            "ai_attack_type": row["ai_attack_type"] or "Unknown",
            "ai_confidence": round(float(row["ai_confidence"]), 1) if row["ai_confidence"] is not None else 0.0,
            "mitre_tactic": row["mitre_tactic"] or "N/A",
            "action_executed": row["action_executed"] or "None",
            "engine_used": row["engine_used"] or "Engine2",
        })

    return {
        "alerts": records,
        "total": total_records,
        "page": page,
        "pages": total_pages,
        "per_page": per_page
    }

def get_alert_by_id(alert_id: int) -> dict:
    """Retrieve a single alert record directly via PostgreSQL PK lookup."""
    engine = database.engine
    with engine.connect() as conn:
        result = conn.execute(text("SELECT * FROM alerts WHERE id = :id"), {"id": alert_id})
        row = result.mappings().fetchone()
        
    if not row:
        return {}
        
    alert_data = {
        "id": row["id"],
        "timestamp": row["timestamp"].strftime("%Y-%m-%d %H:%M:%S") if row["timestamp"] else "",
        "src_ip": row["src_ip"] or "",
        "description": row["description"] or "",
        "rule_level": row["rule_level"] or 5,
        "ai_classification": row["ai_classification"] or "Unknown",
        "ai_attack_type": row["ai_attack_type"] or "Unknown",
        "ai_confidence": round(float(row["ai_confidence"]), 1) if row["ai_confidence"] is not None else 0.0,
        "mitre_tactic": row["mitre_tactic"] or "N/A",
        "action_executed": row["action_executed"] or "None",
        "engine_used": row["engine_used"] or "Engine2",
        "alerts_per_minute": row["alerts_per_minute"] or 0,
        "analysis_context": row["analysis_context"] or "",
        "reasoning": row["reasoning"] or "",
        "human_feedback": row.get("human_feedback", False),
        "corrected_classification": row.get("corrected_classification", None),
    }

    try:
        if row.get("engine1_shap_values"):
            alert_data["shap_values"] = json.loads(row.get("engine1_shap_values"))
        else:
            alert_data["shap_values"] = None
    except Exception:
        alert_data["shap_values"] = None

    return alert_data
import os
import psycopg2

def get_blue_team_actions():
    """Retrieve pending actions joined with alerts directly from Blue Team's Postgres."""
    try:
        conn = psycopg2.connect(
            host=os.getenv("BLUE_TEAM_DB_HOST", "100.64.0.11"),
            port=os.getenv("BLUE_TEAM_DB_PORT", "5432"),
            dbname=os.getenv("BLUE_TEAM_DB_NAME", "socdb"),
            user=os.getenv("BLUE_TEAM_DB_USER", "dashboard_ro"),
            password=os.getenv("BLUE_TEAM_DB_PASSWORD", "DashR0_2026!"),
            connect_timeout=3
        )
        cur = conn.cursor()
        cur.execute("""
            SELECT a.correlation_id, a.src_ip, a.rule_level, a.ai_classification,
                   a.ai_confidence, a.action_executed, p.action_type, p.target, p.status
            FROM alerts a
            LEFT JOIN pending_actions p ON p.correlation_id = a.correlation_id
            ORDER BY a.id DESC LIMIT 15
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        results = []
        for r in rows:
            results.append({
                "correlation_id": r[0],
                "src_ip": r[1],
                "rule_level": r[2],
                "ai_classification": r[3],
                "ai_confidence": r[4],
                "action_executed": r[5],
                "action_type": r[6],
                "target": r[7],
                "status": r[8]
            })
        return results
    except Exception as e:
        print(f"[WARN] Error querying Blue Team DB: {e}")
        return []
