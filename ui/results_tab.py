# ui/results_tab.py
from typing import Callable, Dict, Any, List
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QFileDialog, QMessageBox, QLabel
)

try:
    from exporters.csv_exporter import export_csv
except Exception:
    export_csv = None

try:
    from exporters.xlsx_exporter import export_xlsx
except Exception:
    export_xlsx = None


COLS = [
    "Name", "Address", "Owner", "Emails", "Phones",
    "Score", "Status", "Website", "Priority",
    "Band",  # HOT/WARM/COLD
    "Openers (Top 3)", "Call Script", "Seen"
]
KEY_COL = 0


def _key_for(L: Dict[str, Any]) -> str:
    name = (L.get("name") or "").strip().lower()
    lat = L.get("lat"); lon = L.get("lon")
    if lat is not None and lon is not None:
        try:
            return f"{name}|{round(float(lat),6)}|{round(float(lon),6)}"
        except Exception:
            pass
    addr = (L.get("address") or "").strip().lower()
    return f"{name}|{addr}"


class ResultsTab(QWidget):
    def __init__(
        self,
        review_cb: Callable[[Dict[str, Any]], None],
        ignore_cb: Callable[[Dict[str, Any]], None],
        export_cb: Callable[[], None],
        mark_seen_cb: Callable[[Dict[str, Any]], None],
    ):
        super().__init__()
        self.review_cb = review_cb
        self.ignore_cb = ignore_cb
        self.export_cb = export_cb
        self.mark_seen_cb = mark_seen_cb

        self._rows: List[Dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)

        # Actions
        bar = QHBoxLayout()
        self.btn_review = QPushButton("Review")
        self.btn_ignore = QPushButton("Ignore")
        self.btn_seen = QPushButton("Mark Seen")
        self.btn_export_csv = QPushButton("Export CSV")
        self.btn_export_xlsx = QPushButton("Export XLSX")
        bar.addWidget(self.btn_review)
        bar.addWidget(self.btn_ignore)
        bar.addWidget(self.btn_seen)
        bar.addStretch(1)
        bar.addWidget(self.btn_export_csv)
        bar.addWidget(self.btn_export_xlsx)
        v.addLayout(bar)

        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        v.addWidget(self.table, 1)

        legend = QLabel("Legend: HOT (green) • WARM (amber) • COLD (red)")
        legend.setStyleSheet("color:#888; font-size:12px;")
        v.addWidget(legend)

        # wire actions
        self.btn_review.clicked.connect(self._on_review)
        self.btn_ignore.clicked.connect(self._on_ignore)
        self.btn_seen.clicked.connect(self._on_seen)
        self.btn_export_csv.clicked.connect(self._on_export_csv)
        self.btn_export_xlsx.clicked.connect(self._on_export_xlsx)

    # ---------- legacy API support ----------
    def add_lead(self, L: Dict[str, Any]):
        """Legacy method kept for compatibility; delegates to add_or_update_lead."""
        self.add_or_update_lead(L)

    # ---------- Public API ----------
    def clear_rows(self):
        self.table.setRowCount(0)
        self._rows.clear()

    def add_or_update_lead(self, L: Dict[str, Any]):
        key = _key_for(L)
        idx = self._find_row_by_key(key)
        if idx == -1:
            idx = self.table.rowCount()
            self.table.insertRow(idx)
            for c in range(len(COLS)):
                self.table.setItem(idx, c, QTableWidgetItem(""))
            self.table.item(idx, KEY_COL).setData(Qt.UserRole, key)
            self._rows.append(L.copy())
        else:
            self._rows[idx].update(L)

        self._refresh_row(idx)

    def _refresh_table(self):
        for i in range(self.table.rowCount()):
            self._refresh_row(i)

    # ---------- Internals ----------
    def _find_row_by_key(self, key: str) -> int:
        for i in range(self.table.rowCount()):
            itm = self.table.item(i, KEY_COL)
            if itm and itm.data(Qt.UserRole) == key:
                return i
        return -1

    def _row_style(self, band: str):
        if band == "HOT":
            return QBrush(QColor(46, 204, 113, 60))
        if band == "WARM":
            return QBrush(QColor(241, 196, 15, 60))
        if band == "COLD":
            return QBrush(QColor(231, 76, 60, 60))
        return QBrush()

    def _refresh_row(self, i: int):
        if i < 0 or i >= len(self._rows):
            return
        L = self._rows[i]
        vals = [
            L.get("name", ""),
            L.get("address", ""),
            L.get("owner", ""),
            ", ".join(L.get("emails", []) or []),
            ", ".join(L.get("phones", []) or []),
            str(L.get("score", "")),
            L.get("status", ""),
            L.get("website", ""),
            L.get("priority", ""),
            L.get("priority_band", ""),
            " • ".join(L.get("openers", [])[:3]) if isinstance(L.get("openers"), list) else "",
            L.get("call_script", ""),
            "Yes" if L.get("seen") else "No",
        ]
        for col, val in enumerate(vals):
            itm = self.table.item(i, col)
            if itm is None:
                itm = QTableWidgetItem("")
                self.table.setItem(i, col, itm)
            itm.setText(val)
            if col == 5:  # numeric sort for Score
                try:
                    itm.setData(Qt.UserRole, float(L.get("score") or 0))
                except Exception:
                    itm.setData(Qt.UserRole, 0.0)

        brush = self._row_style(L.get("priority_band", ""))
        for c in range(len(COLS)):
            itm = self.table.item(i, c)
            if itm:
                itm.setBackground(brush)

    # ---------- Row actions ----------
    def _selected_row_index(self) -> int:
        sel = self.table.selectedItems()
        if not sel:
            return -1
        return sel[0].row()

    def _on_review(self):
        i = self._selected_row_index()
        if i < 0: return
        L = self._rows[i]
        try:
            self.review_cb(L)
        finally:
            self._refresh_row(i)

    def _on_ignore(self):
        i = self._selected_row_index()
        if i < 0: return
        L = self._rows[i]
        try:
            self.ignore_cb(L)
        finally:
            self._refresh_row(i)

    def _on_seen(self):
        i = self._selected_row_index()
        if i < 0: return
        L = self._rows[i]
        try:
            self.mark_seen_cb(L)
        finally:
            self._refresh_row(i)

    # ---------- Export ----------
    def _collect_rows_for_export(self) -> List[Dict[str, Any]]:
        return self._rows

    def _on_export_csv(self):
        if export_csv is None:
            QMessageBox.warning(self, "Export CSV", "CSV exporter not available.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if not path: return
        data = self._collect_rows_for_export()
        try:
            export_csv(path, data)
            QMessageBox.information(self, "Export CSV", f"Saved {len(data)} rows.")
        except Exception as e:
            QMessageBox.critical(self, "Export CSV", f"Failed: {e}")

    def _on_export_xlsx(self):
        if export_xlsx is None:
            QMessageBox.warning(self, "Export Excel", "XLSX exporter not available.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Excel", "", "Excel Files (*.xlsx)")
        if not path: return
        data = self._collect_rows_for_export()
        try:
            export_xlsx(path, data)
            QMessageBox.information(self, "Export Excel", f"Saved {len(data)} rows.")
        except Exception as e:
            QMessageBox.critical(self, "Export Excel", f"Failed: {e}")
