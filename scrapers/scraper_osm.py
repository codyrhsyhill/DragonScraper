# scrapers/osm_scraper.py
import os
import re
import json
import time
import requests
from typing import List, Dict, Callable, Optional, Tuple
from geopy.geocoders import Nominatim

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Map common niches → OSM tag selectors that are precise (avoids “random nearby”).
OSM_TAG_MAP = {
    "roof": 'craft="roofer"',
    "roofer": 'craft="roofer"',
    "roofing contractor": 'craft="roofer"',

    "dentist": 'amenity="dentist"',
    "dental": 'amenity="dentist"',

    "plumber": 'craft="plumber"',
    "plumbing": 'craft="plumber"',

    "electrician": 'craft="electrician"',
    "electrical": 'craft="electrician"',

    "marketing agency": 'office="advertising"',
    "advertising": 'office="advertising"',

    "restaurant": 'amenity="restaurant"',

    "beauty salon": 'shop="beauty"',
    "hairdresser": 'shop="hairdresser"',
    "hair salon": 'shop="hairdresser"',

    "car repair": 'shop="car_repair"',
    "garage": 'shop="car_repair"',

    "landscaper": 'craft="gardener"',
    "painter": 'craft="painter"',

    "accountant": 'office="accountant"'
}

def _project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _status(cb: Callable[[str], None], msg: str):
    try:
        cb(msg)
    except Exception:
        pass

def _geocode_location(location: str, status_cb: Callable[[str], None]) -> Optional[Tuple[float, float]]:
    try:
        geo = Nominatim(user_agent="LeadProspector-Geocoder", timeout=15)
        r = geo.geocode(location)
        if not r:
            _status(status_cb, f"[OSM] Could not geocode location: {location}")
            return None
        return (r.latitude, r.longitude)
    except Exception as e:
        _status(status_cb, f"[OSM] Geocoding failed: {e}")
        return None

def _tag_selector_for_query(query: str) -> Optional[str]:
    q = (query or "").strip().lower()
    if not q:
        return None
    # raw "key=value" passed by user
    m = re.match(r"^\s*([a-z:_-]+)\s*=\s*([a-z0-9:_-]+)\s*$", q, re.I)
    if m:
        key, val = m.group(1), m.group(2)
        return f'{key}="{val}"'

    # mapped tag
    matches = [(k, v) for k, v in OSM_TAG_MAP.items() if k in q]
    if matches:
        matches.sort(key=lambda kv: len(kv[0]), reverse=True)
        return matches[0][1]

    return None

def _build_query(lat: float, lon: float, radius_m: int, selector: Optional[str], raw_query: str) -> str:
    around = f"(around:{int(max(50, min(50000, radius_m)))},{lat:.6f},{lon:.6f})"
    if selector:
        filt = f"[{selector}]"
        tmpl = f"""
        [out:json][timeout:25];
        (
          node{around}{filt};
          way{around}{filt};
          relation{around}{filt};
        );
        out center tags;
        """
        return tmpl
    # fallback: name regex search (case-insensitive)
    safe = re.sub(r'["\\]', '', raw_query)
    filt = f'[name~"(?i){safe}"]'
    tmpl = f"""
    [out:json][timeout:25];
    (
      node{around}{filt};
      way{around}{filt};
      relation{around}{filt};
    );
    out center tags;
    """
    return tmpl

def _run_overpass(q: str, status_cb) -> Optional[Dict]:
    try:
        r = requests.post(OVERPASS_URL, data={"data": q}, timeout=25)
        if r.status_code != 200:
            _status(status_cb, f"[OSM] HTTP {r.status_code}")
            return None
        return r.json()
    except Exception as e:
        _status(status_cb, f"[OSM ERROR] {e}")
        return None

def _assemble_address(tags: Dict) -> str:
    parts = []
    for k in ["addr:housenumber", "addr:street", "addr:suburb", "addr:city", "addr:postcode", "addr:state", "addr:country"]:
        v = tags.get(k)
        if v:
            parts.append(v)
    return ", ".join(parts)

def _element_center(el: Dict) -> Tuple[Optional[float], Optional[float]]:
    if "lat" in el and "lon" in el:
        return el["lat"], el["lon"]
    if "center" in el:
        c = el["center"]
        return c.get("lat"), c.get("lon")
    return None, None

def _assemble_lead(el: Dict) -> Dict:
    tags = el.get("tags", {}) or {}
    name = tags.get("name", "").strip()
    address = _assemble_address(tags)
    website = (tags.get("contact:website") or tags.get("website") or "").strip()
    email = []
    for k in ("contact:email", "email"):
        if tags.get(k):
            email.append(tags.get(k).strip().lower())
    phone = []
    for k in ("contact:phone", "phone"):
        if tags.get(k):
            phone.append(tags.get(k).strip())
    lat, lon = _element_center(el)
    return {
        "source": "osm",
        "osm_id": el.get("id"),
        "name": name,
        "address": address,
        "lat": lat,
        "lon": lon,
        "website": website,
        "phone": phone,
        "email": email,
        "category": [],
    }

# ----------------------------
# Public entry point
# ----------------------------
def search_nearby(query: str,
                  location: str,
                  radius_m: int,
                  max_results: int,
                  status_cb: Callable[[str], None] = lambda m: None) -> List[Dict]:
    latlon = _geocode_location(location, status_cb)
    if not latlon:
        return []
    lat, lon = latlon

    selector = _tag_selector_for_query(query)
    if selector:
        _status(status_cb, f"[OSM] Using selector {selector} for '{query}'")
    else:
        _status(status_cb, f"[OSM] Falling back to name-match for '{query}'")

    q = _build_query(lat, lon, radius_m, selector, query)
    data = _run_overpass(q, status_cb)
    if not data:
        _status(status_cb, "[OSM] No data returned.")
        return []

    els = data.get("elements", []) or []
    # filter out nameless
    leads: List[Dict] = []
    for el in els:
        if len(leads) >= max_results:
            break
        tags = el.get("tags", {}) or {}
        if not tags.get("name"):
            continue
        leads.append(_assemble_lead(el))

    _status(status_cb, f"[OSM] {len(leads)} raw leads.")
    return leads
