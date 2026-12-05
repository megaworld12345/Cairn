import html
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QPushButton, QScrollArea, QStackedWidget, QStyle,
                             QStyledItemDelegate, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import history, settings, theme
from .index import link_context, mention_context
from .search import MARK_A, MARK_B
from .widgets import kbd, menu, tool

R_KIND, R_PATH, R_SUB = (Qt.ItemDataRole.UserRole.value + i for i in (0, 1, 2))
TITLES = {"files": "Files", "tags": "Tags", "history": "History"}


# ---- file tree -------------------------------------------------------------------------------
class Node(QTreeWidgetItem):
    def __init__(self, path, is_dir, text=None):
        super().__init__([text or (path.name if is_dir else path.stem)])
        self.path, self.is_dir = path, is_dir
        self.setData(0, Qt.ItemDataRole.UserRole, is_dir)


class Row(QStyledItemDelegate):
    """Full-width rounded rows with hover / selection highlight."""

    def __init__(self, view):
        super().__init__(view)
        self.view = view

    def sizeHint(self, option, index):
        return QSize(0, 30)

    def paint(self, p, opt, idx):
        p.save()
        try:
            self._paint(p, opt, idx)
        finally:
            p.restore()

    def _paint(self, p, opt, idx):
        P = theme.P
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        st = opt.state
        sel = bool(st & QStyle.StateFlag.State_Selected)
        r = QRectF(6, opt.rect.y() + 1, self.view.viewport().width() - 12, opt.rect.height() - 2)
        if sel or st & QStyle.StateFlag.State_MouseOver:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*P["selc"]) if sel else QColor(*P["hoverc"]))
            p.drawRoundedRect(r, 7, 7)
        x, cy = opt.rect.x() + 4, opt.rect.center().y()
        is_dir = bool(idx.data(Qt.ItemDataRole.UserRole))
        if is_dir:
            name = "chev-d" if st & QStyle.StateFlag.State_Open else "chev-r"
            p.drawPixmap(QPointF(x + 2, cy - 6), theme.pm(name, P["muted"], 12))
        x += 20
        fm = p.fontMetrics()
        text = fm.elidedText(str(idx.data(Qt.ItemDataRole.DisplayRole)), Qt.TextElideMode.ElideRight, int(r.right() - x - 8))
        p.setPen(QColor(P["text"] if sel or is_dir else P["soft"]))
        p.drawText(QPointF(x, cy + (fm.ascent() - fm.descent()) / 2 + 0.5), text)
        p.restore()


class Tree(QTreeWidget):
    moved = pyqtSignal(object, object)  # path, destination folder
    deleteKey = pyqtSignal()
    renameKey = pyqtSignal()

    def __init__(self, drag=False):
        super().__init__()
        self.drag, self.root = drag, None
        if drag:
            self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
            self.setDragEnabled(True)
            self.setAcceptDrops(True)
            self.setDropIndicatorShown(True)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentItem():
            self.itemClicked.emit(self.currentItem(), 0)
            return
        if e.key() == Qt.Key.Key_Delete:
            self.deleteKey.emit()
            return
        if e.key() == Qt.Key.Key_F2:
            self.renameKey.emit()
            return
        super().keyPressEvent(e)

    def dropEvent(self, e):
        src, tgt = self.currentItem(), self.itemAt(e.position().toPoint())
        e.setDropAction(Qt.DropAction.IgnoreAction)  # the vault moves the file; the tree rebuilds itself
        e.ignore()
        if not self.drag or src is None or getattr(src, "path", None) is None or self.root is None:
            return
        dest = (tgt.path if tgt.is_dir else tgt.path.parent) if tgt is not None and getattr(tgt, "path", None) else self.root
        if dest != src.path.parent and dest != src.path and src.path not in dest.parents:
            self.moved.emit(src.path, dest)


# ---- history list ------------------------------------------------------------------------------
class HistDelegate(QStyledItemDelegate):
    rename = pyqtSignal(object)
    delete = pyqtSignal(object)

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.swallow = False

    def sizeHint(self, option, index):
        return QSize(0, 32 if index.data(R_KIND) == "header" else 50)

    def _rects(self, rect):
        cy = rect.center().y()
        trash = QRect(rect.right() - 34, cy - 11, 22, 22)
        return trash.translated(-26, 0), trash

    def paint(self, p, opt, idx):
        p.save()
        try:
            self._paint(p, opt, idx)
        finally:
            p.restore()

    def _paint(self, p, opt, idx):
        P = theme.P
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = opt.rect
        if idx.data(R_KIND) == "header":
            f = QFont(p.font())
            f.setPixelSize(11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(P["muted"]))
            p.drawText(QPointF(16, rect.bottom() - 8), str(idx.data(Qt.ItemDataRole.DisplayRole)).upper())
            p.restore()
            return
        st = opt.state
        sel = bool(st & QStyle.StateFlag.State_Selected)
        hov = bool(st & QStyle.StateFlag.State_MouseOver)
        r = QRectF(6, rect.y() + 1, self.view.viewport().width() - 12, rect.height() - 2)
        if sel or hov:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*P["selc"]) if sel else QColor(*P["hoverc"]))
            p.drawRoundedRect(r, 9, 9)
        full = QRect(rect.x(), rect.y(), self.view.viewport().width(), rect.height())
        pen_r, trash_r = self._rects(full)
        right = (pen_r.left() - 6) if hov else (r.right() - 12)
        fm = p.fontMetrics()
        title = fm.elidedText(str(idx.data(Qt.ItemDataRole.DisplayRole)), Qt.TextElideMode.ElideRight, int(right - 18))
        p.setPen(QColor(P["text"]))
        p.drawText(QPointF(18, rect.y() + 21), title)
        f = QFont(p.font())
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor(P["muted"]))
        sub = p.fontMetrics().elidedText(str(idx.data(R_SUB) or ""), Qt.TextElideMode.ElideRight, int(right - 18))
        p.drawText(QPointF(18, rect.y() + 38), sub)
        if hov:
            p.drawPixmap(QPointF(pen_r.x() + 3, pen_r.y() + 3), theme.pm("edit", P["soft"], 16))
            p.drawPixmap(QPointF(trash_r.x() + 3, trash_r.y() + 3), theme.pm("trash", P["danger"], 16))
        p.restore()

    def editorEvent(self, ev, model, opt, idx):
        if ev.type() == QEvent.Type.MouseButtonRelease and idx.data(R_KIND) == "note":
            full = QRect(opt.rect.x(), opt.rect.y(), self.view.viewport().width(), opt.rect.height())
            pen_r, trash_r = self._rects(full)
            pos = ev.position().toPoint()
            path = Path(idx.data(R_PATH))
            if pen_r.contains(pos):
                self.swallow = True
                self.rename.emit(path)
                return True
            if trash_r.contains(pos):
                self.swallow = True
                self.delete.emit(path)
                return True
        return super().editorEvent(ev, model, opt, idx)


class HistoryList(QListWidget):
    deleteKey = pyqtSignal()
    renameKey = pyqtSignal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Delete:
            self.deleteKey.emit()
        elif e.key() == Qt.Key.Key_F2:
            self.renameKey.emit()
        else:
            super().keyPressEvent(e)


# ---- sidebar -------------------------------------------------------------------------------------
class Sidebar(QFrame):
    openRequested = pyqtSignal(object)
    action = pyqtSignal(str, object)   # new_note|new_folder|rename|duplicate|move|history|reveal|delete(list), payload
    moveRequested = pyqtSignal(object, object)
    vaultRequested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.vault, self._items, self.view = None, {}, "files"
        self._tags_dirty = self._hist_dirty = True
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 10)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(2)
        self.title = QLabel("Files")
        self.title.setObjectName("viewTitle")
        self.b_note = tool("file-plus", "New note  (Ctrl N)")
        self.b_dir = tool("folder-plus", "New folder")
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(self.b_note)
        head.addWidget(self.b_dir)
        lay.addLayout(head)

        self.box = QFrame()
        self.box.setObjectName("search")
        self.box.setFixedHeight(36)
        bl = QHBoxLayout(self.box)
        bl.setContentsMargins(11, 0, 8, 0)
        bl.setSpacing(7)
        ic = QLabel()
        ic.setPixmap(theme.pm("search", theme.MUTED, 15))
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Search all notes")
        self.edit.installEventFilter(self)
        self.edit.textChanged.connect(self._search)
        bl.addWidget(ic)
        bl.addWidget(self.edit, 1)
        bl.addWidget(kbd("Ctrl K"))
        lay.addWidget(self.box)

        self.stack = QStackedWidget()
        self.tree = self._tree(Tree(drag=True), menu=True)
        self.tree.moved.connect(self.moveRequested)
        self.tags = self._tree(Tree())
        self.hist = HistoryList()
        self.hist.setObjectName("history")
        self.hist.setFrameShape(QFrame.Shape.NoFrame)
        self.hist.setMouseTracking(True)
        self.hist.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.hist.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.hist.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.hist.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.hdel = HistDelegate(self.hist)
        self.hist.setItemDelegate(self.hdel)
        self.hdel.rename.connect(lambda p: self.action.emit("rename", p))
        self.hdel.delete.connect(lambda p: self.action.emit("delete", [p]))
        self.hist.itemClicked.connect(self._hist_click)
        self.hist.customContextMenuRequested.connect(self._hist_menu)
        self.hist.deleteKey.connect(lambda: self._hist_delete())
        self.hist.renameKey.connect(self._hist_rename)
        self.results = QListWidget()
        self.results.setObjectName("results")
        self.results.setFrameShape(QFrame.Shape.NoFrame)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.itemClicked.connect(lambda it: self.openRequested.emit(Path(it.data(R_PATH))))
        for w in (self.tree, self.tags, self.hist, self.results):
            self.stack.addWidget(w)
        lay.addWidget(self.stack, 1)

        self.foot = QPushButton()
        self.foot.setObjectName("vaultBtn")
        self.foot.setIcon(theme.icon("folder"))
        self.foot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.foot.setToolTip("Switch vault  (Ctrl O)")
        self.foot.clicked.connect(self.vaultRequested)
        lay.addWidget(self.foot)

        self._hist_timer = QTimer(self)
        self._hist_timer.setSingleShot(True)
        self._hist_timer.setInterval(300)
        self._hist_timer.timeout.connect(self._build_history)

    def _tree(self, t, menu=False):
        t.setHeaderHidden(True)
        t.setRootIsDecorated(False)
        t.setIndentation(14)
        t.setFrameShape(QFrame.Shape.NoFrame)
        t.setMouseTracking(True)
        t.setUniformRowHeights(True)
        t.setAnimated(True)
        t.setItemDelegate(Row(t))
        t.setExpandsOnDoubleClick(False)
        t.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
        t.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        t.itemClicked.connect(self._click)
        if menu:
            t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            t.deleteKey.connect(self._tree_delete)
            t.renameKey.connect(self._tree_rename)
            t.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            t.customContextMenuRequested.connect(self._menu)
        return t

    # ---- views ------------------------------------------------------------------------------------
    def set_view(self, name):
        self.view = name
        self.title.setText(TITLES[name])
        self.b_dir.setVisible(name == "files")
        self._show_page()

    def _show_page(self):
        if self.edit.text().strip():
            self.stack.setCurrentIndex(3)
            return
        i = {"files": 0, "tags": 1, "history": 2}[self.view]
        self.stack.setCurrentIndex(i)
        if i == 1 and self._tags_dirty:
            self._build_tags()
        if i == 2 and self._hist_dirty:
            self._build_history()

    def index_changed(self):
        self._tags_dirty = self._hist_dirty = True
        if self.stack.currentIndex() == 1:
            self._build_tags()
        elif self.stack.currentIndex() == 2:
            self._hist_timer.start()

    def rebuild(self, vault):
        self.vault = vault
        self.foot.setText("  " + vault.root.name)
        self.tree.root = vault.root
        first = not self._items
        open_dirs = {p for p, n in self._items.items() if n.is_dir and n.isExpanded()}
        t = self.tree
        t.setUpdatesEnabled(False)
        t.clear()
        self._items = {}
        parents = {vault.root: t.invisibleRootItem()}
        for d in sorted(vault.dirs, key=lambda p: (len(p.parts), p.name.lower())):
            par = parents.get(d.parent)
            if par is not None:
                n = parents[d] = self._items[d] = Node(d, True)
                par.addChild(n)
        for f in sorted(vault.cache, key=lambda p: p.name.lower()):
            par = parents.get(f.parent)
            if par is not None:
                n = self._items[f] = Node(f, False)
                par.addChild(n)
        for p, n in self._items.items():
            if n.is_dir and (first or p in open_dirs):
                n.setExpanded(True)
        t.setUpdatesEnabled(True)
        self._tags_dirty = self._hist_dirty = True
        self._show_page()
        if self.edit.text().strip():
            self._search(self.edit.text())

    def select(self, path):
        n = self._items.get(path)
        if n is None:
            self.tree.clearSelection()
            return
        p = n.parent()
        while p is not None:
            p.setExpanded(True)
            p = p.parent()
        self.tree.setCurrentItem(n)
        self.tree.scrollToItem(n)

    def focus_search(self):
        self.edit.setFocus()
        self.edit.selectAll()

    # ---- tags ---------------------------------------------------------------------------------------
    def _build_tags(self):
        self._tags_dirty = False
        t, v = self.tags, self.vault
        if v is None:
            return
        open_tags = {t.topLevelItem(i).text(0) for i in range(t.topLevelItemCount()) if t.topLevelItem(i).isExpanded()}
        by = {}
        for p, tg in v.tags.items():
            for x in tg:
                by.setdefault(x, []).append(p)
        t.setUpdatesEnabled(False)
        t.clear()
        for tag in sorted(by):
            node = Node(None, True, f"#{tag}")
            node.setText(0, f"#{tag}")
            for p in sorted(by[tag], key=lambda q: q.stem.lower()):
                node.addChild(Node(p, False))
            t.addTopLevelItem(node)
            node.setExpanded(f"#{tag}" in open_tags)
        t.setUpdatesEnabled(True)

    # ---- history --------------------------------------------------------------------------------------
    def _build_history(self):
        self._hist_dirty = False
        v = self.vault
        if v is None:
            return
        rec = settings.recent()
        rows = sorted(((max(v.mtime(p), rec.get(str(p), 0.0)), p) for p in v.cache), reverse=True)[:400]
        keep = {Path(i.data(R_PATH)) for i in self.hist.selectedItems() if i.data(R_KIND) == "note"}
        self.hist.setUpdatesEnabled(False)
        self.hist.clear()
        last, now = None, time.time()
        for ts, p in rows:
            g = history.group_label(ts, now)
            if g != last:
                h = QListWidgetItem(g)
                h.setFlags(Qt.ItemFlag.NoItemFlags)
                h.setData(R_KIND, "header")
                self.hist.addItem(h)
                last = g
            try:
                folder = p.parent.relative_to(v.root).as_posix()
            except ValueError:
                folder = ""
            it = QListWidgetItem(p.stem)
            it.setData(R_KIND, "note")
            it.setData(R_PATH, str(p))
            it.setData(R_SUB, f"{history.ago(ts, now)}" + (f"  ·  {folder}" if folder and folder != "." else ""))
            self.hist.addItem(it)
            if p in keep:
                it.setSelected(True)
        self.hist.setUpdatesEnabled(True)

    def _hist_paths(self):
        return [Path(i.data(R_PATH)) for i in self.hist.selectedItems() if i.data(R_KIND) == "note"]

    def _hist_click(self, item):
        if self.hdel.swallow:
            self.hdel.swallow = False
            return
        if item.data(R_KIND) == "note" and len(self.hist.selectedItems()) == 1:
            self.openRequested.emit(Path(item.data(R_PATH)))

    def _hist_delete(self):
        ps = self._hist_paths()
        if ps:
            self.action.emit("delete", ps)

    def _hist_rename(self):
        ps = self._hist_paths()
        if len(ps) == 1:
            self.action.emit("rename", ps[0])

    def _hist_menu(self, pos):
        it = self.hist.itemAt(pos)
        if it is None or it.data(R_KIND) != "note":
            return
        if not it.isSelected():
            self.hist.clearSelection()
            it.setSelected(True)
        ps = self._hist_paths()
        m = menu(self)

        def add(text, fn):
            m.addAction(text).triggered.connect(lambda _=False: fn())

        if len(ps) == 1:
            p = ps[0]
            add("Open", lambda: self.openRequested.emit(p))
            m.addSeparator()
            add("Rename…", lambda: self.action.emit("rename", p))
            add("Duplicate", lambda: self.action.emit("duplicate", p))
            add("Move to…", lambda: self.action.emit("move", p))
            add("Version history…", lambda: self.action.emit("history", p))
            add("Show in folder", lambda: self.action.emit("reveal", p))
            m.addSeparator()
        add(f"Delete {len(ps)} notes" if len(ps) > 1 else "Delete", lambda: self.action.emit("delete", ps))
        m.exec(self.hist.viewport().mapToGlobal(pos))

    # ---- global search -----------------------------------------------------------------------------------
    def _search(self, text):
        if not text.strip() or self.vault is None:
            self._show_page()
            return
        self.results.clear()
        P = theme.P
        for path, title, snip in self.vault.search(text):
            s = html.escape(snip).replace(html.escape(MARK_A), f'<b style="color:{P["accent2"]}">').replace(
                html.escape(MARK_B), "</b>").replace(MARK_A, f'<b style="color:{P["accent2"]}">').replace(MARK_B, "</b>")
            lb = QLabel(f'<div style="font-size:13px;font-weight:600">{html.escape(title)}</div>'
                        f'<div style="color:{P["muted"]};font-size:11px">{s}</div>')
            lb.setWordWrap(True)
            lb.setContentsMargins(8, 4, 8, 4)
            lb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            it = QListWidgetItem()
            it.setData(R_PATH, path)
            it.setSizeHint(QSize(0, 66))
            self.results.addItem(it)
            self.results.setItemWidget(it, lb)
        self.stack.setCurrentIndex(3)

    def _enter(self):
        if self.results.count():
            self.openRequested.emit(Path(self.results.item(0).data(R_PATH)))

    # ---- file tree actions ----------------------------------------------------------------------------------
    def _tree_paths(self):
        return [n.path for n in self.tree.selectedItems() if getattr(n, "path", None) is not None]

    def _tree_delete(self):
        ps = self._tree_paths()
        if ps:
            self.action.emit("delete", ps)

    def _tree_rename(self):
        ps = self._tree_paths()
        if len(ps) == 1:
            self.action.emit("rename", ps[0])

    def _click(self, item, _col=0):
        if QApplication.keyboardModifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            return  # multi-select with Ctrl / Shift: do not open
        if item.is_dir:
            item.setExpanded(not item.isExpanded())
        elif item.path is not None:
            self.openRequested.emit(item.path)

    def _menu(self, pos):
        it = self.tree.itemAt(pos)
        base = (it.path if it.is_dir else it.path.parent) if it else self.vault.root
        if it is not None and not it.isSelected():
            self.tree.clearSelection()
            it.setSelected(True)
        sel = self._tree_paths()
        m = menu(self)

        def add(text, act, payload):
            m.addAction(text).triggered.connect(lambda _=False: self.action.emit(act, payload))

        add("New note", "new_note", base)
        add("New folder", "new_folder", base)
        if it:
            m.addSeparator()
            add("Rename…", "rename", it.path)
            if not it.is_dir:
                add("Duplicate", "duplicate", it.path)
                add("Move to…", "move", it.path)
                add("Version history…", "history", it.path)
            add("Show in folder", "reveal", it.path)
            m.addSeparator()
            add(f"Delete {len(sel)} items" if len(sel) > 1 else "Delete", "delete", sel or [it.path])
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def eventFilter(self, obj, ev):
        if obj is self.edit:
            t = ev.type()
            if t in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                self.box.setProperty("focus", t == QEvent.Type.FocusIn)
                s = self.box.style()
                s.unpolish(self.box)
                s.polish(self.box)
            elif t == QEvent.Type.KeyPress:
                k = ev.key()
                if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self._enter()
                    return True
                if k == Qt.Key.Key_Down and self.results.count() and self.stack.currentIndex() == 3:
                    self.results.setFocus()
                    self.results.setCurrentRow(0)
                    return True
                if k == Qt.Key.Key_Escape:
                    self.edit.clear()
                    return True
        return super().eventFilter(obj, ev)


# ---- inspector ---------------------------------------------------------------------------------------
class ClickLabel(QLabel):
    clicked = pyqtSignal()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class RowList(QFrame):
    picked = pyqtSignal(object)

    def __init__(self, title, empty="None yet"):
        super().__init__()
        self.title, self.empty = title, empty
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(1)
        self.head = QLabel()
        self.head.setObjectName("panelTitle")
        self.lay.addWidget(self.head)
        self.rows = []

    def set(self, rows):
        """rows: [(key, title, sub, level)]"""
        for w in self.rows:
            self.lay.removeWidget(w)
            w.deleteLater()
        self.rows = []
        P = theme.P
        self.head.setText(f"{self.title.upper()}  {len(rows)}")
        if not rows:
            rows = [(None, f'<span style="color:{P["muted"]}">{self.empty}</span>', "", 0)]
        for key, title, sub, level in rows[:60]:
            h = "&nbsp;" * 3 * level + title
            if sub:
                h += f'<br><span style="color:{P["muted"]};font-size:11px">{html.escape(sub)}</span>'
            lb = ClickLabel(h)
            lb.setObjectName("rowItem")
            lb.setWordWrap(True)
            lb.setTextFormat(Qt.TextFormat.RichText)
            if key is not None:
                lb.setCursor(Qt.CursorShape.PointingHandCursor)
                lb.clicked.connect(lambda k=key: self.picked.emit(k))
            self.lay.addWidget(lb)
            self.rows.append(lb)


class Inspector(QFrame):
    openRequested = pyqtSignal(object)
    gotoRequested = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("inspector")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(18)
        self.outline = RowList("Outline", "No headings")
        self.back = RowList("Backlinks")
        self.unl = RowList("Unlinked mentions")
        self.out = RowList("Outgoing links")
        for w in (self.outline, self.back, self.unl, self.out):
            lay.addWidget(w)
        lay.addStretch()
        area.setWidget(body)
        outer.addWidget(area)
        self.outline.picked.connect(lambda k: self.gotoRequested.emit(int(k)))
        for w in (self.back, self.unl, self.out):
            w.picked.connect(self.openRequested)
        self.show_for(None, None)
        self.set_outline([])

    def set_outline(self, heads):
        T = theme.P["text"]
        self.outline.set([(ln, f'<span style="color:{T}">{html.escape(t)}</span>', "", lvl - 1) for lvl, t, ln in heads])

    def show_for(self, vault, path):
        T = theme.P["text"]
        title = lambda p: f'<span style="color:{T}">{html.escape(p.stem)}</span>'
        if vault is None or path is None:
            for w in (self.back, self.unl, self.out):
                w.set([])
            return
        key = path.stem.lower()
        back = sorted((q for q, outs in vault.links.items() if path in outs), key=lambda p: p.stem.lower())
        self.back.set([(q, title(q), link_context(vault.text(q) or "", key), 0) for q in back[:60]])
        mentions, done = [], set(back)
        if len(path.stem) >= 3:
            low = path.stem.lower()
            for q, text in vault.lower.items():
                if q != path and q not in done and low in text:
                    ctx = mention_context(vault.text(q) or "", path.stem)
                    if ctx:
                        mentions.append((q, title(q), ctx, 0))
                        if len(mentions) >= 40:
                            break
        self.unl.set(mentions)
        out = sorted(vault.links.get(path, ()), key=lambda p: p.stem.lower())
        self.out.set([(q, title(q), "", 0) for q in out])
