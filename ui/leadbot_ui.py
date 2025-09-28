import os
import json
import csv
import folium
import math

from PyQt5.QtCore import Qt, pyqtSignal, QUrl
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QLabel, QCheckBox, QTabWidget,
    QTextEdit, QDialog, QDialogButtonBox, QSlider
)
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtGui import QColor
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
from PyQt5.QtCore import Qt, pyqtSignal, QUrl

SETTINGS_FILE = "scraper_settings.json"
DEFAULT_CENTER = (51.5074, -0.1278)  # London fallback


# ------------------ Review Dialog ------------------
class ReviewDialog(QDialog):
    def __init__(self, lead_name, ai_analysis):
        super().__init__()
        self.setWindowTitle(f"Review Lead: {lead_name}")
        layout = QVBoxLayout()

        self.analysis_label = QLabel(ai_analysis)
        self.analysis_label.setWordWrap(True)
        layout.addWidget(self.analysis_label)

        layout.addWidget(QLabel("Star Rating (1–5):"))
        self.star_input = QSlider(Qt.Horizontal)
        self.star_input.setRange(1, 5)
        self.star_input.setValue(3)
        layout.addWidget(self.star_input)

        layout.addWidget(QLabel("Feedback Notes:"))
        self.feedback_input = QTextEdit()
        self.feedback_input.setPlaceholderText("What worked, what didn’t…")
        layout.addWidget(self.feedback_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def get_review(self):
        return self.star_input.value(), self.feedback_input.toPlainText()


# ------------------ Main Window ------------------
class MainWindow(QMainWindow):
    # start_signal(query, location, radius_meters, max_results, use_google, use_osm)
    start_signal = pyqtSignal(str, str, int, int, bool, bool)
    stop_signal = pyqtSignal()
    train_signal = pyqtSignal()
    reset_signal = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lead Scraper Pro")
        self.setGeometry(100, 100, 1200, 800)

        # Geocoder setup
        self._geolocator = Nominatim(user_agent="lead-scraper-ui")
        self._center_latlon = DEFAULT_CENTER

        # Tabs
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.scraper_tab = QWidget()
        self.results_tab = QWidget()
        self.train_tab = QWidget()

        self.tabs.addTab(self.scraper_tab, "Scraper")
        self.tabs.addTab(self.results_tab, "Results")
        self.tabs.addTab(self.train_tab, "Train AI")

        self._init_scraper_tab()
        self._init_results_tab()
        self._init_train_tab()

    # =============== SCRAPER TAB (like your screenshot) ===============
    def _init_scraper_tab(self):
        layout = QVBoxLayout()
        settings = self._load_scraper_settings()

        # Service tag
        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Service tag (e.g., amenity=restaurant)")
        self.query_input.setText(settings.get("query", ""))
        layout.addWidget(self.query_input)

        # Location
        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("Location (City, Postcode, etc.)")
        self.location_input.setText(settings.get("location", ""))
        # Recenter map when user finishes typing
        self.location_input.editingFinished.connect(self._refresh_geocode)
        layout.addWidget(self.location_input)

        # Max leads (text field, accepts “0 = all”)
        self.max_results_input = QLineEdit()
        self.max_results_input.setPlaceholderText("Max leads (0 = all)")
        self.max_results_input.setText(str(settings.get("max_results", 0)))
        layout.addWidget(self.max_results_input)

        # Radius slider + live label (miles)
        radius_miles = int(settings.get("radius_miles", 5))
        self.radius_label = QLabel(f"Radius: {radius_miles} miles")
        layout.addWidget(self.radius_label)

        self.radius_slider = QSlider(Qt.Horizontal)
        self.radius_slider.setMinimum(1)
        self.radius_slider.setMaximum(50)
        self.radius_slider.setValue(radius_miles)
        self.radius_slider.valueChanged.connect(self._on_radius_changed)
        layout.addWidget(self.radius_slider)

        # Map (folium inside QWebEngineView)
        self.map_view = QWebEngineView()
        self._render_map()  # initial render
        layout.addWidget(self.map_view)

        # Checkboxes row (visual parity with your original UI)
        cb_row = QHBoxLayout()
        self.name_checkbox = QCheckBox("Name");            cb_row.addWidget(self.name_checkbox)
        self.address_checkbox = QCheckBox("Address");      cb_row.addWidget(self.address_checkbox)
        self.postcode_checkbox = QCheckBox("Postcode");    cb_row.addWidget(self.postcode_checkbox)
        self.phone_checkbox = QCheckBox("Phone");          cb_row.addWidget(self.phone_checkbox)
        self.website_checkbox = QCheckBox("Website");      cb_row.addWidget(self.website_checkbox)
        self.hours_checkbox = QCheckBox("Opening Hours");  cb_row.addWidget(self.hours_checkbox)
        layout.addLayout(cb_row)

        # Start/Stop buttons
        btn_row = QHBoxLayout()
        self.start_button = QPushButton("Start Scraping")
        self.start_button.clicked.connect(self._start_scraping)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(lambda: self.stop_signal.emit())
        btn_row.addWidget(self.start_button)
        btn_row.addWidget(self.stop_button)
        layout.addLayout(btn_row)

        self.scraper_tab.setLayout(layout)

    def _on_radius_changed(self, value: int):
        # Update label and re-render map immediately
        self.radius_label.setText(f"Radius: {value} miles")
        self._render_map()

    def _refresh_geocode(self):
        """Geocode the current location text and re-center the map."""
        text = self.location_input.text().strip()
        if not text:
            return
        try:
            loc = self._geolocator.geocode(text, timeout=5)
            if loc:
                self._center_latlon = (loc.latitude, loc.longitude)
                self._render_map()
        except (GeocoderTimedOut, GeocoderServiceError):
            # Keep previous center if geocode fails; you’ll still see the map.
            pass

    def _render_map(self):
        """Render a folium map centered at current lat/lon with the current radius (miles)."""
        lat, lon = self._center_latlon
        miles = self.radius_slider.value()
        meters = int(miles * 1609.34)

        fmap = folium.Map(location=[lat, lon], zoom_start=12, control_scale=True)
        folium.Circle(
            radius=meters,
            location=[lat, lon],
            color="#1f6feb",
            fill=True,
            fill_opacity=0.12
        ).add_to(fmap)

        map_path = os.path.abspath(os.path.join(os.getcwd(), "map.html"))
        fmap.save(map_path)
        self.map_view.setUrl(QUrl.fromLocalFile(map_path))

    def _save_scraper_settings(self):
        settings = {
            "query": self.query_input.text(),
            "location": self.location_input.text(),
            "radius_miles": int(self.radius_slider.value()),
            "max_results": int(self.max_results_input.text()) if self.max_results_input.text().isdigit() else 0
        }
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)

    def _load_scraper_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _start_scraping(self):
        # Persist current inputs
        self._save_scraper_settings()

        query = self.query_input.text().strip()
        location = self.location_input.text().strip()
        radius_miles = int(self.radius_slider.value())
        radius_meters = int(radius_miles * 1609.34)  # convert to meters for scrapers
        max_results = int(self.max_results_input.text()) if self.max_results_input.text().isdigit() else 0

        # Clear previous results table rows
        self.results_table.setRowCount(0)

        # Both sources enabled (matches your original behavior)
        use_google = True
        use_osm = True

        # Kick off scraping
        self.start_signal.emit(query, location, radius_meters, max_results, use_google, use_osm)

    # =============== RESULTS TAB ===============
    def _init_results_tab(self):
        layout = QVBoxLayout()

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(9)
        self.results_table.setHorizontalHeaderLabels([
            "Name", "Address", "Owner", "Emails", "Phones", "Score", "Pain Points", "Website", "Review"
        ])
        layout.addWidget(self.results_table)

        self.results_tab.setLayout(layout)

    def add_result(self, lead, ai_analysis):
        row = self.results_table.rowCount()
        self.results_table.insertRow(row)

        self.results_table.setItem(row, 0, QTableWidgetItem(lead.get("name", "") or ""))
        self.results_table.setItem(row, 1, QTableWidgetItem(lead.get("address", "") or ""))
        self.results_table.setItem(row, 2, QTableWidgetItem(lead.get("owner", "") or ""))
        self.results_table.setItem(row, 3, QTableWidgetItem(", ".join(lead.get("email", []) or [])))
        self.results_table.setItem(row, 4, QTableWidgetItem(", ".join(lead.get("phone", []) or [])))
        self.results_table.setItem(row, 5, QTableWidgetItem(str(lead.get("score", 0))))
        self.results_table.setItem(row, 6, QTableWidgetItem(", ".join(lead.get("pain_points", []) or [])))
        self.results_table.setItem(row, 7, QTableWidgetItem(lead.get("website", "") or ""))

        review_button = QPushButton("Review")
        review_button.clicked.connect(lambda: self._open_review(lead, ai_analysis))
        self.results_table.setCellWidget(row, 8, review_button)

        self._color_row(row, lead.get("status", "Cold"))

        # Keep best leads visible on top
        self.results_table.sortItems(5, Qt.DescendingOrder)

    def _open_review(self, lead, ai_analysis):
        dlg = ReviewDialog(lead.get("name", "") or "", ai_analysis)
        if dlg.exec_():
            stars, feedback = dlg.get_review()
            # Emit through reset_signal channel as designed earlier (manager listens)
            lead_id = f"{lead.get('name','')}{lead.get('address','')}"
            self.reset_signal.emit(f"Rating {stars} for {lead_id}: {feedback}")

    def _color_row(self, row, status):
        if status == "Hot":
            color = QColor(255, 102, 102)     # red-ish
        elif status == "Warm":
            color = QColor(255, 255, 153)     # yellow-ish
        else:
            color = QColor(173, 216, 230)     # blue-ish

        for col in range(self.results_table.columnCount()):
            item = self.results_table.item(row, col)
            if item:
                item.setBackground(color)

    # =============== TRAIN AI TAB ===============
    def _init_train_tab(self):
        layout = QVBoxLayout()

        self.train_button = QPushButton("Train AI")
        self.train_button.clicked.connect(lambda: self.train_signal.emit())
        layout.addWidget(self.train_button)

        self.reset_button = QPushButton("Reset AI Memory")
        self.reset_button.setStyleSheet("background-color: red; color: white;")
        self.reset_button.clicked.connect(self._reset_ai)
        layout.addWidget(self.reset_button)

        layout.addWidget(QLabel("AI Training Instructions:"))
        self.instructions_input = QTextEdit()
        self.instructions_input.setPlaceholderText("Enter goals, what works, what doesn’t…")
        layout.addWidget(self.instructions_input)

        self.train_tab.setLayout(layout)

    def _reset_ai(self):
        text = self.instructions_input.toPlainText()
        self.reset_signal.emit(text)

    # =============== STATUS HOOK ===============
    def update_status(self, message: str):
        # Console status; we can wire a GUI status bar later
        print(f"[STATUS] {message}")
