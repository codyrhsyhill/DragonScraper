# ui/chat_tab.py
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton, QLabel

class ChatTab(QWidget):
    def __init__(self, ask_cb):
        super().__init__()
        self.ask_cb = ask_cb
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Ask the AI about your leads (e.g., 'Top 5 to call and why', 'opener for <name>')."))
        self.inp = QTextEdit(); self.inp.setPlaceholderText("Type your question…")
        layout.addWidget(self.inp)
        row = QHBoxLayout()
        btn = QPushButton("Ask"); btn.clicked.connect(self._ask)
        row.addWidget(btn); layout.addLayout(row)
        self.out = QTextEdit(); self.out.setReadOnly(True)
        layout.addWidget(self.out)
        self.setLayout(layout)

    def _ask(self):
        q = self.inp.toPlainText().strip()
        ans = self.ask_cb(q)
        self.out.setPlainText(ans or "")
