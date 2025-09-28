# utils/config.py
import json, os

DEFAULT = {
    "google_api_key": "",
    "provider": "none",  # none | lmstudio | ollama | openai
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
    "lmstudio_base_url": "http://localhost:1234/v1",
    "lmstudio_model": "qwen2.5:7b-instruct",
    "ollama_base_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b-instruct",
    "prefs": { "remember_last": True, "dark_mode": False },
}

def _root():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def get_config_path():
    return os.path.join(_root(), "config.json")

def load_config() -> dict:
    path = get_config_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                user = json.load(f) or {}
        except Exception:
            return dict(DEFAULT)
        return _deep_merge(DEFAULT, user)
    return dict(DEFAULT)

def save_config(cfg: dict) -> None:
    path = get_config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)

def _deep_merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out
