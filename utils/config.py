# utils/config.py
import json, os, time, pathlib

_DEFAULTS = {
    "google_api_key": "",
    "openai_api_key": "",
    "provider": "none",   # "ollama" | "lmstudio" | "openai" | "none"
    "lmstudio_base_url": "http://localhost:1234/v1",
    "lmstudio_model": "qwen2.5:7b-instruct",
    "ollama_base_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b-instruct",
    "prefs": { "remember_last": True, "dark_mode": True },
    "default_radius_miles": 5,
    "max_results": 50,
    "osm": {
        "timeout_sec": 14,
        "tile_radius_m": 2000,
        "max_tiles": 8,
        "fallback_wide_types": False,
        "cache_ttl_hours": 24
    },
    "enrichment": {"mode":"playwright","timeout_sec":20,"max_pages":3},
    "companies_house": {"api_key": ""},
    "network": {
        "max_retries": 5,
        "base_backoff_ms": 300,
        "max_backoff_ms": 6000,
        "jitter_ms": 250,
        "user_agent": "LeadScraperV2/1.0 (+https://local.app)"
    }
}

_CFG_PATH = "config.json"

def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k,v in b.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out

def load_config() -> dict:
    cfg = {}
    if os.path.exists(_CFG_PATH):
        try:
            with open(_CFG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f) or {}
        except Exception:
            cfg = {}
    # env fallback
    env_google = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_PLACES_API_KEY") or ""
    env_openai = os.environ.get("OPENAI_API_KEY") or ""
    if cfg.get("google_api_key", "") == "":
        cfg["google_api_key"] = env_google
    if cfg.get("openai_api_key", "") == "":
        cfg["openai_api_key"] = env_openai
    # defaults
    return _merge(_DEFAULTS, cfg)

def save_config(cfg: dict) -> None:
    try:
        with open(_CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
