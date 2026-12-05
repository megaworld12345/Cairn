import math
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QFrame, QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QGraphicsScene,
                             QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QSlider)

from . import colors, theme
from .layout import Layout
from .widgets import tool

DIM = 0.16


class GNode(QGraphicsEllipseItem):
    def __init__(self, g, i, r, title, ghost):
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.g, self.i, self.r = g, i, r
        self.setPen(QPen(Qt.PenStyle.NoPen))
        self.setZValue(1)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.label = QGraphicsSimpleTextItem(title if len(title) < 30 else title[:28] + "…", self)
        self.label.setBrush(QBrush(QColor(theme.P["muted"])))
        f = QFont(theme.font.ui)
        f.setPixelSize(11)
        f.setItalic(ghost)
        self.label.setFont(f)
        self.label.setPos(-self.label.boundingRect().width() / 2, r + 3)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged and not self.g.busy:
            self.g.moved(self.i, self.pos())
        return super().itemChange(change, value)

    def hoverEnterEvent(self, e):
        self.g.focus(self.i)
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        self.g.focus(-1)
        super().hoverLeaveEvent(e)

    def mousePressEvent(self, e):
        self._p0 = e.scenePos()
        self.g.sim.pinned = self.i
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self.g.sim.pinned = -1
        if (e.scenePos() - self._p0).manhattanLength() < 4:
            self.g.clicked(self.i)


class GraphView(QGraphicsView):
    openRequested = pyqtSignal(object)   # Path
    ghostRequested = pyqtSignal(str)     # name of a note that does not exist yet

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(-6000, -6000, 12000, 12000, self))
        self.setBackgroundBrush(QBrush(QColor(theme.P["bg"])))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.vault, self.current = None, None
        self.local, self.ghosts, self.by_folder, self.depth, self.query = False, False, False, 2, ""
        self.keys, self.edges, self.nodes, self.adj = [], [], [], []
        self.sim, self.busy, self.fi, self._auto, self._frames = None, False, -1, True, 0
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(220)
        self._debounce.timeout.connect(self._rebuild)
        self._build_bar()
        self._mk_items()

    # ---- control bar ----------------------------------------------------------------------
    def _build_bar(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("graphBar")
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(8, 6, 8, 6)
        bl.setSpacing(4)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter notes…")
        self.filter.setFixedWidth(150)
        self.filter.textChanged.connect(self._on_filter)
        self.b_local = tool("target", "Local graph around the current note", True)
        self.depth_s = QSlider(Qt.Orientation.Horizontal)
        self.depth_s.setRange(1, 4)
        self.depth_s.setValue(self.depth)
        self.depth_s.setFixedWidth(64)
        self.depth_s.setToolTip("Depth (links away from the current note)")
        self.depth_s.hide()
        self.b_ghost = tool("ghost", "Show links to notes that do not exist yet", True)
        self.b_color = tool("palette", "Color notes by folder", True)
        self.b_fit = tool("fit", "Fit to view")
        for w in (self.filter, self.b_local, self.depth_s, self.b_ghost, self.b_color, self.b_fit):
            bl.addWidget(w)
        self.b_local.toggled.connect(self._on_local)
        self.depth_s.valueChanged.connect(self._on_depth)
        self.b_ghost.toggled.connect(lambda c: self._set("ghosts", c))
        self.b_color.toggled.connect(lambda c: self._set("by_folder", c))
        self.b_fit.clicked.connect(self._refit)
        self.info = QLabel(self)
        self.info.setObjectName("graphInfo")

    def _on_filter(self, t):
        self.query = t
        self._debounce.start()

    def _on_local(self, c):
        self.local = c
        self.depth_s.setVisible(c)
        self.bar.adjustSize()
        self._rebuild()

    def _on_depth(self, v):
        self.depth = v
        self._rebuild()

    def _set(self, name, value):
        setattr(self, name, value)
        self._rebuild()

    # ---- build -------------------------------------------------------------------------------
    def _mk_items(self):
        P = theme.P
        self.edge_item, self.hl_item = QGraphicsPathItem(), QGraphicsPathItem()
        for it, col, w, z in ((self.edge_item, P["edge"], 1.0, 0), (self.hl_item, P["accent"], 1.8, 0.5)):
            pen = QPen(QColor(col), w)
            pen.setCosmetic(True)
            it.setPen(pen)
            it.setZValue(z)
            self.scene().addItem(it)

    def _title(self, key):
        return key.stem if isinstance(key, Path) else self.vault.gnames.get(key, key)

    def sync(self, vault, current=None):
        self.vault, self.current = vault, current
        self._rebuild()

    def _rebuild(self):
        v = self.vault
        if v is None:
            return
        keys = sorted(v.cache, key=lambda p: p.stem.lower()) + (sorted(v.gnames) if self.ghosts else [])
        idx = {k: i for i, k in enumerate(keys)}
        full = set()
        for a, outs in v.links.items():
            if a in idx:
                full |= {tuple(sorted((idx[a], idx[b]))) for b in outs if b in idx}
        if self.ghosts:
            for a, gs in v.ghosts.items():
                if a in idx:
                    full |= {tuple(sorted((idx[a], idx[g]))) for g in gs if g in idx}
        adj0 = [set() for _ in keys]
        for a, b in full:
            adj0[a].add(b)
            adj0[b].add(a)
        keep = set(range(len(keys)))
        if self.local and self.current in idx:
            seen = frontier = {idx[self.current]}
            for _ in range(self.depth):
                frontier = {n for f in frontier for n in adj0[f]} - seen
                seen = seen | frontier
            keep = seen
        q = self.query.strip().lower()
        if q:
            keep = {i for i in keep if q in self._title(keys[i]).lower()}
        order = sorted(keep)
        remap = {o: n for n, o in enumerate(order)}
        nk = [keys[i] for i in order]
        ne = sorted((remap[a], remap[b]) for a, b in full if a in remap and b in remap)
        if nk == self.keys and ne == self.edges:
            self._recolor()
            return
        old = {k: self.sim.pos[i] for i, k in enumerate(self.keys)} if self.sim is not None else {}
        n = len(nk)
        adj = [set() for _ in nk]
        for a, b in ne:
            adj[a].add(b)
            adj[b].add(a)
        rng = np.random.default_rng(3)
        spread = 30 + 14 * math.sqrt(n)
        pos = np.zeros((n, 2))
        for i, k in enumerate(nk):
            if k in old:
                pos[i] = old[k]
                continue
            near = [old[nk[j]] for j in adj[i] if nk[j] in old]
            pos[i] = near[0] + rng.normal(0, 25, 2) if near else rng.normal(0, spread, 2)
        self.timer.stop()
        self.fi = -1
        self.scene().clear()
        self._mk_items()
        self.keys, self.edges, self.adj = nk, ne, adj
        self.nodes = []
        for i, k in enumerate(nk):
            it = GNode(self, i, 4 + 2.2 * math.sqrt(len(adj[i])), self._title(k), isinstance(k, str))
            self.scene().addItem(it)
            self.nodes.append(it)
        self.sim = Layout(pos, ne)
        if old:
            self.sim.alpha = 0.4
        elif n <= 400:
            for _ in range(60):
                self.sim.step()
        self._recolor()
        shown = f"{n} notes" if not self.ghosts else f"{n} nodes"
        self.info.setText(f"{shown}  ·  {len(ne)} links")
        self.info.adjustSize()
        self._tick()
        self.timer.start()

    def _folder_color(self, p):
        try:
            parts = p.relative_to(self.vault.root).parts
        except ValueError:
            return theme.P["node"]
        if len(parts) < 2:
            return theme.P["node"]
        tops = sorted({k.relative_to(self.vault.root).parts[0] for k in self.keys
                       if isinstance(k, Path) and len(k.relative_to(self.vault.root).parts) > 1})
        return colors.FOLDER_COLORS[tops.index(parts[0]) % len(colors.FOLDER_COLORS)]

    def _recolor(self):
        P = theme.P
        for it, k in zip(self.nodes, self.keys):
            ghost = isinstance(k, str)
            if k == self.current:
                c = P["accent"]
            elif ghost:
                c = P["ghost"]
            elif self.by_folder:
                c = self._folder_color(k)
            else:
                c = P["node"]
            if ghost:
                it.setBrush(QBrush(Qt.BrushStyle.NoBrush))
                it.setPen(QPen(QColor(c), 1.6))
            else:
                it.setBrush(QBrush(QColor(c)))
                it.setPen(QPen(Qt.PenStyle.NoPen))

    def clicked(self, i):
        k = self.keys[i]
        if isinstance(k, Path):
            self.openRequested.emit(k)
        else:
            self.ghostRequested.emit(self._title(k))

    # ---- simulation ----------------------------------------------------------------------------
    def _tick(self):
        L = self.sim
        if L is None:
            self.timer.stop()
            return
        if L.active:
            L.step()
        self.busy = True
        for it, (x, y) in zip(self.nodes, L.pos.tolist()):
            it.setPos(x, y)
        self.busy = False
        self._draw_edges()
        self._frames += 1
        if not L.active:
            self.timer.stop()
            if self._auto:
                self.fit()
        elif self._auto and self._frames % 15 == 0:
            self.fit()

    def _draw_edges(self):
        pts = self.sim.pos.tolist()
        path = QPainterPath()
        for a, b in self.edges:
            path.moveTo(*pts[a])
            path.lineTo(*pts[b])
        self.edge_item.setPath(path)
        if self.fi >= 0:
            self._draw_hl()

    def _draw_hl(self):
        pts, i = self.sim.pos.tolist(), self.fi
        path = QPainterPath()
        for j in self.adj[i]:
            path.moveTo(*pts[i])
            path.lineTo(*pts[j])
        self.hl_item.setPath(path)

    def moved(self, i, p):
        self.sim.pos[i] = (p.x(), p.y())
        self.sim.heat(0.35)
        self._draw_edges()
        if not self.timer.isActive():
            self.timer.start()

    def focus(self, i):
        self.fi = i
        if i < 0:
            for it in self.nodes:
                it.setOpacity(1.0)
            self.hl_item.setPath(QPainterPath())
            self.edge_item.setOpacity(1.0)
            self._labels()
            return
        near = self.adj[i] | {i}
        for it in self.nodes:
            on = it.i in near
            it.setOpacity(1.0 if on else DIM)
            if on:
                it.label.show()
        self.edge_item.setOpacity(0.3)
        self._draw_hl()

    # ---- view ---------------------------------------------------------------------------------------
    def _labels(self):
        show = self.transform().m11() >= 0.7
        for it in self.nodes:
            it.label.setVisible(show)

    def fit(self):
        if not self.nodes:
            return
        r = self.scene().itemsBoundingRect().adjusted(-70, -70, 70, 70)
        self.fitInView(r, Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 1.3:
            self.resetTransform()
            self.scale(1.3, 1.3)
            self.centerOn(r.center())
        self._labels()

    def _refit(self):
        self._auto = True
        self.fit()

    def wheelEvent(self, e):
        self._auto = False
        cur = self.transform().m11()
        s = min(max(cur * 1.0016 ** e.angleDelta().y(), 0.08), 5.0) / cur
        self.scale(s, s)
        self._labels()

    def mousePressEvent(self, e):
        self._auto = False
        super().mousePressEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if self._auto:
            QTimer.singleShot(0, self.fit)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.bar.adjustSize()
        self.bar.move(14, 12)
        self.info.move(20, self.bar.y() + self.bar.height() + 8)
        if self._auto:
            self.fit()
