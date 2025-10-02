# utils/cache.py
import os, json, time, hashlib, pathlib
from typing import Any, Optional

BASE = pathlib.Path("data/cache")
BASE.mkdir(parents=True, exist_ok=True)

def _ns_dir(namespace: str) -> pathlib.Path:
    d = BASE / namespace
    d.mkdir(parents=True, exist_ok=True)
    return d

def _path_for(namespace: str, key: str) -> pathlib.Path:
    h = hashlib.sha1(key.encode("utf-8","ignore")).hexdigest()
    return _ns_dir(namespace) / f"{h}.json"

def load_json_cache(namespace: str, key: str, ttl_seconds: int) -> Optional[Any]:
    p = _path_for(namespace, key)
    if not p.exists():
        return None
    try:
        age = time.time() - p.stat().st_mtime
        if age > ttl_seconds:
            return None
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def store_json_cache(namespace: str, key: str, value: Any) -> None:
    p = _path_for(namespace, key)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)
        tmp.replace(p)
    except Exception:
        pass

def prune_json_cache(namespace: str, max_files: int = 500) -> None:
    d = _ns_dir(namespace)
    files = sorted([p for p in d.glob("*.json")], key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files[max_files:]:
        try:
            p.unlink()
        except Exception:
            pass
