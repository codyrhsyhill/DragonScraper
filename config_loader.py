import json, os

class ConfigLoader(dict):
    def __init__(self, path="config.json"):
        super().__init__()
        self.path = path
        self._load()

    def _load(self):
        data = {}
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}

        # defaults
        data.setdefault("google_api_key", "")
        data.setdefault("openai_api_key", "")
        data.setdefault("crawler", {
            "enabled": True, "headless": True, "max_hops": 2,
            "allowed_paths": ["/about","/team","/contact","/our-story","/meet-the-team","/reviews","/testimonials"],
            "per_site_delay_ms": 1200, "user_agent":"LeadProspector/1.0"
        })
        data.setdefault("network", {"max_retries":5,"base_backoff_ms":300,"max_backoff_ms":6000,"jitter_ms":250})
        data.setdefault("prefs", {"remember_last": True})

        # env fallback (never crash if not set)
        env_google = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_PLACES_API_KEY") or ""
        env_openai = os.environ.get("OPENAI_API_KEY") or ""

        if not data.get("google_api_key"):
            data["google_api_key"] = env_google
        if not data.get("openai_api_key"):
            data["openai_api_key"] = env_openai

        self.update(data)
