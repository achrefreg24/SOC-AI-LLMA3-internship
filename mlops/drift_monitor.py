import sys
import os
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, text

# Add parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine, Alert

def calculate_psi(expected: pd.Series, actual: pd.Series, buckets: int = 10) -> float:
    """
    Calculate the Population Stability Index (PSI) between two distributions.
    expected: The baseline distribution (e.g., training data or last month)
    actual: The current distribution (e.g., recent live data)
    """
    def scale_range (input, min, max):
        input += -(np.min(input))
        input /= np.max(input) / (max - min)
        input += min
        return input

    breakpoints = np.arange(0, buckets + 1) / (buckets) * 100
    breakpoints = scale_range(breakpoints, np.min(expected), np.max(expected))
    
    expected_percents = np.histogram(expected, breakpoints)[0] / len(expected)
    actual_percents = np.histogram(actual, breakpoints)[0] / len(actual)
    
    # Avoid zero division
    def sub_psi(e_perc, a_perc):
        if a_perc == 0: a_perc = 0.0001
        if e_perc == 0: e_perc = 0.0001
        return (e_perc - a_perc) * np.log(e_perc / a_perc)
    
    psi_value = np.sum(sub_psi(expected_percents[i], actual_percents[i]) for i in range(0, len(expected_percents)))
    
    return psi_value

def check_drift():
    """
    Checks for model drift by comparing the distribution of 'ai_confidence' 
    and prediction proportions over the last 7 days versus historical data.
    """
    print("🔍 [DRIFT MONITOR] Analyzing Engine 1 predictions for data drift...")
    
    now = datetime.now(timezone.utc)
    one_week_ago = now - timedelta(days=7)
    
    with engine.connect() as conn:
        # We only monitor Engine 1 for ML Drift
        query = text("""
            SELECT ai_classification, ai_confidence, timestamp 
            FROM alerts 
            WHERE engine_used = 'Engine1'
        """)
        df = pd.read_sql(query, conn)

    if len(df) < 50:
        print("⚠️ Not enough Engine 1 data to calculate PSI (need at least 50 samples).")
        return

    # Split into Baseline (older than 7 days) and Current (last 7 days)
    # If not enough baseline, we use the entire dataset as baseline (simulation)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    recent = df[df["timestamp"] >= one_week_ago]
    baseline = df[df["timestamp"] < one_week_ago]
    
    if len(baseline) < 20:
        print("⚠️ Warning: Not enough historical data. Using all data as baseline for demonstration.")
        baseline = df

    if len(recent) < 10:
        print("⚠️ Not enough recent data in the last 7 days to calculate drift.")
        return

    # Calculate PSI on Confidence Scores
    psi_confidence = calculate_psi(baseline["ai_confidence"], recent["ai_confidence"])
    
    print(f"\n📊 --- PSI (Population Stability Index) Results ---")
    print(f"Baseline samples: {len(baseline)} | Recent samples: {len(recent)}")
    print(f"Confidence Score PSI: {psi_confidence:.4f}")
    
    if psi_confidence < 0.1:
        print("🟢 NO DRIFT: The model distribution is stable (PSI < 0.1).")
    elif psi_confidence < 0.2:
        print("🟡 MINOR DRIFT: The distribution shifted slightly (0.1 < PSI < 0.2). Monitor closely.")
    else:
        print("🔴 SIGNIFICANT DRIFT DETECTED: The model behavior has changed drastically (PSI >= 0.2).")
        print("🔔 Action: You should run `python mlops/retrain_engine1.py` to adapt the model to new patterns.")
        
    print("--------------------------------------------------\n")

if __name__ == "__main__":
    check_drift()
