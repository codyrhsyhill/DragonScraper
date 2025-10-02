# ui/results_tab.py
from typing import Dict, Any, Optional
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem
from PyQt5.QtGui import QColor, QBrush
from PyQt5.QtCore import Qt

# Row colour palette
BAND_STYLE = {
    "HOT":   {"bg": QColor("#1DB954"), "fg": QColor("#FFFFFF")},  # green
    "WARM":  {"bg": QColor("#FF9800"), "fg": QColor("#111111")},  # orange
    "COLD":  {"bg": QColor("#F44336"), "fg": QColor("#FFFFFF")},  # red
}

# Columns shown in the Results grid
COLUMNS = [
    "Name", "Address", "Owner", "Emails", "Phones", "Score", "Status", "Website",
    "Priority", "Band", "Openers (Top 3)", "Call Script", "Seen", "Postcode", "Lat", "Lon"
]
COL_INDEX = {k: i for i, k in enumerate(COLUMNS)}

def _as_text(v):
    if isinstance(v, (list, tuple)):
        return ", ".join([str(x) for x in v])
    return "" if v is None else str(v)


class ResultsTab(QWidget):
    """
    Streaming Results table that accepts optional callbacks (review/ignore/export/mark_seen/rate)
    from MainWindow, but does not depend on them to function.
    """
    def __init__(
        self,
        review_cb: Optional[callable] = None,
        ignore_cb: Optional[callable] = None,
        export_cb: Optional[callable] = None,
        mark_seen_cb: Optional[callable] = None,
        rate_cb: Optional[callable] = None,
        parent: Optional[QWidget] = None,
        **_kwargs
    ):
        super().__init__(parent)

        # Store callbacks if MainWindow passes them (safe if None)
        self.review_cb = review_cb
        self.ignore_cb = ignore_cb
        self.export_cb = export_cb
        self.mark_seen_cb = mark_seen_cb
        self.rate_cb = rate_cb

        # Table setup
        self.table = QTableWidget(self)
        self.table.setColumnCount(len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(self.table.SelectRows)
        self.table.setSelectionMode(self.table.SingleSelection)
        self.table.setEditTriggers(self.table.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)

        lay = QVBoxLayout(self)
        lay.addWidget(self.table)

        # key -> row index mapping
        self._row_map: Dict[str, int] = {}

    # ----- external API (used by controllers / MainWindow) -----

    def clear_rows(self):
        self.table.setRowCount(0)
        self._row_map.clear()

    def _refresh_table(self):
        """Optional hook some UIs call; keep it safe/no-op."""
        try:
            self.table.resizeColumnsToContents()
        except Exception:
            pass

    def add_or_update_lead(self, L: Dict[str, Any]):
        """Streaming update: add a new row or update existing row in place."""
        key = self._key_for(L)
        row = self._ensure_row(key)

        def setc(col: str, val):
            ci = COL_INDEX[col]
            it = self.table.item(row, ci)
            if it is None:
                it = QTableWidgetItem("")
                self.table.setItem(row, ci, it)
            it.setText(_as_text(val))

        setc("Name", L.get("name"))
        setc("Address", L.get("address"))
        setc("Owner", L.get("owner"))
        setc("Emails", L.get("emails") or [])
        setc("Phones", L.get("phones") or [])
        setc("Score", L.get("score"))
        setc("Status", L.get("status"))
        setc("Website", L.get("website"))
        setc("Priority", L.get("priority"))
        setc("Band", L.get("priority_band"))
        setc("Openers (Top 3)", (L.get("openers") or [])[:3])
        setc("Call Script", L.get("call_script"))
        setc("Seen", L.get("seen"))
        setc("Postcode", L.get("postcode"))
        setc("Lat", L.get("lat"))
        setc("Lon", L.get("lon"))

        # Apply row styling based on band
        self._apply_band_style(row, L.get("priority_band"))

    # ----- internals -----

    def _key_for(self, L: Dict[str, Any]) -> str:
        name = (L.get("name") or "").strip().lower()
        lat = L.get("lat"); lon = L.get("lon")
        if lat is not None and lon is not None:
            return f"{name}|{float(lat):.5f},{float(lon):.5f}"
        return f"{name}|{(L.get('address') or '').strip().lower()}"

    def _ensure_row(self, key: str) -> int:
        if key in self._row_map:
            return self._row_map[key]
        r = self.table.rowCount()
        self.table.insertRow(r)
        self._row_map[key] = r
        return r

    def _apply_band_style(self, row: int, band: Optional[str]):
        style = BAND_STYLE.get((band or "").upper())
        if not style:
            return
        bg, fg = style["bg"], style["fg"]
        for c in range(self.table.columnCount()):
            item = self.table.item(row, c)
            if item is None:
                item = QTableWidgetItem("")
                self.table.setItem(row, c, item)
            item.setBackground(QBrush(bg))
            item.setForeground(QBrush(fg))
