# scrapers/website_scanner.py
from typing import Dict, List
import re, json
import requests

EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(\+?\d[\d\-\s\(\)]{7,}\d)")

def _fetch(url: str, timeout=10) -> str:
    if not url: return ""
    try:
        headers = {"User-Agent": "LeadScraperV2/1.7 (+https://local.app)"}
        r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        r.raise_for_status()
        return r.text or ""
    except Exception:
        return ""

def _extract_owner_from_jsonld(html: str) -> str:
    try:
        for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.I|re.S):
            js = m.group(1)
            data = json.loads(js)
            if isinstance(data, dict):
                blobs = [data]
            elif isinstance(data, list):
                blobs = data
            else:
                continue
            for b in blobs:
                if isinstance(b, dict) and (b.get("@type") == "Person"):
                    jt = (b.get("jobTitle") or "")
                    if re.search(r"(Owner|Founder|Managing Director|Director)", jt, re.I):
                        nm = b.get("name")
                        if nm: return nm
    except Exception:
        pass
    return ""

def scan_site(url: str) -> Dict[str, object]:
    html = _fetch(url)
    emails = sorted(set(EMAIL_RE.findall(html)))[:8]
    phones = sorted(set([" ".join(p.split()) for p in PHONE_RE.findall(html)]))[:8]
    owner = _extract_owner_from_jsonld(html)
    owner_verified = bool(owner)
    return {"emails": emails, "phones": phones, "owner": owner, "owner_verified": owner_verified}
