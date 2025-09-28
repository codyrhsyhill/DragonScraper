# utils/geocode.py
from typing import Optional, Tuple
from geopy.geocoders import Nominatim

def geocode_location(text: str) -> Optional[Tuple[float,float]]:
    if not text:
        return None
    try:
        if "," in text:
            a,b = text.split(",",1)
            return float(a.strip()), float(b.strip())
    except Exception:
        pass
    try:
        geolocator = Nominatim(user_agent="lead-scraper-v2")
        loc = geolocator.geocode(text, timeout=10)
        if loc:
            return (loc.latitude, loc.longitude)
    except Exception:
        return None
    return None
