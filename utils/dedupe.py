# utils/dedupe.py
from typing import Dict, Any, List, Tuple

def _key(L: Dict[str, Any]) -> Tuple[str, str]:
    name = (L.get("name") or "").strip().lower()
    if L.get("lat") is not None and L.get("lon") is not None:
        return (name, f"{float(L['lat']):.5f},{float(L['lon']):.5f}")
    return (name, (L.get("address") or "").strip().lower())

def _merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(a)
    for k, v in b.items():
        if v in (None, "", [], {}): continue
        if k in ("emails","phones"):
            out[k] = sorted(set((out.get(k) or []) + (v or [])))
        elif k in ("website","address","postcode","owner","owner_verified","facts","summary"):
            if not out.get(k): out[k] = v
        else:
            out[k] = out.get(k, v)
    return out

def merge_duplicates(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    bucket = {}
    for r in rows or []:
        k = _key(r)
        if k in bucket:
            bucket[k] = _merge(bucket[k], r)
        else:
            bucket[k] = dict(r)
    return list(bucket.values())
