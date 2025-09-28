# exporters/xlsx_exporter.py
from typing import List, Dict, Any
import os
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

def export(path: str, leads: List[Dict[str,Any]]):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Leads"
    if not leads:
        wb.save(path); return
    keys = sorted({k for L in leads for k in L.keys()})
    ws.append(keys)
    for L in leads:
        ws.append([_as_text(L.get(k)) for k in keys])
    # autosize
    for col_idx, k in enumerate(keys, start=1):
        col = get_column_letter(col_idx)
        maxlen = len(str(k))
        for cell in ws[col]:
            if cell.value:
                maxlen = max(maxlen, len(str(cell.value)))
        ws.column_dimensions[col].width = min(maxlen + 2, 60)
    wb.save(path)

def _as_text(v):
    if v is None: return ""
    if isinstance(v, (list,tuple,set)): return " | ".join(map(str,v))
    if isinstance(v, dict):
        import json
        try: return json.dumps(v, ensure_ascii=False)
        except Exception: return str(v)
    return str(v)
