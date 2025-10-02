# ui/call_ready_tab.py
from typing import Dict, Any, Optional
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView, QApplication

COLS = ["Name","Owner","Phone","Email","Priority","Band","Opener","Call Script","__KEY__"]
KEY_COL = len(COLS)-1

def _key_for(L: Dict[str, Any]) -> str:
    return (L.get("name","") + "|" + (L.get("address",""))).lower()

class CallReadyTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = {}
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.btn_hot = QPushButton("HOT Only")
        self.btn_warm = QPushButton("HOT+WARM")
        self.btn_all = QPushButton("All")
        row.addWidget(self.btn_hot); row.addWidget(self.btn_warm); row.addWidget(self.btn_all)
        lay.addLayout(row)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS[:-1])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        lay.addWidget(self.table)

        self.btn_hot.clicked.connect(lambda: self._filter("HOT"))
        self.btn_warm.clicked.connect(lambda: self._filter("WARM"))
        self.btn_all.clicked.connect(lambda: self._filter(None))

    def _filter(self, band: Optional[str]):
        for r in range(self.table.rowCount()):
            key_item = self.table.item(r, KEY_COL)
            if not key_item: continue
            key = key_item.data(Qt.UserRole)
            L = self._rows.get(key) or {}
            show = (band is None) or (L.get("priority_band")==band) or (band=="WARM" and L.get("priority_band") in ("HOT","WARM"))
            self.table.setRowHidden(r, not show)

    def add_or_update_lead(self, L: Dict[str, Any]):
        key = _key_for(L)
        self._rows[key] = dict(L)
        row = self._find_row(key)
        if row == -1:
            row = self.table.rowCount()
            self.table.insertRow(row)
            key_item = QTableWidgetItem(); key_item.setData(Qt.UserRole, key)
            self.table.setItem(row, KEY_COL, key_item)
        # format values
        phones = ", ".join(L.get("phones") or [])
        emails = ", ".join(L.get("emails") or [])
        opener = " • ".join((L.get("openers") or [])[:1])
        vals = [
            L.get("name",""),
            L.get("owner",""),
            phones,
            emails,
            L.get("priority",""),
            L.get("priority_band",""),
            opener,
            (L.get("call_script") or "")[:180] + ("…" if len(L.get("call_script") or "")>180 else ""),
        ]
        for i, val in enumerate(vals):
            itm = self.table.item(row, i)
            if itm is None:
                itm = QTableWidgetItem(str(val))
                self.table.setItem(row, i, itm)
            else:
                itm.setText(str(val))

    def _find_row(self, key: str) -> int:
        for r in range(self.table.rowCount()):
            item = self.table.item(r, KEY_COL)
            if item and item.data(Qt.UserRole) == key:
                return r
        return -1
