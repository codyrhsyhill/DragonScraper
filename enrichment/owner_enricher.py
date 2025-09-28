import re, json, time
from urllib.parse import urljoin, urlparse

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from webdriver_manager.chrome import ChromeDriverManager
    SEL_OK = True
except Exception:
    SEL_OK = False

ROLE_HINTS = re.compile(r"\b(owner|founder|ceo|principal|partner|director|manager)\b", re.I)
MAILTO = re.compile(r"mailto:([^?\"'> )]+)", re.I)

def _mk_driver(headless=True, ua="LeadProspector/1.0"):
    opts = Options()
    if headless: opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu"); opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1200,1200")
    if ua: opts.add_argument(f"--user-agent={ua}")
    return webdriver.Chrome(ChromeDriverManager().install(), options=opts)

def _same_site(base, href):
    if not href: return False
    u = urlparse(urljoin(base, href))
    if u.scheme not in ("http","https"): return False
    return urlparse(base).netloc == u.netloc

def _extract_jsonld_people(driver):
    out = []
    for s in driver.find_elements("css selector", "script[type='application/ld+json']"):
        try:
            raw = s.get_attribute("innerText") or "{}"
            data = json.loads(raw)
            items = data if isinstance(data, list) else [data]
            for d in items:
                if isinstance(d, dict) and d.get("@type") in ("Person",):
                    out.append({"name": d.get("name"), "jobTitle": d.get("jobTitle")})
                if isinstance(d, dict) and d.get("@type") in ("Organization",):
                    founder = d.get("founder") or d.get("founders")
                    if isinstance(founder, dict):
                        out.append({"name": founder.get("name"), "jobTitle": "Founder"})
                    if isinstance(founder, list):
                        for f in founder:
                            if isinstance(f, dict):
                                out.append({"name": f.get("name"), "jobTitle": "Founder"})
        except Exception:
            pass
    return out

def _extract_emails_roles(driver):
    html = driver.page_source or ""
    emails = list(set(MAILTO.findall(html)))
    roles = bool(ROLE_HINTS.search(html))
    # Basic meta/OG scan for names
    meta_names = []
    for sel in ["meta[property='og:site_name']","meta[name='author']","meta[name='creator']"]:
        for m in driver.find_elements("css selector", sel):
            v = m.get_attribute("content") or ""
            if v and len(v) <= 80: meta_names.append(v.strip())
    return emails, roles, meta_names

def enrich_owner(website, cfg):
    """
    Returns dict(owner_candidates=[{name,jobTitle}], emails_found=[...], roles_found=bool)
    Safe best-effort: never raises. Requires cfg keys: enabled, headless, max_hops, allowed_paths, per_site_delay_ms, user_agent
    """
    if not cfg.get("enabled") or not SEL_OK or not website:
        return {"owner_candidates": [], "emails_found": [], "roles_found": False}

    try:
        drv = _mk_driver(cfg.get("headless", True), cfg.get("user_agent","LeadProspector/1.0"))
    except Exception:
        return {"owner_candidates": [], "emails_found": [], "roles_found": False}

    out = {"owner_candidates": [], "emails_found": [], "roles_found": False}
    try:
        drv.get(website); time.sleep(cfg.get("per_site_delay_ms",1000)/1000.0)
        out["owner_candidates"].extend(_extract_jsonld_people(drv))
        emails, roles, meta_names = _extract_emails_roles(drv)
        out["emails_found"].extend(emails); out["roles_found"] |= roles
        for n in meta_names:
            out["owner_candidates"].append({"name": n, "jobTitle": None})

        # target allowed paths (about/team/contact/reviews)
        anchors = [a.get_attribute("href") for a in drv.find_elements("css selector", "a[href]")]
        next_urls = []
        for href in anchors:
            try:
                if _same_site(website, href):
                    p = urlparse(urljoin(website, href)).path.lower()
                    if any(p.startswith(ap.lower()) for ap in (cfg.get("allowed_paths") or [])):
                        next_urls.append(urljoin(website, href))
            except Exception:
                pass

        for nxt in next_urls[: int(cfg.get("max_hops", 2))]:
            drv.get(nxt); time.sleep(cfg.get("per_site_delay_ms",1000)/1000.0)
            out["owner_candidates"].extend(_extract_jsonld_people(drv))
            emails, roles, meta_names = _extract_emails_roles(drv)
            out["emails_found"].extend(emails); out["roles_found"] |= roles
            for n in meta_names:
                out["owner_candidates"].append({"name": n, "jobTitle": None})

        # dedupe
        seen = set(); uniq = []
        for p in out["owner_candidates"]:
            key = (p.get("name"), p.get("jobTitle"))
            if (p.get("name") or p.get("jobTitle")) and key not in seen:
                uniq.append(p); seen.add(key)
        out["owner_candidates"] = uniq
        out["emails_found"] = sorted(set(out["emails_found"]))
    except Exception:
        pass
    finally:
        try: drv.quit()
        except Exception: pass
    return out
