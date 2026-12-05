from PyQt6.QtCore import QAbstractAnimation, QEasingCurve, QPropertyAnimation, QRect, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QGridLayout, QLabel, QMenu, QTabBar,
                             QTabWidget, QToolButton, QVBoxLayout, QWidget)

from . import theme


def tool(name, tip="", checkable=False, size=16):
    b = QToolButton()
    b.setIcon(theme.icon(name, size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)
    b.setCheckable(checkable)
    b.setAutoRaise(True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def kbd(text):
    lb = QLabel(text)
    lb.setObjectName("kbd")
    return lb


def menu(parent):
    m = QMenu(parent)
    m.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    m.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
    m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    return m


def fade(w, ms=170):
    """Fade a widget in. The effect is disabled afterwards so it costs nothing at rest."""
    eff = getattr(w, "_fx", None)
    if eff is None:
        eff = w._fx = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(eff)
        a = w._fa = QPropertyAnimation(eff, b"opacity", w)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.finished.connect(lambda: eff.setEnabled(False))
    a = w._fa
    a.stop()
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    eff.setEnabled(True)
    eff.setOpacity(0.0)
    a.start()


def animate_width(w, target, ms=220):
    old = getattr(w, "_wa", None)
    if old is not None:
        old.stop()
        old.deleteLater()
    a = w._wa = QVariantAnimation(w)
    a.setDuration(ms)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.setStartValue(float(w.width()))
    a.setEndValue(float(target))
    a.valueChanged.connect(lambda v: w.setFixedWidth(max(0, int(v))))
    a.start()


class TabBar(QTabBar):
    """Tab bar with an accent indicator that glides between tabs."""

    def __init__(self):
        super().__init__()
        self.setExpanding(False)
        self.setMovable(True)
        self.setDrawBase(False)
        self.setElideMode(Qt.TextElideMode.ElideRight)
        self.ind = QFrame(self)
        self.ind.setObjectName("tabInd")
        self.ind.hide()
        self.anim = QPropertyAnimation(self.ind, b"geometry", self)
        self.anim.setDuration(220)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(lambda: self.snap())
        self.currentChanged.connect(lambda _: self.snap(True))

    def snap(self, animate=False):
        i = self.currentIndex()
        if i < 0:
            self.ind.hide()
            return
        if self.anim.state() == QAbstractAnimation.State.Running and not animate:
            return
        r = self.tabRect(i)
        g = QRect(r.x() + 12, r.y(), max(8, r.width() - 24), 2)
        visible = self.ind.isVisible()
        self.ind.show()
        self.anim.stop()
        if animate and visible:
            self.anim.setStartValue(self.ind.geometry())
            self.anim.setEndValue(g)
            self.anim.start()
        else:
            self.ind.setGeometry(g)

    def tabLayoutChange(self):
        super().tabLayoutChange()
        QTimer.singleShot(0, self.snap)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self.snap)


class Tabs(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setTabBar(TabBar())
        self.setDocumentMode(True)
        self.setTabsClosable(True)


class EmptyState(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(3)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(72))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Cairn")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Your notes, linked.")
        sub.setObjectName("emptySub")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (logo, title, sub):
            lay.addWidget(w)
        lay.addSpacing(22)
        grid = QGridLayout()
        grid.setVerticalSpacing(10)
        rows = (("Create a note", "Ctrl N"), ("Search notes", "Ctrl K"), ("Open graph view", "Ctrl G"),
                ("Command palette", "Ctrl P"), ("Daily note", "Ctrl D"), ("Toggle sidebar", "Ctrl \\"),
                ("Backlinks panel", "Ctrl J"))
        for r, (label, key) in enumerate(rows):
            t = QLabel(label)
            t.setObjectName("emptySub")
            grid.addWidget(t, r, 0)
            grid.addWidget(kbd(key), r, 1, Qt.AlignmentFlag.AlignRight)
        wrap = QWidget()
        wrap.setFixedWidth(280)
        wrap.setLayout(grid)
        lay.addWidget(wrap, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(4)


class Ribbon(QFrame):
    """Icon rail: switches sidebar views and launches graph / daily note / settings."""
    viewClicked = pyqtSignal(str)
    action = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("rail")
        self.setFixedWidth(52)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 12, 6, 10)
        lay.setSpacing(2)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(28))
        logo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(logo)
        lay.addSpacing(12)
        self.btns = {}
        for key, ic, tip in (("files", "files", "Files"), ("tags", "tag", "Tags"), ("history", "history", "History")):
            b = tool(ic, tip, True, 20)
            b.clicked.connect(lambda _=False, k=key: self.viewClicked.emit(k))
            self.btns[key] = b
            lay.addWidget(b)
        lay.addStretch()
        for key, ic, tip in (("graph", "graph", "Graph view  (Ctrl G)"), ("daily", "calendar", "Daily note  (Ctrl D)"),
                             ("github", "github", "Cairn on GitHub"), ("settings", "settings", "Settings  (Ctrl ,)")):
            b = tool(ic, tip, False, 20)
            b.clicked.connect(lambda _=False, k=key: self.action.emit(k))
            lay.addWidget(b)

    def set_view(self, key):
        for k, b in self.btns.items():
            b.setChecked(k == key)
