# ui/main_window.py
from typing import Callable, Dict, Any
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QTabWidget, QMessageBox
)

# Import your existing tabs
from ui.scraper_tab import ScraperTab
from ui.results_tab import ResultsTab

# Train/Chat tabs are imported defensively so we don't break your working AI tab
try:
    from ui.train_ai_tab import TrainAITab
except Exception:
    TrainAITab = None

try:
    from ui.chat_tab import ChatTab
except Exception:
    ChatTab = None


class MainWindow(QMainWindow):
    """
    Single source of truth for tabs:
      - self.scraper_tab
      - self.results_tab   <-- this is the one Results table the app updates
      - self.train_tab     (if available)
      - self.chat_tab      (if available)

    The streaming callbacks in main.py will always talk to self.results_tab,
    and show_results_tab() will always focus this same widget.
    """

    def __init__(
        self,
        start_cb: Callable[[str, str, int, bool, bool], None],
        stop_cb: Callable[[], None],
        review_cb: Callable[[Dict[str, Any]], None],
        ignore_cb: Callable[[Dict[str, Any]], None],
        export_cb: Callable[[], None],
        mark_seen_cb: Callable[[Dict[str, Any]], None],
        train_cb: Callable[[str], str],
        summarize_cb: Callable[[], str],
        chat_cb: Callable[[str], str],
        status_cb: Callable[[str], None],
        prefs: Dict[str, Any] = None,
    ):
        super().__init__()
        self.setWindowTitle("Lead Scraper V2")
        self.resize(1200, 800)

        self._prefs = prefs or {}
        self.status_cb = status_cb

        # ---- Central layout with QTabWidget ----
        cw = QWidget(self)
        root = QVBoxLayout(cw)
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.North)
        self.tabs.setDocumentMode(True)
        root.addWidget(self.tabs)
        self.setCentralWidget(cw)

        # ---- Scraper Tab (map + start/stop/progress) ----
        # Must expose set_status, set_progress, add_marker (used by main.py)
        self.scraper_tab = ScraperTab(
            start_cb=start_cb,
            stop_cb=stop_cb,
            status_cb=self._emit_status  # funnels to status bar + console
        )
        self.tabs.addTab(self.scraper_tab, "Scraper")

        # ---- Results Tab (single instance, the one we always update) ----
        self.results_tab = ResultsTab(
            review_cb=review_cb,
            ignore_cb=ignore_cb,
            export_cb=export_cb,
            mark_seen_cb=mark_seen_cb,
        )
        self.tabs.addTab(self.results_tab, "Results")

        # ---- Train AI Tab (use your working implementation; keep behavior) ----
        # Some builds expect (train_cb, summarize_cb, chat_cb), others only (train_cb, summarize_cb)
        self.train_tab = None
        if TrainAITab is not None:
            created = False
            try:
                # Preferred signature (what your current working AI tab likely uses)
                self.train_tab = TrainAITab(train_cb=train_cb, summarize_cb=summarize_cb, chat_cb=chat_cb)
                created = True
            except TypeError:
                try:
                    # Fallback signature for older builds
                    self.train_tab = TrainAITab(train_cb=train_cb, summarize_cb=summarize_cb)
                    created = True
                except Exception:
                    created = False
            except Exception:
                created = False

            if created and self.train_tab is not None:
                self.tabs.addTab(self.train_tab, "Train AI")

        # ---- Chat Tab (optional; preserved if present) ----
        self.chat_tab = None
        if ChatTab is not None:
            try:
                self.chat_tab = ChatTab(chat_cb=chat_cb, status_cb=self._emit_status)
                self.tabs.addTab(self.chat_tab, "Chat")
            except Exception:
                # Do not break the window if ChatTab signature differs
                pass

        # ---- Apply theme preference if provided (dark_mode: bool) ----
        if isinstance(self._prefs.get("dark_mode"), bool):
            self.set_dark_mode(self._prefs["dark_mode"])

    # ---------------- Public helpers used by main.py ----------------
    def show_results_tab(self):
        """Focus the *same* ResultsTab instance we stream rows into."""
        idx = self.tabs.indexOf(self.results_tab)
        if idx >= 0:
            self.tabs.setCurrentIndex(idx)

    def show_scraper_tab(self):
        idx = self.tabs.indexOf(self.scraper_tab)
        if idx >= 0:
            self.tabs.setCurrentIndex(idx)

    def _emit_status(self, msg: str):
        """Show statuses in the window's status bar and pass upstream."""
        try:
            self.statusBar().showMessage(msg or "")
        except Exception:
            pass
        try:
            if callable(self.status_cb):
                self.status_cb(msg)
        except Exception:
            pass

    # ---------------- Theme toggle (kept minimal; does not touch AI logic) ----------------
    def set_dark_mode(self, enabled: bool):
        """
        Simple palette that keeps inputs readable in dark mode.
        Call with True/False; we store preference for persistence via config if needed.
        """
        try:
            from PyQt5.QtGui import QPalette, QColor
            pal = self.palette()
            if enabled:
                pal.setColor(QPalette.Window, QColor(30, 30, 30))
                pal.setColor(QPalette.WindowText, QColor(230, 230, 230))
                pal.setColor(QPalette.Base, QColor(45, 45, 45))
                pal.setColor(QPalette.AlternateBase, QColor(38, 38, 38))
                pal.setColor(QPalette.ToolTipBase, QColor(255, 255, 220))
                pal.setColor(QPalette.ToolTipText, QColor(20, 20, 20))
                pal.setColor(QPalette.Text, QColor(230, 230, 230))
                pal.setColor(QPalette.Button, QColor(45, 45, 45))
                pal.setColor(QPalette.ButtonText, QColor(230, 230, 230))
                pal.setColor(QPalette.BrightText, QColor(255, 0, 0))
                pal.setColor(QPalette.Highlight, QColor(64, 128, 255))
                pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
            else:
                pal = self.style().standardPalette()

            self.setPalette(pal)
            # store preference back so main.py can persist on exit
            self._prefs["dark_mode"] = bool(enabled)
        except Exception as e:
            QMessageBox.warning(self, "Theme", f"Failed to apply theme: {e}")
