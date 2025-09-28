# utils/memory.py
import json
import os
from typing import Dict, Any
import tldextract

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
SEEN_PATH = os.path.abspath(os.path.join(DATA_DIR, "seen_leads.json"))

def _ensure():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(SEEN_PATH):
        with open(SEEN_PATH, "w", encoding="utf-8") as f:
            json.dump({"keys": []}, f)

def _load():
    _ensure()
    with open(SEEN_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def _save(payload):
    with open(SEEN_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

def _norm(s: str) -> str:
    return (s or "").strip().lower()

def key_for(lead: Dict[str, Any]) -> str:
    # Prefer domain when possible
    domain = ""
    if lead.get("website"):
        ext = tldextract.extract(lead["website"])
        if ext.registered_domain:
            domain = ext.registered_domain
    if domain:
        return f"domain::{_norm(domain)}"
    # Fallback to name + location-ish
    name = _norm(lead.get("name", ""))
    addr = _norm(lead.get("address", "")) or _norm(lead.get("city","")) or _norm(lead.get("postcode",""))
    return f"name_addr::{name}|{addr}"

def is_seen(lead: Dict[str, Any]) -> bool:
    payload = _load()
    k = key_for(lead)
    return k in set(payload.get("keys", []))

def mark_seen(lead: Dict[str, Any]):
    payload = _load()
    k = key_for(lead)
    keys = set(payload.get("keys", []))
    if k:
        keys.add(k)
    payload["keys"] = sorted(keys)
    _save(payload)
