# ai/training_store.py
import json, os

_PATH = "data/ai_notes.json"
os.makedirs("data", exist_ok=True)

class TrainingStore:
    def __init__(self):
        self._notes = ""
        self._load()

    def _load(self):
        try:
            if os.path.exists(_PATH):
                with open(_PATH, "r", encoding="utf-8") as f:
                    js = json.load(f) or {}
                    self._notes = js.get("notes","")
        except Exception:
            self._notes = ""

    def _save(self):
        try:
            with open(_PATH, "w", encoding="utf-8") as f:
                json.dump({"notes": self._notes}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_notes(self, notes: str) -> None:
        self._notes = notes or ""
        self._save()

    def get_notes(self) -> str:
        return self._notes
