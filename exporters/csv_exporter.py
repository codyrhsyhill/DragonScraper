# exporters/csv_exporter.py
import csv, os
from typing import List, Dict, Any

def export(path: str, leads: List[Dict[str,Any]]):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if not leads:
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write("")
        return
    keys = sorted({k for L in leads for k in L.keys()})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for L in leads:
            row = {k: _as_text(L.get(k)) for k in keys}
            w.writerow(row)

def _as_text(v):
    if v is None: return ""
    if isinstance(v, (list,tuple,set)): return " | ".join(map(str,v))
    if isinstance(v, dict):
        import json
        try: return json.dumps(v, ensure_ascii=False)
        except Exception: return str(v)
    return str(v)
