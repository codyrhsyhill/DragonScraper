# controllers/chat_controller.py
from typing import Any, Dict, List
from utils.config import load_config
import httpx

class ChatController:
    def __init__(self, status_cb=None):
        self.cfg = load_config() or {}
        self.status = status_cb or (lambda _s: None)
        self.provider = (self.cfg.get("provider") or "none").lower()

    # Simple ask; works with LM Studio or Ollama when enabled
    def ask(self, prompt: str) -> str:
        if not prompt: return ""
        try:
            if self.provider == "lmstudio":
                base = self.cfg.get("lmstudio_base_url") or "http://localhost:1234/v1"
                model = self.cfg.get("lmstudio_model") or "qwen2.5:7b-instruct"
                return self._call_openai_compat(base, model, prompt)
            elif self.provider == "ollama":
                base = self.cfg.get("ollama_base_url") or "http://localhost:11434"
                model = self.cfg.get("ollama_model") or "qwen2.5:7b-instruct"
                return self._call_ollama(base, model, prompt)
            elif self.provider == "openai":
                # Optional; requires key. Kept for completeness.
                import openai
                openai.api_key = self.cfg.get("openai_api_key", "")
                if not openai.api_key: return "[AI offline] No OpenAI key."
                r = openai.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}])
                return r.choices[0].message.content
            return "[AI offline] " + prompt
        except Exception as e:
            return f"[AI offline] {prompt}"

    def _call_openai_compat(self, base: str, model: str, prompt: str) -> str:
        try:
            with httpx.Client(base_url=base, timeout=30) as cli:
                r = cli.post("/chat/completions", json={"model": model, "messages":[{"role":"user","content":prompt}]})
                r.raise_for_status()
                js = r.json()
                return js["choices"][0]["message"]["content"]
        except Exception as e:
            self.status(f"[AI] {e}")
            return f"[AI offline] {prompt}"

    def _call_ollama(self, base: str, model: str, prompt: str) -> str:
        try:
            with httpx.Client(base_url=base, timeout=30) as cli:
                r = cli.post("/api/chat", json={"model": model, "messages":[{"role":"user","content":prompt}]})
                r.raise_for_status()
                js = r.json()
                # new Ollama chat returns {'message':{'content':...}} or streaming chunks; handle both
                if isinstance(js, dict) and js.get("message", {}).get("content"):
                    return js["message"]["content"]
                if isinstance(js, dict) and js.get("response"):
                    return js["response"]
                return "[AI offline]"
        except Exception as e:
            self.status(f"[AI] {e}")
            return f"[AI offline] {prompt}"

    # Assets used by enrichment pipeline; personalized via facts/summary
    def generate_assets(self, lead: Dict[str, Any], query: str, user_rating: int = 0) -> Dict[str, Any]:
        facts = lead.get("facts") or {}
        summary = lead.get("summary") or ""
        name = lead.get("name") or "there"
        owner = lead.get("owner") or ""
        industry = (query or "").split()[0] if query else "your trade"

        openers: List[str] = [
            f"{name} looks strong—quick idea to turn storm searches into booked jobs this week?",
            "We help local trades convert website visitors into calls—could I share a 2-minute play?",
            "Are after-hours enquiries getting captured automatically? We can help raise contact rate."
        ]
        pain_points: List[str] = [
            "Missed after-hours calls",
            "Slow quote turnaround",
            "No retargeting from site visitors"
        ]
        if facts.get("mentions_emergency"):
            openers.insert(0, "Noticed emergency work—are after-hours calls getting through? We can auto-capture them.")
            pain_points.insert(0, "Emergency calls lost after hours")
        if facts.get("booking"):
            openers.insert(0, "Saw online booking—are you converting urgent leads into same-day slots?")
        if facts.get("free_quotes"):
            openers.insert(0, "You offer free quotes—want a faster funnel to book more of them?")
        if facts.get("fb_pixel"):
            openers.insert(0, "I can see a Meta pixel—are retargeting flows set up for storm-related searches?")
        if summary:
            openers.append(f"Your page says: '{summary[:90]}…'—I’ve got a quick idea to turn that into booked jobs.")

        openers = openers[:3]
        pain_points = pain_points[:3]

        if owner:
            sal = f"Hi {owner.split()[0]}, "
        else:
            sal = "Hi, "

        call_script = (
            f"{sal}I’m calling about getting {name} more booked {industry} jobs. "
            f"We typically lift call volume by 15–30% using simple on-site automations. "
            f"I noticed {', '.join([k for k,v in facts.items() if v]) or 'a few quick wins'}; "
            f"mind if I share a 90-second plan and you tell me if it’s useful?"
        )

        return {"openers": openers, "pain_points": pain_points, "call_script": call_script}
