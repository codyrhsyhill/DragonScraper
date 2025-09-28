# utils/dedupe.py
from typing import List, Dict, Any
import re

def _norm(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def _domain(url: str) -> str:
    if not url: return ""
    try:
        import tldextract
        ex = tldextract.extract(url)
        if ex.domain and ex.suffix: return f"{ex.domain}.{ex.suffix}".lower()
    except Exception:
        pass
    return ""

def _key(L: Dict[str,Any]) -> str:
    dom = _domain(L.get("website",""))
    if dom: return f"dom::{dom}"
    addr = _norm(L.get("address",""))
    tail = addr.split()[-1] if addr else ""
    return f"name::{_norm(L.get('name',''))}|{tail}"

def merge_duplicates(rows: List[Dict[str,Any]]) -> List[Dict[str,Any]]:
    if not rows: return []
    out: Dict[str,Dict[str,Any]] = {}
    for r in rows:
        k = _key(r)
        if k not in out:
            rr = dict(r)
            rr["emails"] = list({*(rr.get("emails") or [])})
            rr["phones"] = list({*(rr.get("phones") or [])})
            out[k] = rr
        else:
            dst = out[k]
            for field in ["name","address","lat","lon","website"]:
                if not dst.get(field) and r.get(field):
                    dst[field] = r[field]
            for lf in ["emails","phones"]:
                if r.get(lf):
                    dst[lf] = sorted({*(dst.get(lf) or []), *r[lf]})
            if (not dst.get("website")) and r.get("website"):
                dst["website"] = r["website"]
            if not dst.get("source") and r.get("source"):
                dst["source"] = r["source"]
    return list(out.values())
