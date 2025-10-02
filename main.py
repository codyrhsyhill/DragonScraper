# main.py — Lead Scraper V2 (stable, debounced, progress-safe)

import os
import sys
import time
from typing import Any, Dict

from PyQt5.QtCore import QObject, QTimer
from PyQt5.QtWidgets import QApplication

from ui.main_window import MainWindow
from utils.config import load_config, save_config

from controllers.scraper_main import ScraperController
from controllers.chat_controller import ChatController

try:
    from ai.training_store import TrainingStore
    from ai.profile_engine import build_profile
except Exception:
    class TrainingStore:
        def __init__(self): self._notes = ""
        def set_notes(self, n: str): self._notes = n or ""
        def get_notes(self) -> str: return self._notes
    def build_profile(_notes: str) -> dict: return {"keywords": []}


class _UiInvoker(QObject):
    def invoke(self, fn, *args, **kwargs):
        def _wrap():
            try: fn(*args, **kwargs)
            except Exception as e: print(f"[UI] {e}")
        QTimer.singleShot(0, _wrap)


class LeadScraperApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.inv = _UiInvoker()
        self.cfg = load_config()
        self._scrape_active = False
        self._last_start_ts = 0.0
        self._last_status = None  # suppress duplicate logs

        self._leads: Dict[str, Dict[str, Any]] = {}

        self.chat = ChatController(status_cb=lambda s: self._on_status(s))
        self.store = TrainingStore()

        self.scraper = ScraperController(
            status_cb=self._on_status,
            on_lead=self._on_lead,
            on_done=self._on_done,
            progress_cb=self._on_progress,
            asset_cb=self.chat.generate_assets,
        )

        self.main = MainWindow(
            start_cb=self._on_start,
            stop_cb=self._on_stop,
            review_cb=self._on_review,
            ignore_cb=self._on_ignore,
            export_cb=self._on_export,
            mark_seen_cb=self._on_mark_seen,
            rate_cb=self._on_rate,
            train_cb=self._on_train,
            summarize_cb=self._on_summarize,
            chat_cb=self._on_chat,
            load_notes_cb=self._on_load_notes,
            status_cb=self._on_status,
        )

        self.results = getattr(self.main, "results_tab", None)
        self.scraper_tab = getattr(self.main, "scraper_tab", None)

        try:
            self.main.set_dark_mode(bool(self.cfg.get("prefs", {}).get("dark_mode", True)))
        except Exception as e:
            print(f"[Theme] {e}")

        self.inv.invoke(self._ui_progress, 0, "Ready")
        self.main.show()

    # ---- helpers ----
    @staticmethod
    def _coerce_radius_m(miles_or_meters: Any, default_miles: float = 5.0) -> int:
        try:
            v = float(miles_or_meters)
        except Exception:
            return int(default_miles * 1609.34)
        return int(v) if v >= 1000 else int(v * 1609.34)

    def _key_for(self, L: Dict[str, Any]) -> str:
        name = (L.get("name") or "").strip().lower()
        lat = L.get("lat"); lon = L.get("lon")
        if lat is not None and lon is not None:
            return f"{name}|{float(lat):.5f},{float(lon):.5f}"
        return f"{name}|{(L.get('address') or '').strip().lower()}"

    def _update_and_push(self, L: Dict[str, Any]):
        try:
            key = self._key_for(L)
            self._leads[key] = dict(L)
            if self.results is not None:
                self.inv.invoke(self.results.add_or_update_lead, dict(L))
        except Exception as e:
            print(f"[Update] {e}")

    # ---- UI sinks ----
    def _ui_status(self, s: str):
        try:
            if self.scraper_tab is not None:
                self.scraper_tab.set_status(s)
            else:
                print(s)
        except Exception:
            print(s)

    def _ui_progress(self, p: int, msg: str):
        try:
            if self.scraper_tab is not None:
                self.scraper_tab.set_progress(int(p), str(msg))
        except Exception:
            pass

    def _ui_add_lead(self, L: dict):
        self._update_and_push(L)
        try:
            if self.scraper_tab is not None and hasattr(self.scraper_tab, "add_marker"):
                self.scraper_tab.add_marker(L)
        except Exception:
            pass

    # ---- worker callbacks ----
    def _on_status(self, s: str):
        # Deduplicate identical adjacent lines
        if s == self._last_status:
            return
        self._last_status = s
        print(f"[STATUS] {s}")
        self.inv.invoke(self._ui_status, s)

    def _on_progress(self, p: int, msg: str):
        self.inv.invoke(self._ui_progress, p, msg)

    def _on_lead(self, L: dict):
        self.inv.invoke(self._ui_add_lead, dict(L))

    def _on_done(self):
        self._scrape_active = False
        self.inv.invoke(self._ui_progress, 100, "Done")
        self.inv.invoke(self._ui_status, "Scrape complete.")

    # ---- MainWindow callbacks ----
    def _on_start(self, query: str, location: str, miles_or_meters: Any, use_osm: bool, use_google: bool):
        now = time.time()
        if self._scrape_active or (now - self._last_start_ts) < 1.0:
            self._on_status("Another scrape is already running; ignoring duplicate start.")
            return
        self._scrape_active = True
        self._last_start_ts = now

        radius_m = self._coerce_radius_m(miles_or_meters, default_miles=float(self.cfg.get("default_radius_miles", 5)))
        self.inv.invoke(self._ui_progress, 5, "Starting...")
        self._on_status(f"Requesting scrape for '{query}' around '{location}' at {radius_m}m")
        self._on_status(f"[SOURCES] OSM={'ON' if use_osm else 'OFF'} | GOOGLE={'ON' if use_google else 'OFF'}")

        try:
            if self.cfg.get("prefs", {}).get("remember_last", True):
                last = self.cfg.setdefault("last", {})
                last["query"] = query; last["location"] = location; last["miles"] = miles_or_meters
                save_config(self.cfg)
        except Exception as e:
            print(f"[Prefs] {e}")

        QTimer.singleShot(0, lambda: self.scraper.start(query, location, radius_m, use_osm, use_google))

    def _on_stop(self):
        try:
            self.scraper.stop()
            self._on_status("Stop requested…")
        except Exception:
            pass

    def _on_review(self, *args, **kwargs):
        L = self._coerce_lead(*args, **kwargs);  L["status"] = "Reviewed"; self._update_and_push(L)

    def _on_ignore(self, *args, **kwargs):
        L = self._coerce_lead(*args, **kwargs);  L["status"] = "Ignored";  self._update_and_push(L)

    def _on_mark_seen(self, *args, **kwargs):
        L = self._coerce_lead(*args, **kwargs);  L["seen"] = True;        self._update_and_push(L)

    def _on_rate(self, *args, **kwargs):
        rating = None
        if len(args) >= 2 and isinstance(args[1], int): rating = int(args[1])
        if rating is None: rating = int(kwargs.get("rating") or 0)
        L = self._coerce_lead(*args, **kwargs);  L["user_rating"] = rating; self._update_and_push(L)

    def _on_export(self, *args, **kwargs):
        fmt = None
        if args and isinstance(args[0], str): fmt = args[0].lower()
        fmt = (fmt or kwargs.get("fmt") or kwargs.get("format") or "csv").lower()
        rows = list(self._leads.values())
        if not rows: self._on_status("[EXPORT] No leads to export."); return
        ts = time.strftime("%Y%m%d_%H%M%S")
        os.makedirs("exports", exist_ok=True)
        path = os.path.join("exports", f"leads_{ts}.{ 'xlsx' if fmt=='xlsx' else 'csv'}")
        try:
            import pandas as pd
            df = pd.DataFrame(rows)
            if fmt == "xlsx": df.to_excel(path, index=False)
            else: df.to_csv(path, index=False, encoding="utf-8-sig")
            self._on_status(f"[EXPORT] Saved {len(rows)} leads → {path}")
        except Exception as e:
            try:
                import csv
                keys = sorted({k for r in rows for k in r.keys()})
                path = os.path.join("exports", f"leads_{ts}.csv")
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=keys)
                    w.writeheader(); w.writerows(rows)
                self._on_status(f"[EXPORT] Saved {len(rows)} leads (fallback) → {path}")
            except Exception as ex:
                self._on_status(f"[EXPORT] Failed: {ex}")

    def _on_train(self, notes: str):
        try:
            self.store.set_notes(notes or "")
            prof = build_profile(self.store.get_notes())
            kws = ", ".join(prof.get("keywords", [])[:20])
            msg = f"[Train] Saved notes. Profile: {kws}" if kws else "[Train] Saved notes."
            self._on_status(msg); return msg
        except Exception as e:
            self._on_status(f"[Train] Failed: {e}"); return "[Train] Failed."

    def _on_summarize(self):
        try:
            notes = self.store.get_notes()
            prof = build_profile(notes)
            kws = ", ".join(prof.get("keywords", [])[:20])
            return f"What I learned: {kws}" if kws else "No notes yet."
        except Exception:
            return "No notes yet."

    def _on_chat(self, prompt: str):
        try: return self.chat.ask(prompt or "")
        except Exception: return "[AI unavailable]"

    def _on_load_notes(self):
        try: return self.store.get_notes()
        except Exception: return ""

    # helpers
    def _coerce_lead(self, *args, **kwargs) -> Dict[str, Any]:
        if args and isinstance(args[0], dict): return dict(args[0])
        key = None
        if args and isinstance(args[0], str): key = args[0]
        key = key or kwargs.get("key") or kwargs.get("lead_key")
        if key and key in self._leads: return dict(self._leads[key])
        if args and hasattr(args[0], "to_dict"): return dict(args[0].to_dict())
        return {}

    def run(self):
        sys.exit(self.app.exec_())


if __name__ == "__main__":
    LeadScraperApp().run()
