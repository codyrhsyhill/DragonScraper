# ai/training_store.py
import json, os, time
from typing import List, Dict, Any

def _root():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def _path():
    d = os.path.join(_root(), "data")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "training.json")

class TrainingStore:
    def __init__(self):
        self._p = _path()
        self._data = self._load()

    def _load(self) -> Dict[str, Any]:
        if os.path.exists(self._p):
            try:
                with open(self._p, "r", encoding="utf-8") as f:
                    return json.load(f) or {}
            except Exception:
                pass
        return {"notes": "", "summary": "", "profile": {}, "interactions": []}

    def _save(self):
        try:
            with open(self._p, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    # ---- notes/summary/profile ----
    def set_notes(self, notes: str):
        self._data["notes"] = notes or ""
        self._save()

    def get_notes(self) -> str:
        return self._data.get("notes","")

    def set_summary(self, summary: str):
        self._data["summary"] = summary or ""
        self._save()

    def get_summary(self) -> str:
        return self._data.get("summary","")

    def set_profile(self, profile: Dict[str,Any]):
        self._data["profile"] = profile or {}
        self._save()

    def get_profile(self) -> Dict[str,Any]:
        return self._data.get("profile", {}) or {}

    # ---- interactions ----
    def log_interaction(self, prompt: str, reply: str):
        arr = self._data.setdefault("interactions", [])
        arr.append({"ts": int(time.time()), "prompt": prompt, "reply": reply})
        if len(arr) > 50:
            self._data["interactions"] = arr[-50:]
        self._save()

    def get_interactions(self, n: int = 5) -> List[Dict[str,Any]]:
        arr = self._data.get("interactions", [])
        return arr[-n:] if arr else []
