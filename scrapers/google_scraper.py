# scrapers/google_scraper.py
from typing import Dict, Any, Callable, List
import time, requests

UA = {"User-Agent": "LeadScraperV2/1.7 (+https://local.app)"}

def _geocode(location: str, api_key: str):
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    r = requests.get(url, params={"address": location, "key": api_key}, headers=UA, timeout=15)
    r.raise_for_status()
    js = r.json()
    if js.get("results"):
        g = js["results"][0]["geometry"]["location"]
        return g["lat"], g["lng"]
    return None

def search_google(query: str, location: str, radius_m: int, api_key: str,
                  status_cb: Callable[[str], None],
                  yield_cb: Callable[[Dict[str, Any]], None],
                  stop_evt) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not api_key:
        status_cb("[GOOGLE] Missing API key."); return rows

    # Text Search with location bias
    center = _geocode(location, api_key)
    if not center:
        status_cb("[GOOGLE] Could not geocode center."); return rows
    lat, lon = center
    radius = min(int(radius_m), 50000)  # API cap

    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {"query": query, "location": f"{lat},{lon}", "radius": radius, "key": api_key}

    page = 0
    while True:
        if stop_evt.is_set(): break
        r = requests.get(url, params=params, headers=UA, timeout=20)
        r.raise_for_status()
        js = r.json()
        res = js.get("results", []) or []
        page += 1
        status_cb(f"[GOOGLE] Page {page} → {len(res)} results")
        for p in res:
            if stop_evt.is_set(): break
            name = p.get("name")
            geom = p.get("geometry", {}).get("location", {})
            L = {
                "source": "GOOGLE",
                "name": name,
                "address": p.get("formatted_address") or "",
                "lat": geom.get("lat"),
                "lon": geom.get("lng"),
                "website": "",  # Text Search doesn’t include website; enrichment will try
                "status": "New",
                "partial": True
            }
            rows.append(L); yield_cb(L)

        nxt = js.get("next_page_token")
        if not nxt: break
        params = {"pagetoken": nxt, "key": api_key}
        time.sleep(2.0)  # token activation delay

    status_cb(f"[GOOGLE] Collected {len(rows)} places.")
    return rows
