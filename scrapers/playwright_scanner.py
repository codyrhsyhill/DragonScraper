# scrapers/playwright_scanner.py
from typing import Dict, List
import re
from urllib.parse import urljoin, urlparse

EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(\+?\d[\d\-\s\(\)]{7,}\d)")
OWNER_HINTS = re.compile(r"(owner|founder|managing director|director|principal|proprietor)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", re.I)

_playwright = None
_browser = None
_context = None

def _ensure_browser():
    global _playwright, _browser, _context
    if _browser is not None: return
    from playwright.sync_api import sync_playwright
    _playwright = sync_playwright().start()
    _browser = _playwright.chromium.launch(headless=True)
    _context = _browser.new_context(user_agent="LeadScraperV2/1.7 (Playwright)")

def _clean_text(t: str) -> str:
    t = re.sub(r"\s+", " ", (t or "")).strip()
    return t[:2000]

def _page_text(page) -> str:
    try: return page.inner_text("body", timeout=1000)
    except Exception:
        try: return page.content()
        except Exception: return ""

def _extract_owner(html: str) -> str:
    m = OWNER_HINTS.search(html or "")
    if m: return m.group(2).strip()
    for m in re.finditer(r'"\@type"\s*:\s*"Person"[^{}]*', html or "", re.I):
        seg = m.group(0)
        if re.search(r'"jobTitle"\s*:\s*"(Owner|Founder|Managing Director|Director)"', seg, re.I):
            n = re.search(r'"name"\s*:\s*"([^"]+)"', seg)
            if n: return n.group(1).strip()
    return ""

def _discover_paths(base_url: str, page) -> List[str]:
    paths = set()
    try:
        for a in page.query_selector_all("a[href]"):
            href = (a.get_attribute("href") or "").strip()
            if not href or href.startswith("#"): continue
            url = urljoin(base_url, href)
            p = urlparse(url)
            if p.netloc and urlparse(base_url).netloc and p.netloc != urlparse(base_url).netloc:
                continue
            paths.add(url)
    except Exception:
        pass
    preferred = ["/about", "/team", "/leadership", "/our-story", "/contact", "/meet-the-team", "/who-we-are"]
    pri = [u for u in paths if any(x in u.lower() for x in preferred)]
    sec = [u for u in paths if u not in pri]
    return pri[:6] + sec[:6]

def deep_scan_site(url: str, timeout_sec: int = 20, max_pages: int = 3) -> Dict[str, object]:
    if not url:
        return {"emails": [], "phones": [], "owner": "", "owner_verified": False, "facts": {}, "summary": ""}

    _ensure_browser()
    page = _context.new_page()
    emails: List[str] = []
    phones: List[str] = []
    owner = ""
    facts = {"mentions_emergency": False, "booking": False, "free_quotes": False, "fb_pixel": False, "reviews_mentioned": False}
    summary = ""

    visited = set()
    queue = [url]
    try:
        for _ in range(max_pages):
            if not queue: break
            u = queue.pop(0)
            if u in visited: continue
            visited.add(u)
            try:
                page.goto(u, wait_until="domcontentloaded", timeout=timeout_sec * 1000)
            except Exception:
                continue

            html = page.content() or ""
            body = _page_text(page) or ""
            emails = sorted(set(emails + EMAIL_RE.findall(html)))[:12]
            phones = sorted(set(phones + [" ".join(p.split()) for p in PHONE_RE.findall(html)]))[:12]
            if not owner:
                own = _extract_owner(html)
                if own: owner = own

            low = (html + " " + body).lower()
            if "emergency" in low or "24/7" in low or "24x7" in low: facts["mentions_emergency"] = True
            if "book" in low or "booking" in low or "schedule" in low: facts["booking"] = True
            if "free quote" in low or "free estimate" in low: facts["free_quotes"] = True
            if "connect.facebook.net" in low or "fbq(" in low: facts["fb_pixel"] = True
            if "reviews" in low or "google reviews" in low or "trustpilot" in low or "yell" in low: facts["reviews_mentioned"] = True

            if not summary:
                try: title = page.title() or ""
                except Exception: title = ""
                try: h1 = page.inner_text("h1", timeout=500) or ""
                except Exception: h1 = ""
                try: h2 = page.inner_text("h2", timeout=500) or ""
                except Exception: h2 = ""
                summary = _clean_text(" | ".join([title, h1, h2]))

            for next_url in _discover_paths(u, page):
                if len(queue) >= max_pages: break
                if next_url not in visited: queue.append(next_url)
    finally:
        try: page.close()
        except Exception: pass

    return {
        "emails": emails,
        "phones": phones,
        "owner": owner,
        "owner_verified": bool(owner),
        "facts": facts,
        "summary": summary
    }
