# scrapers/google_scraper.py
import time, requests
from typing import List, Dict
from utils.config import load_config

def _geocode_google(addr: str, key: str) -> tuple[float,float] | None:
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    r = requests.get(url, params={"address": addr, "key": key}, timeout=20)
    js = r.json()
    if js.get("status") == "OK" and js.get("results"):
        loc = js["results"][0]["geometry"]["location"]
        return (loc["lat"], loc["lng"])
    return None

GOOGLE_TYPES = {
    "roofing businesses": "roofing_contractor",
    "roofer": "roofing_contractor",
    "restaurant": "restaurant",
    "plumber": "plumber",
    "electrician": "electrician"
}

def search_google(query: str, location: str, radius_m: int, status_cb=lambda s: None) -> List[Dict]:
    cfg = load_config()
    key = cfg.get("google_api_key") or ""
    if not key:
        status_cb("[GOOGLE] Missing google_api_key in config.json")
        return []
    ll = _geocode_google(location, key)
    if not ll:
        status_cb("[GOOGLE] Geocoding failed.")
        return []
    lat, lng = ll
    gtype = GOOGLE_TYPES.get(query.strip().lower(), None)
    if gtype:
        status_cb(f"[GOOGLE] Using type='{gtype}' for query '{query}'")
    else:
        status_cb(f"[GOOGLE] Using textsearch for '{query}'")
    out = []
    # Use Nearby Search if we have a type, else Text Search
    if gtype:
        base = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
        params = {"key": key, "location": f"{lat},{lng}", "radius": radius_m, "type": gtype}
    else:
        base = "https://maps.googleapis.com/maps/api/place/textsearch/json"
        params = {"key": key, "query": f"{query} in {location}"}
    next_page = None
    for _ in range(3):
        if next_page:
            params["pagetoken"] = next_page
            time.sleep(2.1)  # next_page_token delay
        r = requests.get(base, params=params, timeout=25)
        js = r.json()
        for it in js.get("results", []):
            out.append({
                "source": "Google",
                "name": it.get("name") or "",
                "address": it.get("formatted_address") or it.get("vicinity") or "",
                "website": "",   # filled in by details call if desired
                "phones": [],
                "emails": [],
                "lat": (it.get("geometry") or {}).get("location", {}).get("lat"),
                "lng": (it.get("geometry") or {}).get("location", {}).get("lng"),
                "place_id": it.get("place_id")
            })
        next_page = js.get("next_page_token")
        if not next_page:
            break
    status_cb(f"[GOOGLE] {len(out)} raw leads.")
    # Optional: fetch details for website/phone (1 extra call per place)
    details_base = "https://maps.googleapis.com/maps/api/place/details/json"
    details_fields = "website,formatted_phone_number"
    final = []
    for p in out:
        try:
            r = requests.get(details_base, params={"place_id": p["place_id"], "fields": details_fields, "key": key}, timeout=20)
            dj = r.json()
            if dj.get("status") == "OK":
                res = dj.get("result", {})
                if res.get("website"): p["website"] = res["website"]
                if res.get("formatted_phone_number"): p["phones"] = [res["formatted_phone_number"]]
        except Exception:
            pass
        final.append(p)
    return final
