import html
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                             QTextBrowser, QVBoxLayout)

from . import history, theme


class VersionDialog(QDialog):
    """Browse earlier versions of a note, see what changed, restore or delete them."""

    def __init__(self, parent, root, path, current_text, on_restore):
        super().__init__(parent)
        self.setWindowTitle(f"Version history — {path.stem}")
        self.resize(940, 580)
        self.current, self.on_restore = current_text, on_restore
        self.vs = history.versions(root, path)
        lay = QHBoxLayout(self)
        lay.setSpacing(14)
        left = QVBoxLayout()
        cap = QLabel("VERSIONS")
        cap.setObjectName("panelTitle")
        left.addWidget(cap)
        self.list = QListWidget()
        self.list.setFixedWidth(250)
        left.addWidget(self.list, 1)
        right = QVBoxLayout()
        self.info = QLabel()
        self.info.setObjectName("emptySub")
        self.view = QTextBrowser()
        self.view.setObjectName("diffView")
        btns = QHBoxLayout()
        self.b_restore = QPushButton("Restore this version")
        self.b_restore.setObjectName("primary")
        self.b_delete = QPushButton("Delete version")
        self.b_delete.setObjectName("danger")
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        btns.addStretch()
        for b in (self.b_delete, close, self.b_restore):
            btns.addWidget(b)
        right.addWidget(self.info)
        right.addWidget(self.view, 1)
        right.addLayout(btns)
        lay.addLayout(left)
        lay.addLayout(right, 1)
        self.b_restore.clicked.connect(self._restore)
        self.b_delete.clicked.connect(self._delete)
        self.list.currentRowChanged.connect(self._show)
        for ts, f in self.vs:
            size = f.stat().st_size
            it = QListWidgetItem(datetime.fromtimestamp(ts).strftime("%b %d, %Y   %H:%M"))
            it.setToolTip(f"{size / 1024:.1f} KB  ·  {history.ago(ts)}")
            self.list.addItem(it)
        if self.vs:
            self.list.setCurrentRow(0)
        else:
            self._empty()

    def _empty(self):
        self.b_restore.setEnabled(False)
        self.b_delete.setEnabled(False)
        self.info.setText("No earlier versions yet. Cairn saves a version automatically as you edit.")
        self.view.setHtml("")

    def _show(self, row):
        if not 0 <= row < len(self.vs):
            return
        P = theme.P
        ts, f = self.vs[row]
        old = history.read(f)
        d = history.diff(old, self.current)
        self.info.setText(f"{history.ago(ts)}  ·  changes from this version to the current text")
        tint = {"+": "rgba(34,197,94,0.20)", "-": "rgba(248,113,113,0.20)"}
        sign = {"+": "+ ", "-": "− ", " ": "  ", "@": ""}
        if not d:
            self.view.setHtml(f'<p style="color:{P["muted"]}">No differences from the current text.</p>')
            return
        rows = []
        for kind, text in d:
            color = P["muted"] if kind == "@" else (P["text"] if kind != " " else P["soft"])
            bg = f"background-color:{tint[kind]};" if kind in tint else ""
            rows.append(f'<div style="{bg}color:{color};white-space:pre-wrap;">{sign[kind]}{html.escape(text)}</div>')
        self.view.setHtml("".join(rows))

    def _restore(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.vs):
            self.on_restore(history.read(self.vs[row][1]))
            self.accept()

    def _delete(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.vs):
            history.delete_version(self.vs[row][1])
            self.vs.pop(row)
            self.list.takeItem(row)
            if not self.vs:
                self._empty()
