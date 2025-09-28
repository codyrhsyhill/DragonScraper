import json, os, re
import tldextract

class SeenStore:
    def __init__(self, path="seen_leads.json"):
        self.path = path
        self._ids = set()
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                self._ids = set(json.load(open(self.path, "r", encoding="utf-8")))
            except Exception:
                self._ids = set()

    def save(self):
        try:
            json.dump(sorted(list(self._ids)), open(self.path, "w", encoding="utf-8"), indent=2)
        except Exception:
            pass

    @staticmethod
    def _norm_name(s): return re.sub(r"[^a-z0-9]+", "", (s or "").lower())

    @staticmethod
    def _norm_domain(url):
        if not url: return ""
        u = url.lower().strip()
        if "://" not in u: u = "http://" + u
        ext = tldextract.extract(u)
        return ".".join([p for p in (ext.domain, ext.suffix) if p])

    def _lead_id(self, lead):
        dom = self._norm_domain(lead.get("website") or "")
        nm = self._norm_name(lead.get("name") or "")
        return f"{dom}|{nm}" if dom or nm else None

    def is_seen(self, lead):
        key = self._lead_id(lead)
        return key in self._ids if key else False

    def mark_seen(self, lead):
        key = self._lead_id(lead)
        if key: self._ids.add(key)
