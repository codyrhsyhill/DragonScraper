# scrapers/osm_scraper.py
from utils.config import load_config
from typing import Dict, Any, Callable, List, Tuple
import time, math, requests

def _headers():
    return {"User-Agent": "LeadScraperV2/1.7 (OSM client; contact: support@local.app)"}

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass.openstreetmap.ru/api/interpreter",
]

def _coords_for(location: str) -> Tuple[float, float]:
    # Nominatim geocode
    url = "https://nominatim.openstreetmap.org/search"
    r = requests.get(url, params={"q": location, "format": "jsonv2", "limit": 1}, headers=_headers(), timeout=15)
    r.raise_for_status()
    js = r.json()
    if js:
        return float(js[0]["lat"]), float(js[0]["lon"])
    return None

def _overpass_query(center_lat: float, center_lon: float, radius_m: int, kind: str) -> str:
    # 'kind' in {'trade','name'}
    if kind == "trade":
        q = """
        (
          node(around:{r},{lat},{lon})[craft=roofer];
          node(around:{r},{lat},{lon})[shop][name~"roof", i];
          node(around:{r},{lat},{lon})[office=company][name~"roof", i];
          way(around:{r},{lat},{lon})[craft=roofer];
          way(around:{r},{lat},{lon})[shop][name~"roof", i];
          way(around:{r},{lat},{lon})[office=company][name~"roof", i];
        );
        out center tags;
        """.format(r=radius_m, lat=center_lat, lon=center_lon)
    else:
        q = """
        (
          node(around:{r},{lat},{lon})[name~"roof", i];
          way(around:{r},{lat},{lon})[name~"roof", i];
        );
        out center tags;
        """.format(r=radius_m, lat=center_lat, lon=center_lon)
    return q

def _emit_osm_el(el: Dict[str, Any], yield_cb: Callable[[Dict[str, Any]], None]):
    t = el.get("tags", {}) or {}
    name = t.get("name") or t.get("alt_name") or ""
    lat = el.get("lat") or (el.get("center") or {}).get("lat")
    lon = el.get("lon") or (el.get("center") or {}).get("lon")
    addr = ", ".join(filter(None, [
        t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:city"), t.get("addr:postcode")
    ]))
    website = t.get("website") or t.get("contact:website") or ""
    email = t.get("email") or t.get("contact:email") or ""
    phone = t.get("phone") or t.get("contact:phone") or ""
    L = {
        "source": "OSM",
        "name": name,
        "address": addr,
        "postcode": t.get("addr:postcode") or "",
        "lat": lat, "lon": lon,
        "website": website,
        "emails": [email] if email else [],
        "phones": [phone] if phone else [],
        "status": "New",
        "partial": True,
    }
    yield_cb(L)
    return L

def _query_overpass(q: str, status_cb, timeout_sec: int):
    for m in MIRRORS:
        try:
            r = requests.post(m, data=q.encode("utf-8"), headers=_headers(), timeout=timeout_sec)
            r.raise_for_status()
            js = r.json()
            return js.get("elements", []) or []
        except Exception as e:
            status_cb(f"[OSM] Overpass error on {m}: {e}")
            continue
    return []

def _fallback_nominatim(query: str, location: str, radius_m: int, status_cb, limit=25):
    url = "https://nominatim.openstreetmap.org/search"
    r = requests.get(url, params={"q": f"{query} {location}", "format": "jsonv2", "limit": limit},
                     headers=_headers(), timeout=20)
    r.raise_for_status()
    js = r.json() or []
    status_cb(f"[OSM Fallback] Nominatim returned {len(js)} places.")
    out = []
    for it in js:
        L = {
            "source": "OSM",
            "name": it.get("display_name","").split(",")[0],
            "address": it.get("display_name",""),
            "postcode": it.get("address",{}).get("postcode","") if isinstance(it.get("address"), dict) else "",
            "lat": float(it["lat"]), "lon": float(it["lon"]),
            "website": "", "emails": [], "phones": [],
            "status": "New", "partial": True
        }
        out.append(L)
    return out

def search_osm(query: str, location: str, radius_m: int,
               status_cb, yield_cb, stop_evt) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    status_cb(f"[OSM] Searching '{query}' within {int(round(radius_m/1609.34))} miles...")

    center = _coords_for(location)
    if not center:
        status_cb("[OSM] Could not geocode center."); return rows
    lat, lon = center

    cfg = load_config() or {}
    ocfg = (cfg.get("osm") or {})
    timeout_sec = int(ocfg.get("timeout_sec", 14))

    # Trade query
    if not stop_evt.is_set():
        els = _query_overpass(_overpass_query(lat, lon, int(radius_m), "trade"), status_cb, timeout_sec)
        status_cb(f"[OSM] Tile 1/3 (trade) → {len(els)}")
        for e in els:
            if stop_evt.is_set(): break
            rows.append(_emit_osm_el(e, yield_cb))

    # Name query
    if not stop_evt.is_set():
        els = _query_overpass(_overpass_query(lat, lon, int(radius_m), "name"), status_cb, timeout_sec)
        status_cb(f"[OSM] Tile 1/3 (name) → {len(els)}")
        for e in els:
            if stop_evt.is_set(): break
            rows.append(_emit_osm_el(e, yield_cb))

    if stop_evt.is_set(): return rows
    if not rows:
        status_cb("[OSM] Overpass unresponsive; switching to fallback.")
        rows = _fallback_nominatim(query, location, radius_m, status_cb)

    if not rows:
        status_cb("[OSM] No mapped results in OSM for this radius.")
    return rows
