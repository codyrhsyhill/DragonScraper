# ai/chat_agent.py
from typing import Callable
import httpx
from utils.config import load_config

class ChatAgent:
    """
    Provider-agnostic chat with graceful fallback.
    Supports: openai (API), lmstudio (OpenAI-compatible local), ollama (local).
    If a provider fails once, we mute it for this run to avoid spam.
    """
    def __init__(self, status_cb: Callable[[str], None] = lambda s: None):
        self.status = status_cb
        self.cfg = load_config()
        self._muted_provider = None  # type: str|None

    def ask(self, prompt: str) -> str:
        provider = (self.cfg.get("provider") or "none").lower()
        if provider == "none" or provider == self._muted_provider:
            return ""
        try:
            if provider == "openai":
                return self._ask_openai(prompt)
            elif provider == "lmstudio":
                return self._ask_lmstudio(prompt)
            elif provider == "ollama":
                return self._ask_ollama(prompt)
            else:
                return ""
        except Exception as e:
            self.status(f"[CHAT] {provider} failed: {e}")
            self._muted_provider = provider
            return ""

    def summarize_notes(self, notes: str) -> str:
        if not notes.strip():
            return ""
        provider = (self.cfg.get("provider") or "none").lower()
        if provider == "none" or provider == self._muted_provider:
            return ""
        prompt = (
            "Summarize these training notes into clear bullets labelled 'What I learned', "
            "under 12 bullets, focused on cold outreach & Meta ads:\n\n" + notes
        )
        try:
            if provider == "openai":
                return self._ask_openai(prompt)
            elif provider == "lmstudio":
                return self._ask_lmstudio(prompt)
            elif provider == "ollama":
                return self._ask_ollama(prompt)
            else:
                return ""
        except Exception as e:
            self.status(f"[CHAT] {provider} failed: {e}")
            self._muted_provider = provider
            return ""

    # ---------- Providers ----------
    def _ask_openai(self, prompt: str) -> str:
        try:
            from openai import OpenAI
        except Exception as e:
            self.status(f"[CHAT] openai sdk missing: {e}")
            return ""
        api_key = (self.cfg.get("openai_api_key") or "").strip()
        if not api_key:
            self.status("[CHAT] OpenAI key missing.")
            return ""
        model = self.cfg.get("openai_model") or "gpt-4o-mini"
        client = OpenAI(api_key=api_key)
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": "You are a concise growth-minded SDR coach."},
                          {"role": "user", "content": prompt}],
                temperature=0.4,
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as e:
            raise e

    def _ask_lmstudio(self, prompt: str) -> str:
        base = (self.cfg.get("lmstudio_base_url") or "http://localhost:1234").rstrip("/")
        model = self.cfg.get("lmstudio_model") or "qwen2.5:7b-instruct"
        url = f"{base}/v1/chat/completions"
        r = httpx.post(url, json={
            "model": model,
            "messages": [{"role":"system","content":"You are a concise growth-minded SDR coach."},
                         {"role":"user","content":prompt}],
            "temperature": 0.4
        }, timeout=12)
        r.raise_for_status()
        js = r.json()
        return ((js.get("choices") or [{}])[0].get("message") or {}).get("content","").strip()

    def _ask_ollama(self, prompt: str) -> str:
        base = (self.cfg.get("ollama_base_url") or "http://localhost:11434").rstrip("/")
        model = self.cfg.get("ollama_model") or "qwen2.5:7b-instruct"
        url = f"{base}/api/generate"
        r = httpx.post(url, json={"model": model, "prompt": prompt, "stream": False}, timeout=15)
        r.raise_for_status()
        js = r.json()
        return (js.get("response") or "").strip()
