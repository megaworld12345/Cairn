import html

from PyQt6.QtCore import QEvent, QSize, Qt, QTimer
from PyQt6.QtWidgets import QFrame, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from . import theme
from .index import fuzzy
from .widgets import fade

ROW = 38


class CommandBar(QFrame):
    """Ctrl+P overlay: fuzzy-open a note or run a command. Entries: (title, hint, fn, kind)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("cmdbar")
        self.setFixedWidth(600)
        self.entries, self.shown = [], []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Open a note or run a command…")
        self.edit.textChanged.connect(self._filter)
        self.edit.installEventFilter(self)
        self.list = QListWidget()
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(lambda _it: self._run())
        lay.addWidget(self.edit)
        lay.addWidget(self.list)
        self.hide()

    def open(self, entries):
        self.entries = entries
        self.edit.clear()
        self._filter("")
        pw = self.parentWidget()
        self.move(max(0, (pw.width() - self.width()) // 2), 64)
        self.show()
        self.raise_()
        self.edit.setFocus()
        fade(self)

    def _filter(self, q):
        q = q.strip()
        if q:
            scored = [(s, e) for e in self.entries if (s := fuzzy(q, e[0])) is not None]
            scored.sort(key=lambda x: -x[0])
            shown = [e for _, e in scored[:12]]
        else:
            shown = self.entries[:12]
        self.shown = shown
        P = theme.P
        self.list.clear()
        for title, hint, _fn, kind in shown:
            it = QListWidgetItem()
            it.setSizeHint(QSize(0, ROW))
            self.list.addItem(it)
            h = (f'<span style="font-family:{theme.font.mono};font-size:11px">{html.escape(hint)}</span>'
                 if kind == "cmd" else html.escape(hint))
            lb = QLabel(f'<table width="100%" cellspacing="0"><tr><td>{html.escape(title)}</td>'
                        f'<td align="right" style="color:{P["muted"]}">{h}</td></tr></table>')
            lb.setContentsMargins(12, 0, 12, 0)
            lb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.list.setItemWidget(it, lb)
        if shown:
            self.list.setCurrentRow(0)
        self.list.setFixedHeight(len(shown) * ROW + 16 if shown else 0)
        self.adjustSize()

    def _run(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.shown):
            fn = self.shown[row][2]
            self.hide()
            QTimer.singleShot(0, fn)

    def eventFilter(self, obj, ev):
        if obj is self.edit:
            t = ev.type()
            if t == QEvent.Type.FocusOut:
                self.hide()
            elif t == QEvent.Type.KeyPress:
                k, n = ev.key(), self.list.count()
                if k in (Qt.Key.Key_Down, Qt.Key.Key_Up) and n:
                    self.list.setCurrentRow((self.list.currentRow() + (1 if k == Qt.Key.Key_Down else -1)) % n)
                    return True
                if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self._run()
                    return True
                if k == Qt.Key.Key_Escape:
                    self.hide()
                    return True
        return super().eventFilter(obj, ev)
