import json, os
try:
    from ai.ai_engine import AIEngine
except Exception:
    AIEngine = None
from utils.dedupe import merge_duplicates

IGNORE_FILE = "ignored_leads.json"

class ResultsController:
    def __init__(self, status_callback):
        self.status_callback = status_callback
        self.ai_engine = AIEngine() if AIEngine else type('Shim', (), {'chat': lambda *_: 'AI unavailable', 'train': lambda *_: 'AI unavailable', 'summarize': lambda *_: 'AI unavailable'})()
        self._ignored_ids = set()
        self._load_ignored()

    @staticmethod
    def _lead_id(lead):
        return f"{lead.get('name','')}|{lead.get('address','')}"

    def _load_ignored(self):
        if os.path.exists(IGNORE_FILE):
            try:
                with open(IGNORE_FILE,"r",encoding="utf-8") as f:
                    ids = json.load(f)
                self._ignored_ids = set(ids)
            except Exception:
                self._ignored_ids = set()

    def _save_ignored(self):
        try:
            with open(IGNORE_FILE,"w",encoding="utf-8") as f:
                json.dump(sorted(list(self._ignored_ids)), f, indent=2)
        except Exception:
            pass

    def handle_review(self, lead, stars, feedback):
        self.ai_engine.record_feedback(lead, stars)
        msg = f"Saved review for '{lead.get('name','')}' → {stars}★"
        if feedback: msg += f" | Note: {feedback[:140]}"
        self.status_callback(msg)

    def ignore_lead(self, lead):
        self._ignored_ids.add(self._lead_id(lead))
        self._save_ignored()
        self.status_callback(f"Ignored '{lead.get('name','')}'")

    def is_visible(self, lead):
        return self._lead_id(lead) not in self._ignored_ids

    def prioritize_leads(self, leads):
        visible = [l for l in leads if self.is_visible(l)]
        merged = merge_duplicates(visible)
        merged.sort(key=lambda l: l.get("priority", 1.0 + (l.get("score",0)/6.0)*4.0), reverse=True)
        return merged
