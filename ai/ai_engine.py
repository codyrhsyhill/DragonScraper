import json, os
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from joblib import dump, load

class AIEngine:
    def __init__(self, feedback_file="ai_feedback.json", model_file="ai_model.pkl"):
        self.feedback_file = feedback_file
        self.model_file = model_file
        self.model = None
        self.features = []
        self.labels = []
        # Feature vector (10 dims): email, phone, site, ads, https, viewport, social_norm, schema_person, broken_ok, alt_ok
        self._expected_dim = 10
        self._load_feedback()
        self._load_model()

    def _load_feedback(self):
        if os.path.exists(self.feedback_file):
            try:
                with open(self.feedback_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                feats = data.get("features", [])
                labs = data.get("labels", [])
                self.features = [self._pad(v) for v in feats if isinstance(v, list)]
                self.labels = [float(x) for x in labs][:len(self.features)]
            except Exception:
                self.features, self.labels = [], []
        else:
            self.features, self.labels = [], []

    def _pad(self, v):
        if len(v) < self._expected_dim: return v + [0.0]*(self._expected_dim - len(v))
        if len(v) > self._expected_dim: return v[:self._expected_dim]
        return v

    def _save_feedback(self):
        try:
            with open(self.feedback_file, "w", encoding="utf-8") as f:
                json.dump({"features": self.features, "labels": self.labels}, f, indent=2)
        except Exception:
            pass

    def _load_model(self):
        if os.path.exists(self.model_file):
            try:
                self.model = load(self.model_file)
            except Exception:
                self.model = None

    def _save_model(self):
        try:
            if self.model:
                dump(self.model, self.model_file)
        except Exception:
            pass

    def _vectorize(self, lead):
        scan = lead.get("_scan", {})  # attach scan dict on the lead for richer features
        has_email = 1 if (lead.get("email") or scan.get("emails")) else 0
        has_phone = 1 if (lead.get("phone") or scan.get("phones")) else 0
        has_site  = 1 if lead.get("website") else 0
        ads = 1 if (scan.get("ads_found")) else 0
        https = 1 if (scan.get("uses_https")) else 0
        viewport = 1 if (scan.get("has_viewport")) else 0
        social_norm = min(len(scan.get("social_links", [])), 3) / 3.0
        schema_person = 1 if lead.get("owner") else 0
        broken_ok = 1.0 - min(scan.get("broken_links", 0), 5) / 5.0
        alt_ok = 0.0 if scan.get("images_without_alt", 0) >= 5 else 1.0
        return [has_email, has_phone, has_site, ads, https, viewport, social_norm, schema_person, broken_ok, alt_ok]

    def score_lead(self, lead):
        score = 0
        if lead.get("email"): score += 2
        if lead.get("phone"): score += 2
        if lead.get("website"): score += 1
        if any("ads" in p.lower() for p in lead.get("pain_points", [])): score += 1
        if lead.get("owner"): score += 1  # presence of owner is a positive trust signal
        lead["score"] = score
        lead["status"] = "Hot" if score >= 5 else ("Warm" if score >= 3 else "Cold")
        return lead

    def record_feedback(self, lead, stars):
        self.features.append(self._vectorize(lead))
        self.labels.append(float(stars))
        self._save_feedback()
        self.train_model()

    def train_model(self):
        if len(self.features) >= 5:
            X = np.array([self._pad(v) for v in self.features], dtype=float)
            y = np.array(self.labels, dtype=float)
            self.model = RandomForestRegressor(n_estimators=140, random_state=42)
            self.model.fit(X, y)
            self._save_model()
            print("[AI] Model retrained with", len(self.labels), "samples")

    def predict_priority(self, lead):
        if not self.model:
            base = 1.0 + (lead.get("score", 0) / 6.0) * 4.0
            return float(base)
        X = np.array([self._vectorize(lead)], dtype=float)
        return float(self.model.predict(X)[0])
