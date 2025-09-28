from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urljoin, urlparse
import re, time, json

PERSON_HINTS = re.compile(r"(owner|founder|ceo|principal|partner|director|manager)", re.I)
MAILTO = re.compile(r"mailto:([^?]+)", re.I)

def _mk_driver(headless: bool, user_agent: str):
    opts = Options()
    if headless: opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1200,1200")
    if user_agent:
        opts.add_argument(f"--user-agent={user_agent}")
    return webdriver.Chrome(ChromeDriverManager().install(), options=opts)

def _extract_jsonld_people(driver):
    found = []
    for s in driver.find_elements("css selector", "script[type='application/ld+json']"):
        try:
            data = json.loads(s.get_attribute("innerText") or "{}")
            blobs = data if isinstance(data, list) else [data]
            for d in blobs:
                if isinstance(d, dict) and d.get("@type") in ("Person",):
                    found.append({"name": d.get("name"), "jobTitle": d.get("jobTitle")})
        except Exception:
            pass
    return found

def _extract_emails_roles(driver):
    html = driver.page_source or ""
    emails = list(set(MAILTO.findall(html)))
    roles_found = bool(PERSON_HINTS.search(html))
    return emails, roles_found

class SeleniumCrawler:
    def __init__(self, cfg=None):
        self.cfg = cfg or {}
        self.cfg.setdefault("enabled", True)
        self.cfg.setdefault("headless", True)
        self.cfg.setdefault("max_hops", 2)
        self.cfg.setdefault("allowed_paths", ["/about", "/team", "/contact", "/our-story"])
        self.cfg.setdefault("per_site_delay_ms", 1200)
        self.cfg.setdefault("user_agent", "LeadProspector/1.0")

    def _same_site_allowed(self, base, href):
        if not href: return False
        u = urlparse(urljoin(base, href))
        if u.scheme not in ("http","https"): return False
        base_host = urlparse(base).netloc
        if u.netloc and base_host and u.netloc != base_host:
            return False
        return any(u.path.lower().startswith(p.lower()) for p in (self.cfg.get("allowed_paths") or []))

    def enrich(self, url: str):
        if not self.cfg.get("enabled"):
            return {"owner_candidates": [], "emails_found": [], "roles_found": False}
        drv = _mk_driver(self.cfg.get("headless", True), self.cfg.get("user_agent", ""))
        out = {"owner_candidates": [], "emails_found": [], "roles_found": False}
        try:
            drv.get(url); time.sleep(self.cfg["per_site_delay_ms"]/1000.0)
            out["owner_candidates"].extend(_extract_jsonld_people(drv))
            emails, roles = _extract_emails_roles(drv)
            out["emails_found"].extend(emails); out["roles_found"] = out["roles_found"] or roles

            anchors = [a.get_attribute("href") for a in drv.find_elements("css selector", "a[href]")]
            next_urls = [u for u in anchors if self._same_site_allowed(url, u)]
            for nxt in next_urls[: int(self.cfg.get("max_hops", 2))]:
                drv.get(nxt); time.sleep(self.cfg["per_site_delay_ms"]/1000.0)
                out["owner_candidates"].extend(_extract_jsonld_people(drv))
                emails, roles = _extract_emails_roles(drv)
                out["emails_found"].extend(emails); out["roles_found"] = out["roles_found"] or roles

            # dedupe people and emails
            uniq_people, seen = [], set()
            for p in out["owner_candidates"]:
                key = (p.get("name"), p.get("jobTitle"))
                if key not in seen:
                    uniq_people.append(p); seen.add(key)
            out["owner_candidates"] = uniq_people
            out["emails_found"] = list(set(out["emails_found"]))
            return out
        finally:
            try: drv.quit()
            except Exception: pass
