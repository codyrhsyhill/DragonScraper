import re
from difflib import SequenceMatcher
import tldextract

def norm_domain(url_or_domain):
    if not url_or_domain: return ""
    u = url_or_domain.lower().strip()
    if "://" not in u: u = "http://" + u
    ext = tldextract.extract(u)
    return ".".join([p for p in (ext.domain, ext.suffix) if p])

def norm_name(name):
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())

def similar(a,b,th=0.92):
    return SequenceMatcher(None, a, b).ratio() >= th

def merge_one(a,b):
    for k in ("email","phone","pain_points","openers"):
        a[k] = sorted(set((a.get(k) or []) + (b.get(k) or [])))
    if not a.get("website") and b.get("website"): a["website"] = b["website"]
    if not a.get("owner") and b.get("owner"): a["owner"] = b["owner"]
    # prefer higher priority
    if b.get("priority",0) > a.get("priority",0): a["priority"] = b.get("priority",0)
    return a

def merge_duplicates(leads):
    out = []
    by_domain = {}
    for L in leads:
        dom = norm_domain(L.get("website") or "")
        nm = norm_name(L.get("name",""))
        merged = False
        if dom and dom in by_domain:
            idx = by_domain[dom]
            out[idx] = merge_one(out[idx], L); merged = True
        else:
            for i,E in enumerate(out):
                if dom and norm_domain(E.get("website") or "") == dom and similar(nm, norm_name(E.get("name",""))):
                    out[i] = merge_one(out[i], L); merged = True; break
        if not merged:
            out.append(L)
            if dom: by_domain[dom] = len(out)-1
    return out
