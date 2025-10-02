# controllers/scraper_main.py
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Callable, Optional

from utils.config import load_config
from utils.geo import geocode_osm, strict_filter

# ---- safe imports ----
try:
    from utils.dedupe import merge_duplicates
except Exception:
    def merge_duplicates(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        keyset, out = set(), []
        for r in rows or []:
            name = (r.get("name") or "").strip().lower()
            if r.get("lat") is not None and r.get("lon") is not None:
                k = (name, f"{float(r['lat']):.5f},{float(r['lon']):.5f}")
            else:
                k = (name, (r.get("address") or "").strip().lower())
            if k in keyset: continue
            keyset.add(k); out.append(r)
        return out

try:
    from scrapers.google_scraper import search_google
except Exception:
    def search_google(*_args, **_kwargs): return []

try:
    from scrapers.osm_scraper import search_osm
except Exception:
    def search_osm(*_args, **_kwargs): return []

try:
    from scrapers.website_scanner import scan_site
except Exception:
    def scan_site(_url: str): return {"emails": [], "phones": [], "owner": "", "owner_verified": False}

try:
    from scrapers.playwright_scanner import deep_scan_site
except Exception:
    def deep_scan_site(_url: str, timeout_sec: int = 20, max_pages: int = 3):
        return {"emails": [], "phones": [], "owner": "", "owner_verified": False, "facts": {}, "summary": ""}

try:
    from ai.training_store import TrainingStore
    from ai.profile_engine import build_profile
except Exception:
    class TrainingStore:
        def get_notes(self): return ""
    def build_profile(_notes: str) -> dict: return {"keywords": []}


class _BasicRanker:
    def rank(self, lead: Dict[str, Any], query_text: str = "", profile_keywords: List[str] = None) -> Dict[str, Any]:
        score = 0
        if (lead.get("source") or "").upper() == "GOOGLE": score += 1
        if lead.get("website"): score += 2
        score += min(3, len(lead.get("emails") or []))
        score += min(2, len(lead.get("phones") or []))
        if lead.get("owner_verified"): score += 3
        elif (lead.get("owner") or "").strip(): score += 1
        q_toks = {t for t in (query_text or "").lower().split() if len(t) >= 3}
        n_toks = {t for t in (lead.get("name") or "").lower().split() if len(t) >= 3}
        if q_toks & n_toks: score += 1
        kws = set(profile_keywords or [])
        hay = " ".join([lead.get("name",""), lead.get("address",""), lead.get("website",""),
                        " ".join(lead.get("emails") or []), " ".join(lead.get("phones") or [])]).lower()
        boost = 0
        for kw in kws:
            if kw and kw.lower() in hay:
                boost += 1
                if boost >= 2: break
        score += min(2, boost)
        band, stars = "COLD", "★☆☆☆☆"
        if score >= 6: band, stars = "HOT", "★★★★★"
        elif score >= 3: band, stars = "WARM", "★★★☆☆"
        lead["score"] = score; lead["priority_band"] = band; lead["priority"] = stars
        return lead


class ScraperController:
    def __init__(
        self,
        status_cb: Callable[[str], None],
        on_lead: Callable[[Dict[str, Any]], None],
        on_done: Callable[[], None],
        progress_cb: Callable[[int, str], None],
        asset_cb: Optional[Callable[[Dict[str, Any], str, int], Dict[str, Any]]] = None,
    ):
        self.status = status_cb or (lambda _s: None)
        self.on_lead = on_lead or (lambda _L: None)
        self.on_done = on_done or (lambda: None)
        self.progress = progress_cb or (lambda _p, _s: None)
        self._asset_cb = asset_cb
        self._stop_evt = threading.Event()
        self.cfg = load_config()
        self._ranker = _BasicRanker()
        self._enrichment_cfg = (self.cfg or {}).get("enrichment", {})
        self._enrich_workers = max(1, min(8, int(self._enrichment_cfg.get("workers", 4))))

    def stop(self):
        self._stop_evt.set()

    def _emit_partial(self, L: Dict[str, Any], query: str, profile_keywords: List[str]):
        L = dict(L)
        L.setdefault("status", "Fetching details…")
        L.setdefault("emails", []); L.setdefault("phones", [])
        L.setdefault("owner", "");   L.setdefault("owner_verified", False)
        self._ranker.rank(L, query, profile_keywords)
        try: self.on_lead(L)
        except Exception: pass

    def start(self, query: str, location: str, radius_m: int, use_osm: bool, use_google: bool):
        self._stop_evt.clear()
        miles = int(round(radius_m / 1609.34)) if radius_m else 0
        self.progress(5, "Starting...")
        self.status(f"Scrape start: '{query}' @ '{location}' within {miles} miles")

        # center for strict filtering
        center = geocode_osm(location)
        if not center:
            self.status("[SCRAPER] Could not geocode center; aborting.")
            self.progress(100, "Done"); self.on_done(); return

        # training keywords
        try:
            store = TrainingStore(); profile = build_profile(store.get_notes())
            profile_keywords = profile.get("keywords", [])
        except Exception:
            profile_keywords = []

        # select sources
        self.progress(10, "Fetching sources...")
        fetch_targets = []
        if use_osm:    fetch_targets.append(("OSM", search_osm, {}))
        if use_google:
            api_key = (self.cfg or {}).get("google_api_key") or ""
            if api_key: fetch_targets.append(("GOOGLE", search_google, {"api_key": api_key}))
            else:       self.status("[GOOGLE] Missing google_api_key in config.json")

        if not fetch_targets:
            self.status("[SCRAPER] No sources selected.")
            self.progress(100, "Done"); self.on_done(); return

        rows_all: List[Dict[str, Any]] = []

        # run sources in parallel
        with ThreadPoolExecutor(max_workers=len(fetch_targets)) as pool:
            fut_map = {}
            for name, fn, extra in fetch_targets:
                if name == "OSM":
                    fut = pool.submit(fn, query, location, radius_m,
                                      self.status,
                                      lambda L, q=query: self._emit_partial(L, q, profile_keywords),
                                      self._stop_evt)
                else:
                    fut = pool.submit(fn, query, location, radius_m,
                                      extra.get("api_key",""),
                                      self.status,
                                      lambda L, q=query: self._emit_partial(L, q, profile_keywords),
                                      self._stop_evt)
                fut_map[fut] = name

            finished = 0; total = len(fut_map) or 1
            for fut in as_completed(fut_map):
                name = fut_map[fut]
                try: rows = fut.result() or []
                except Exception as e:
                    rows = []; self.status(f"[{name}] ERROR: {e}")
                rows_all.extend(rows)
                finished += 1
                pct = 10 + int(35 * finished / total)
                self.progress(pct, f"Fetched {name}")

        if self._stop_evt.is_set():
            self.progress(100, "Stopped"); self.on_done(); return

        # strict radius BEFORE dedupe (drop out-of-circle)
        s_cfg = (self.cfg or {}).get("strict_radius", {}) or {}
        tol = int(s_cfg.get("tolerance_m", 0))
        geocode_missing = bool(s_cfg.get("geocode_missing", False))
        max_geo = int(s_cfg.get("max_geocodes", 0))
        rows_all = strict_filter(rows_all, center, radius_m, tol, geocode_missing, max_geo)

        # merge & dedupe
        self.progress(50, "Merging & deduping")
        merged = merge_duplicates(rows_all)

        if not merged:
            self.status("[SCRAPER] No results inside the radius.")
            self.progress(100, "Done"); self.on_done(); return

        # enrichment (requests + optional Playwright)
        self.progress(60, "Enriching websites...")

        def _enrich_one(L: Dict[str, Any]) -> Dict[str, Any]:
            if self._stop_evt.is_set(): return L
            L = dict(L)
            info = {}
            try:
                info = scan_site(L.get("website") or "")
            except Exception as exc:
                self.status(f"[ENRICH] {L.get('name','?')}: {exc}")

            # optional deep scan
            try:
                mode = (self._enrichment_cfg.get("mode") or "playwright").lower()
                needs_deep = (not info.get("emails")) and (not info.get("phones")) and (not info.get("owner"))
                if mode in ("playwright","hybrid") and (needs_deep or mode == "playwright"):
                    d = deep_scan_site(
                        L.get("website") or "",
                        timeout_sec=int(self._enrichment_cfg.get("timeout_sec", 20)),
                        max_pages=int(self._enrichment_cfg.get("max_pages", 3))
                    )
                    if d.get("emails"): info["emails"] = sorted(set((info.get("emails") or []) + (d.get("emails") or [])))
                    if d.get("phones"): info["phones"] = sorted(set((info.get("phones") or []) + (d.get("phones") or [])))
                    if d.get("owner") and not info.get("owner"):
                        info["owner"] = d["owner"]; info["owner_verified"] = True
                    if d.get("facts"):   L["facts"]   = d["facts"]
                    if d.get("summary"): L["summary"] = d["summary"]
            except Exception as exc:
                self.status(f"[Playwright] {exc}")

            # merge enrichment
            L.setdefault("emails", []); L.setdefault("phones", [])
            if info.get("emails"): L["emails"] = sorted(set((L.get("emails") or []) + info["emails"]))
            if info.get("phones"): L["phones"] = sorted(set((L.get("phones") or []) + info["phones"]))
            if info.get("owner") and not L.get("owner"): L["owner"] = info["owner"]
            if info.get("owner_verified"): L["owner_verified"] = True
            if not L.get("status") or L.get("status") == "Fetching details…": L["status"] = "New"

            # scoring with profile
            self._ranker.rank(L, query, profile_keywords)

            # optional AI assets
            if self._asset_cb:
                try:
                    assets = self._asset_cb(dict(L), query, int(L.get("user_rating") or 0)) or {}
                    for k in ("openers", "pain_points", "call_script", "owner", "owner_verified"):
                        v = assets.get(k)
                        if v: L[k] = v
                except Exception as exc:
                    self.status(f"[ASSETS] {exc}")

            L["partial"] = False
            return L

        n = max(1, len(merged))
        done = 0
        with ThreadPoolExecutor(max_workers=min(self._enrich_workers, n)) as pool:
            fut_map = {pool.submit(_enrich_one, L): L for L in merged}
            for fut in as_completed(fut_map):
                if self._stop_evt.is_set(): break
                try:
                    full = fut.result()
                    self.on_lead(full)
                except Exception as e:
                    self.status(f"[ENRICH ERROR] {e}")
                done += 1
                pct = 60 + int(35 * done / n)
                self.progress(min(pct, 95), f"Enriching ({done}/{n})")

        self.progress(100, "Done")
        self.status("Scrape complete.")
        try: self.on_done()
        except Exception: pass
