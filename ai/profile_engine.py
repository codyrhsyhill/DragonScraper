# ai/profile_engine.py
import re
from typing import Dict

_SECTION_HINTS = {
    "brand": ["brand", "agency", "company name", "business name"],
    "services": ["services", "offer", "packages", "what we do"],
    "tone": ["tone", "voice", "style"],
    "icp": ["icp", "ideal client", "niche", "who we target", "avatar"],
    "geo": ["geo", "location", "area", "cities", "postcodes", "region"],
    "proof": ["case study", "testimonials", "track record", "wins", "results"],
    "pricing": ["pricing", "fees", "retainer", "budget"],
    "cta": ["cta", "call to action", "next step", "offer hook"],
    "objections": ["objections", "pushback", "rebuttals"],
}

def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())

def build_profile(notes: str) -> Dict:
    """
    Turn freeform notes into a structured profile.
    Uses headings if present; otherwise keyword buckets.
    """
    text = notes or ""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    joined = "\n".join(lines)

    profile = {k: "" for k in _SECTION_HINTS.keys()}
    # Headings like "Tone:", "ICP -", etc.
    for key, hints in _SECTION_HINTS.items():
        pat = r"(?im)^(?:{})(?:\s*[:\-]\s*)(.*)$".format("|".join([re.escape(h) for h in hints]))
        m = re.search(pat, joined)
        if m:
            profile[key] = _clean(m.group(1))

    # Fallback: keyword capture by proximity if sections were empty
    if not any(profile.values()):
        buckets = {k: [] for k in _SECTION_HINTS}
        for ln in lines:
            low = ln.lower()
            for key, hints in _SECTION_HINTS.items():
                if any(h in low for h in hints):
                    buckets[key].append(ln)
        for k, arr in buckets.items():
            if arr:
                profile[k] = _clean(" | ".join(arr[:3]))

    # Defaults if still empty
    profile.setdefault("brand","")
    if not profile["tone"]: profile["tone"] = "direct, ROI-driven"
    if not profile["cta"]: profile["cta"] = "Book a 10-minute audit"
    if not profile["services"]: profile["services"] = "Meta Ads setup, optimization, and lead gen"
    return profile
