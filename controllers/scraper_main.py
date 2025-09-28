# controllers/scraper_main.py
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Callable

from utils.config import load_config
from utils.dedupe import merge_duplicates
from scrapers.osm_scraper import search_osm
from scrapers.google_scraper import search_google
from scrapers.website_scanner import scan_site

_M_TO_MILES = 1 / 1609.344


def _compute_priority(L: Dict[str, Any], query_text: str = "") -> Dict[str, Any]:
    """Deterministic scoring + banding; recalculated as data improves."""
    q = (query_text or "").lower()
    name = (L.get("name") or "").lower()

    score = 0
    if L.get("source") == "GOOGLE":
        score += 1
    if L.get("website"):
        score += 2
    emails = L.get("emails") or []
    phones = L.get("phones") or []
    score += min(3, len(emails))
    score += min(2, len(phones))
    if L.get("owner_verified"):
        score += 3
    elif L.get("owner"):
        score += 1
    if q and any(tok in name for tok in q.split()):
        score += 1

    if score >= 6:
        band = "HOT";  stars = "★★★★★"
    elif score >= 3:
        band = "WARM"; stars = "★★★☆☆"
    else:
        band = "COLD"; stars = "★☆☆☆☆"

    L["score"] = score
    L["priority"] = stars
    L["priority_band"] = band
    return L


class ScraperController:
    def __init__(
        self,
        status_cb: Callable[[str], None] = lambda s: None,
        on_lead: Callable[[Dict[str, Any]], None] = lambda L: None,
        on_done: Callable[[], None] = lambda: None,
        progress_cb: Callable[[int, str], None] = lambda p, s: None,
    ):
        self.status = status_cb
        self.on_lead = on_lead
        self.on_done = on_done
        self.progress = progress_cb
        self._stop_evt = threading.Event()
        self.cfg = load_config()

    def stop(self):
        self._stop_evt.set()
        self.status("[SCRAPER] Stop requested.")

    def start(self, query: str, location: str, radius_m: int, use_osm: bool, use_google: bool):
        try:
            self._run(query, location, radius_m, use_osm, use_google)
        except Exception as e:
            self.status(f"[SCRAPER FATAL] {e}")
            try:
                self.on_done()
            except Exception:
                pass

    def _yield_partial(self, L: Dict[str, Any], query_text: str):
        if self._stop_evt.is_set():
            return
        L0 = dict(L)
        L0.setdefault("status", "Fetching details...")
        L0["partial"] = True
        _compute_priority(L0, query_text)
        try:
            self.on_lead(L0)
        except Exception:
            pass

    def _run(self, query: str, location: str, radius_m: int, use_osm: bool, use_google: bool):
        self._stop_evt.clear()
        miles = max(1, int(radius_m * _M_TO_MILES))
        self.status(f"Scrape start: '{query}' @ '{location}' within {miles} miles")
        self.progress(5, "Starting...")

        leads: List[Dict[str, Any]] = []
        fetch_targets = []
        if use_osm:
            fetch_targets.append(("OSM", search_osm, {}))
        if use_google:
            key = (self.cfg.get("google_api_key") or "").strip()
            fetch_targets.append(("GOOGLE", search_google, {"api_key": key}))

        if not fetch_targets:
            self.status("[SCRAPER] No sources selected.")
            self.progress(100, "Done")
            self.on_done()
            return

        # --- 1) Fetch in parallel with per-lead streaming ---
        self.progress(10, "Fetching sources...")
        with ThreadPoolExecutor(max_workers=len(fetch_targets)) as pool:
            futs = []
            for name, fn, extra in fetch_targets:
                if name == "OSM":
                    futs.append(
                        (
                            name,
                            pool.submit(
                                fn,
                                query,
                                location,
                                radius_m,
                                self.status,
                                lambda L: self._yield_partial(L, query),
                                self._stop_evt,
                            ),
                        )
                    )
                else:
                    futs.append(
                        (
                            name,
                            pool.submit(
                                fn,
                                query,
                                location,
                                radius_m,
                                extra.get("api_key", ""),
                                self.status,
                                lambda L: self._yield_partial(L, query),
                                self._stop_evt,
                            ),
                        )
                    )

            finished = 0
            for name, fut in futs:
                for f in as_completed([fut]):
                    if self._stop_evt.is_set():
                        break
                    chunk = []
                    try:
                        chunk = f.result() or []
                    except Exception as e:
                        self.status(f"[{name}] ERROR: {e}")

                    if not chunk:
                        self.status(f"[{name}] returned 0 rows.")
                    else:
                        for r in chunk:
                            self._yield_partial(r, query)
                        leads.extend(chunk)

                    finished += 1
                    pct = 10 + int(35 * (finished / max(1, len(futs))))
                    self.progress(min(pct, 45), f"Fetched {name}")

        if self._stop_evt.is_set():
            self.status("Stopped.")
            self.on_done()
            return

        # --- 2) Merge & dedupe (rows already streaming) ---
        self.status("Merging & deduping...")
        self.progress(50, "Merging & deduping")
        merged = merge_duplicates(leads) if leads else []
        if not merged and leads:
            merged = leads

        # Publish merged rows (update in place) before enrichment
        self.progress(60, f"Publishing {len(merged)} leads")
        for L in merged:
            if self._stop_evt.is_set():
                break
            L0 = dict(L)
            L0["partial"] = True
            _compute_priority(L0, query)
            try:
                self.on_lead(L0)
            except Exception:
                pass

        if self._stop_evt.is_set():
            self.status("Stopped.")
            self.on_done()
            return

        # --- 3) Enrich concurrently; stream updates ---
        self.status("Enriching websites...")
        n = max(1, len(merged))
        base = 65
        rng = 30
        done = 0

        def _enrich_one(L: Dict[str, Any]) -> Dict[str, Any]:
            if self._stop_evt.is_set():
                return L
            site = (L.get("website") or "").strip()
            info = scan_site(site) if site and not self._stop_evt.is_set() else {
                "emails": [],
                "phones": [],
                "owner": "",
                "owner_verified": False,
            }

            if info.get("emails"):
                L["emails"] = sorted({*(L.get("emails") or []), *info["emails"]})
            if info.get("phones"):
                L["phones"] = sorted({*(L.get("phones") or []), *info["phones"]})
            if info.get("owner") and not L.get("owner"):
                L["owner"] = info["owner"]
            if info.get("owner_verified"):
                L["owner_verified"] = True

            if not L.get("status") or L.get("status") == "Fetching details...":
                L["status"] = "New"

            _compute_priority(L, query)

            # lightweight defaults (offline-safe)
            pains = "local visibility & conversions"
            L["openers"] = [
                f"Quick one — noticed {pains}. Worth a 2-minute idea on fixing that?",
                f"We help {L.get('name','local firms')} turn missed calls into booked jobs. Want the 10-sec version?",
                "Saw a couple of funnel gaps; fixed this for a nearby firm — can I share how?",
            ]
            L["call_script"] = "Intro → reference pain → ask for owner by name → propose next step."
            L["seen"] = L.get("seen", False)
            L["partial"] = False
            return L

        with ThreadPoolExecutor(max_workers=min(8, len(merged) or 1)) as pool:
            fut_map = {pool.submit(_enrich_one, L): L for L in merged}
            for fut in as_completed(fut_map):
                if self._stop_evt.is_set():
                    break
                try:
                    full = fut.result()
                    self.on_lead(full)  # update in place
                except Exception as e:
                    self.status(f"[ENRICH ERROR] {e}")
                done += 1
                pct = base + int(rng * (done / n))
                self.progress(min(pct, 95), f"Enriching ({done}/{n})")

        self.progress(100, "Done")
        self.status("Scrape complete.")
        try:
            self.on_done()
        except Exception:
            pass
