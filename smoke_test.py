# smoke_test.py
import threading, time
from controllers.scraper_main import ScraperController

def status_cb(s: str): print(s)
def progress_cb(p: int, s: str): print(f"[{p:3d}%] {s}")
results = []
def on_lead(L: dict):
    results.append(L)
    if len(results) <= 5:
        print("LEAD:", {k:L.get(k) for k in ("source","name","address","website","emails","phones","score","priority_band")})

def on_done():
    print(f"DONE. Collected {len(results)} leads.")

if __name__ == "__main__":
    c = ScraperController(status_cb=status_cb, on_lead=on_lead, on_done=on_done, progress_cb=progress_cb)
    # Query & radius
    query = "roofing businesses"
    location = "LE65 1HQ"
    miles = 5
    radius_m = int(miles * 1609.34)

    # Use OSM only (free)
    t = threading.Thread(target=lambda: c.start(query, location, radius_m, True, False), daemon=True)
    t.start()

    # Wait for completion (with a cap)
    for _ in range(600):  # up to ~60s
        if not t.is_alive():
            break
        time.sleep(0.1)
    print("Smoke test finished.")
