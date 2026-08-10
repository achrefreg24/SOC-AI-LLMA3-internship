import pickle
import pandas as pd
from datetime import datetime
from scipy.sparse import hstack, csr_matrix

rf_model = pickle.load(open("models/model_nlp_v4.pkl", "rb"))
rf_tfidf = pickle.load(open("models/tfidf_vectorizer_v4.pkl", "rb"))
rf_le    = pickle.load(open("models/label_encoder_v4.pkl", "rb"))

# TEST 7
desc = "User authentication successful - normal employee login during business hours"
timestamp = "2026-07-25T09:00:00Z"
level = 3
dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

numeric_features = pd.DataFrame([{
    "rule_level": level,
    "hour": dt.hour,
    "day_of_week": dt.weekday(),
    "month": dt.month,
    "is_weekend": 1 if dt.weekday() >= 5 else 0,
    "alerts_per_minute": 0,
}])

text_features = rf_tfidf.transform([desc])
X = hstack([csr_matrix(numeric_features.values), text_features])

rf_pred = rf_model.predict(X)
rf_classe = rf_le.inverse_transform(rf_pred)[0]
rf_proba = max(rf_model.predict_proba(X)[0]) * 100

print(f"Prediction: {rf_classe}")
print(f"Probability: {rf_proba}%")
