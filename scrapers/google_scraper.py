# scrapers/google_scraper.py
import time
import requests
from typing import List, Dict, Any, Callable, Optional, Set
from geopy.geocoders import Nominatim

UA = {"User-Agent": "LeadScraperV2/1.0 (GooglePlaces client)"}


def _coords(location: str):
    txt = (location or "").strip()
    if "," in txt:
        try:
            lat, lon = map(float, [p.strip() for p in txt.split(",", 1)])
            return (lat, lon)
        except Exception:
            pass
    try:
        geo = Nominatim(user_agent="lead-scraper-v2-g")
        loc = geo.geocode(txt, timeout=8)
        if loc:
            return (loc.latitude, loc.longitude)
    except Exception:
        pass
    return None


def _lead_from_place(p: Dict[str, Any]) -> Dict[str, Any]:
    g = p.get
    name = g("name", "")
    addr = g("formatted_address") or g("vicinity") or ""
    loc = (g("geometry") or {}).get("location") or {}
    lat = loc.get("lat")
    lon = loc.get("lng")
    website = ""  # TextSearch doesn't include website; enrichment may discover it
    return {
        "source": "GOOGLE",
        "name": name,
        "address": addr,
        "lat": lat,
        "lon": lon,
        "website": website,
        "phones": [],
        "emails": [],
    }


def search_google(
    query: str,
    location: str,
    radius_m: int,
    api_key: str,
    status_cb: Callable[[str], None] = lambda s: None,
    yield_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
    stop_evt=None,
) -> List[Dict[str, Any]]:
    if not api_key:
        status_cb("[GOOGLE] No API key; skipping Google Places.")
        return []

    pos = _coords(location)
    if not pos:
        status_cb("[GOOGLE] Geocoding failed.")
        return []

    lat, lon = pos
    status_cb(f"[GOOGLE] Text Search '{query}' within {int(radius_m/1609.344)} miles...")

    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {
        "query": query,
        "location": f"{lat},{lon}",
        "radius": radius_m,
        "key": api_key,
    }

    out: List[Dict[str, Any]] = []
    seen_place_ids: Set[str] = set()
    page = 0

    while True:
        if stop_evt and stop_evt.is_set():
            break
        r = requests.get(url, params=params, headers=UA, timeout=20)
        r.raise_for_status()
        data = r.json()
        results = data.get("results") or []
        page += 1
        status_cb(f"[GOOGLE] Page {page}...")

        for p in results:
            if stop_evt and stop_evt.is_set():
                break
            pid = p.get("place_id")
            if pid and pid in seen_place_ids:
                continue
            if pid:
                seen_place_ids.add(pid)
            L = _lead_from_place(p)
            out.append(L)
            if yield_cb:
                try:
                    yield_cb(L)  # stream each result
                except Exception:
                    pass

        next_token = data.get("next_page_token")
        if not next_token or (stop_evt and stop_evt.is_set()):
            break
        time.sleep(2.0)  # token activation delay
        params = {"pagetoken": next_token, "key": api_key}

    status_cb(f"[GOOGLE] Collected {len(out)} places.")
    return out
