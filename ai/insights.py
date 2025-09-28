# ai/insights.py
from typing import Dict, Any, List

def top3_improvements(lead: Dict[str, Any], scan: Dict[str, Any]) -> List[str]:
    tips = []
    pain = set((lead or {}).get("pain_points", []))
    if scan.get("seo_issues"):
        for p in scan["seo_issues"]:
            if "title" in p.lower(): tips.append("Add clear title + meta description for SEO")
            if "description" in p.lower(): tips.append("Add compelling meta description to lift CTR")
    if scan.get("has_viewport") is False: tips.append("Fix mobile viewport for better mobile UX")
    if scan.get("ttfb") and scan["ttfb"] > 1.2: tips.append("Speed up server (TTFB > 1.2s)")
    if scan.get("broken_links",0) >= 1: tips.append("Repair broken internal links")
    if scan.get("images_without_alt",0) >= 5: tips.append("Add descriptive alt text to images")
    if "Running ads detected" in pain: tips.append("Tighten ad tracking (pixels/tags) for attribution")
    if not (lead.get("email") or []): tips.append("Add visible contact email for faster enquiries")
    if not (lead.get("phone") or []): tips.append("Add click-to-call phone on header")
    # unique + top3
    out = []
    for t in tips:
        if t not in out:
            out.append(t)
        if len(out) >= 3: break
    return out

def generate_call_script(lead: Dict[str, Any], openers: List[str]) -> str:
    name = lead.get("name", "your business")
    first = (openers or ["We noticed a few quick wins on your site we can tackle in under a week."])[0]
    return f"Hi — quick one about {name}. {first}. Want a 10-minute rundown and a plan that pays for itself?"
