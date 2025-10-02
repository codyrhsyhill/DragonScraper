# utils/geo.py
import math
from typing import Tuple, Optional, Dict, Any, List
import requests

UA = {"User-Agent": "LeadScraperV2/1.7 (+https://local.app)"}

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlmb/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def geocode_osm(location: str) -> Optional[Tuple[float,float]]:
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": location, "format": "jsonv2", "limit": 1},
            headers=UA, timeout=15
        )
        r.raise_for_status()
        js = r.json() or []
        if js:
            return float(js[0]["lat"]), float(js[0]["lon"])
    except Exception:
        pass
    return None

def within_radius_m(lead: Dict[str, Any], center: Tuple[float,float], radius_m: int, tolerance_m: int = 0) -> bool:
    try:
        lat, lon = float(lead.get("lat")), float(lead.get("lon"))
    except Exception:
        return False
    if not (abs(lat) > 0 and abs(lon) > 0): return False
    d = haversine_m(center[0], center[1], lat, lon)
    return d <= (radius_m + max(0, tolerance_m))

def strict_filter(rows: List[Dict[str, Any]],
                  center: Tuple[float,float],
                  radius_m: int,
                  tolerance_m: int = 0,
                  geocode_missing: bool = False,
                  max_geocodes: int = 0) -> List[Dict[str, Any]]:
    """Keep only rows inside the circle. Optionally geocode missing coords up to a cap."""
    inside, to_geo = [], []
    for r in rows or []:
        if r.get("lat") is not None and r.get("lon") is not None:
            if within_radius_m(r, center, radius_m, tolerance_m): inside.append(r)
        elif geocode_missing and (r.get("address") or r.get("postcode")):
            if len(to_geo) < max_geocodes: to_geo.append(r)

    # optional light geocode pass for address-only rows
    for r in to_geo:
        loc = r.get("address") or r.get("postcode")
        c = geocode_osm(loc) if loc else None
        if c:
            r["lat"], r["lon"] = c
            if within_radius_m(r, center, radius_m, tolerance_m):
                inside.append(r)
    return inside
