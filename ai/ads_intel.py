import re
import os

class AdsIntel:
    def __init__(self):
        # Regex patterns for common ad/analytics tags
        self.patterns = {
            "facebook_pixel": r"fbevents\.js",
            "google_ads": r"googletagmanager\.com|gtag\(",
            "bing_ads": r"bat\.bing\.com"
        }

    def evaluate(self, site_data):
        """
        Evaluate website HTML for ad-related scripts and return a score.
        """
        if not site_data.get("success") or "html_path" not in site_data:
            return 0  # No website data, score = 0

        html_path = site_data["html_path"]
        if not os.path.exists(html_path):
            return 0

        try:
            with open(html_path, "r", encoding="utf-8") as f:
                html = f.read()
        except Exception:
            return 0

        score = 0
        findings = {}

        for key, pattern in self.patterns.items():
            found = re.search(pattern, html, re.IGNORECASE)
            findings[key] = bool(found)
            if found:
                score += 3  # Each signal adds 3 points to the score

        # Normalize score to 1–10 range
        score = min(score, 10)

        return {
            "score": score,
            "findings": findings
        }
