# init_keys.py
# Creates/updates config.json and verifies your keys.
import os, json, sys, getpass, time
from typing import Any, Dict

CONFIG_NAME = "config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "provider": "lmstudio",  # auto-switches to "openai" below if you paste a key
    "google_api_key": "",
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
    "lmstudio_base_url": "http://localhost:1234/v1",
    "lmstudio_model": "qwen2.5:7b-instruct",
    "ollama_base_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b-instruct",
    "crawler": {
        "enabled": True,
        "headless": True,
        "max_hops": 2,
        "allowed_paths": ["/about","/team","/contact","/our-story","/meet-the-team","/reviews","/testimonials"],
        "per_site_delay_ms": 1200,
        "user_agent": "LeadProspector/1.0"
    },
    "network": { "max_retries": 5, "base_backoff_ms": 300, "max_backoff_ms": 6000, "jitter_ms": 250, "timeout_sec": 25 },
    "prefs": { "remember_last": True, "dark_mode": False },
    "chat": { "max_history": 8 }
}

def load_existing(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}

def deep_merge(dst: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(dst)
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out

def write_config(path: str, cfg: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    print(f"✓ Wrote {path}")

def verify_google(api_key: str) -> None:
    if not api_key:
        print("! Google key empty — Google Places search will be disabled.")
        return
    import urllib.request, urllib.parse, json as js
    q = urllib.parse.quote("coffee shop in London")
    url = f"https://maps.googleapis.com/maps/api/place/textsearch/json?query={q}&key={api_key}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = js.loads(resp.read().decode("utf-8"))
        status = data.get("status")
        if status in ("OK",) or (status == "ZERO_RESULTS"):
            print("✓ Google Places key looks valid.")
        else:
            print(f"! Google API status: {status}. Ensure Places + Geocoding are enabled and billing is active.")
    except Exception as e:
        print(f"! Could not verify Google key online: {e}")

def verify_openai(key: str) -> None:
    if not key:
        print("! OpenAI key empty — using local provider (LM Studio / Ollama).")
        return
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key)
        # light call; 401 for bad key, 429 for no quota
        _ = client.models.list()
        print("✓ OpenAI key accepted by API.")
    except Exception as e:
        msg = str(e)
        if "insufficient_quota" in msg or "429" in msg:
            print("! OpenAI key recognized but quota is exhausted (429). The app will fall back to local chat.")
        else:
            print(f"! OpenAI check failed: {e}")

def main():
    # Run from project root
    base = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base)
    cfg_path = os.path.join(base, CONFIG_NAME)

    existing = load_existing(cfg_path)
    cfg = deep_merge(DEFAULT_CONFIG, existing)

    print("\n--- Lead Prospector: Key Setup ---\n")
    print("Press Enter to KEEP current values shown in [brackets].\n")

    # Google
    current_google = existing.get("google_api_key") or ""
    shown_google = f"[{current_google}]" if current_google else "[empty]"
    g = input(f"Google Places API key {shown_google}: ").strip()
    if g:
        cfg["google_api_key"] = g

    # OpenAI (optional)
    current_oai = existing.get("openai_api_key") or ""
    shown_oai = "[set]" if current_oai else "[empty]"
    print("OpenAI API key (optional — leave blank to use free local LM Studio/Ollama):")
    oai = getpass.getpass(f"OpenAI key {shown_oai}: ").strip()
    if oai:
        cfg["openai_api_key"] = oai
        cfg["provider"] = "openai"
    else:
        # prefer existing provider if explicitly set, otherwise default to lmstudio
        if not existing.get("provider"):
            cfg["provider"] = "lmstudio"

    write_config(cfg_path, cfg)

    print("\nVerifying keys...")
    verify_google(cfg.get("google_api_key", ""))
    verify_openai(cfg.get("openai_api_key", ""))

    print("\nDone. Launch the app with:")
    print(r'  .\.venv\Scripts\Activate.ps1')
    print(r'  python .\main.py')
    print()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled.")
