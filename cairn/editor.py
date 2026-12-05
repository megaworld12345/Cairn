import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote

from PyQt6.QtCore import QEasingCurve, QStringListModel, QTimer, QUrl, QVariantAnimation, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QImage, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (QButtonGroup, QCompleter, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QSplitter,
                             QTextBrowser, QVBoxLayout, QWidget)

from . import mdhtml, settings, theme
from .aio import run_async
from .index import WIKI, headings
from .textlogic import continue_list, is_list_line, shift, toggle_wrap
from .widgets import tool

try:
    from PyQt6.QtWebEngineCore import QWebEnginePage
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    HAVE_WEB = True
except ImportError:
    HAVE_WEB = False

OPEN_LINK = re.compile(r"\[\[([^\[\]\n|#]*)$")
HEAD = re.compile(r"(#{1,6})\s+\S")
INLINE_MATH = re.compile(r"(?<![\\$\w])\$(?!\s)[^$\n]+?(?<!\s)\$(?![\d$])|\$\$[^\n]+?\$\$")


def _fmt(color=None, bold=False, italic=False, mono=False, bg=None):
    f = QTextCharFormat()
    if color:
        f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(700)
    if italic:
        f.setFontItalic(True)
    if mono:
        f.setFontFamilies([theme.font.mono])
    if bg:
        f.setBackground(QColor(bg))
    return f


class MdHighlighter(QSyntaxHighlighter):
    """Block states: 0 text, 1 code fence, 2 frontmatter, 3 display math."""

    def __init__(self, doc, px=15):
        super().__init__(doc)
        P = theme.P
        self.heads = []
        for k in (1.75, 1.5, 1.28, 1.14, 1.06, 1.0):
            f = QTextCharFormat()
            fo = QFont(theme.font.ui)
            fo.setPixelSize(round(px * k))
            fo.setWeight(QFont.Weight.Bold)
            f.setFont(fo)
            f.setForeground(QColor(P["text"]))
            self.heads.append(f)
        self.marker = _fmt(P["accent"])
        self.code = _fmt(P["code"], mono=True, bg=P["side"])
        self.meta = _fmt(P["muted"], mono=True)
        self.math = _fmt(P["math"], mono=True)
        c = re.compile
        self.rules = [
            (c(r"^\s*>.*$"), _fmt(P["muted"], italic=True)),
            (c(r"^\s*(?:[-*+]|\d+\.)\s"), _fmt(P["accent"], bold=True)),
            (c(r"\[[ xX]\]"), _fmt(P["accent"])),
            (c(r"^(?:-{3,}|\*{3,})\s*$"), _fmt(P["muted"])),
            (c(r"\*\*[^*\n]+\*\*|__[^_\n]+__"), _fmt(bold=True)),
            (c(r"(?<![*\w])\*[^*\n]+\*(?!\*)|(?<![_\w])_[^_\n]+_(?![_\w])"), _fmt(italic=True)),
            (c(r"~~[^~\n]+~~"), _fmt(P["muted"])),
            (c(r"==[^=\n]+=="), _fmt(P["math"])),
            (c(r"`[^`\n]+`"), _fmt(P["code"], mono=True, bg=P["field"])),
            (c(r"\[[^\]\n]+\]\([^)\n]+\)"), _fmt(P["link"])),
            (c(r"(?<![\w&#/(`])#[A-Za-z][\w/-]*"), _fmt(P["tag"])),
            (INLINE_MATH, self.math),
            (c(r"\[\[[^\[\]\n]+\]\]"), _fmt(P["accent2"])),
        ]

    def _apply(self, start, count, fmt):
        f = QTextCharFormat(self.format(start))
        f.merge(fmt)
        self.setFormat(start, count, f)

    def highlightBlock(self, text):
        prev, s = self.previousBlockState(), text.strip()
        if self.currentBlock().blockNumber() == 0 and s == "---":
            self.setFormat(0, len(text), self.meta)
            self.setCurrentBlockState(2)
            return
        if prev == 2:
            self.setFormat(0, len(text), self.meta)
            self.setCurrentBlockState(0 if s in ("---", "...") else 2)
            return
        if prev == 3:
            self.setFormat(0, len(text), self.math)
            self.setCurrentBlockState(0 if "$$" in text else 3)
            return
        fence = s.startswith("```")
        if prev == 1 or fence:
            self.setFormat(0, len(text), self.code)
            self.setCurrentBlockState(0 if (prev == 1 and fence) else 1)
            return
        if s.startswith("$$") and s.count("$$") == 1:
            self.setFormat(0, len(text), self.math)
            self.setCurrentBlockState(3)
            return
        self.setCurrentBlockState(0)
        m = HEAD.match(text)
        if m:
            n = len(m.group(1))
            self.setFormat(0, len(text), self.heads[n - 1])
            self._apply(0, n, self.marker)
        for rx, fmt in self.rules:
            for m in rx.finditer(text):
                if m.end() > m.start():
                    self._apply(m.start(), m.end() - m.start(), fmt)


def _center(view):
    m = max(28, (view.width() - 780) // 2)
    view.setViewportMargins(m, 20, m, 20)


class Editor(QPlainTextEdit):
    linkClicked = pyqtSignal(str)
    imageSaved = pyqtSignal()

    def __init__(self, px=15):
        super().__init__()
        self.setObjectName("editor")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.note_path, self.root = None, None
        self.setTabStopDistance(28)
        self.setCursorWidth(2)
        self.hl = None
        self.apply_px(px)
        self.model = QStringListModel(self)
        self.comp = QCompleter(self.model, self)
        self.comp.setWidget(self)
        self.comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.comp.setFilterMode(Qt.MatchFlag.MatchContains)
        self.comp.popup().setObjectName("completer")
        self.comp.activated[str].connect(self._insert)

    def apply_px(self, px):
        f = QFont(theme.font.ui)
        f.setPixelSize(px)
        self.setFont(f)
        if self.hl is not None:
            self.hl.setDocument(None)
            self.hl.deleteLater()
        self.hl = MdHighlighter(self.document(), px)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        _center(self)

    def insert_snippet(self, snippet):
        i = snippet.find("¦")
        tc = self.textCursor()
        start = tc.position()
        tc.insertText(snippet.replace("¦", "", 1))
        if i >= 0:
            tc.setPosition(start + i)
        self.setTextCursor(tc)
        self.setFocus()

    # ---- keys ---------------------------------------------------------------------------
    def _before(self):
        tc = self.textCursor()
        return tc.block().text()[: tc.positionInBlock()]

    def keyPressEvent(self, e):
        pop = self.comp.popup()
        k, mods = e.key(), e.modifiers()
        if pop.isVisible() and k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab,
                                     Qt.Key.Key_Backtab, Qt.Key.Key_Escape):
            e.ignore()
            return
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        if ctrl and k == Qt.Key.Key_B:
            return self._wrap("**")
        if ctrl and k == Qt.Key.Key_I:
            return self._wrap("*")
        if k == Qt.Key.Key_Tab and not ctrl:
            return self._indent(False)
        if k == Qt.Key.Key_Backtab:
            return self._indent(True)
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (mods & Qt.KeyboardModifier.ShiftModifier):
            if self._newline():
                return
        super().keyPressEvent(e)
        if e.text() == "[" and self._before().endswith("[["):
            tc = self.textCursor()
            tc.insertText("]]")
            tc.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.MoveAnchor, 2)
            self.setTextCursor(tc)
        if not (e.text() or k == Qt.Key.Key_Backspace):
            return
        m = OPEN_LINK.search(self._before())
        if not m:
            pop.hide()
            return
        self.comp.setCompletionPrefix(m.group(1))
        pop.setCurrentIndex(self.comp.completionModel().index(0, 0))
        cr = self.cursorRect()
        cr.setWidth(max(240, pop.sizeHintForColumn(0) + 24))
        self.comp.complete(cr)

    def _newline(self):
        tc = self.textCursor()
        line = tc.block().text()
        if tc.hasSelection() or tc.positionInBlock() != len(line):
            return False
        r = continue_list(line)
        if not r:
            return False
        tc.beginEditBlock()
        if r[0] == "clear":
            tc.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
            tc.removeSelectedText()
        else:
            tc.insertText("\n" + r[1])
        tc.endEditBlock()
        self.setTextCursor(tc)
        return True

    def _wrap(self, mark):
        tc = self.textCursor()
        sel = tc.selectedText()
        if "\u2029" in sel:
            return
        if sel:
            tc.insertText(toggle_wrap(sel, mark))
        else:
            tc.insertText(mark * 2)
            tc.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.MoveAnchor, len(mark))
        self.setTextCursor(tc)

    def _indent(self, out):
        tc = self.textCursor()
        if not tc.hasSelection() and not out and not is_list_line(tc.block().text()):
            tc.insertText("    ")
            return
        doc = self.document()
        a, b = doc.findBlock(tc.selectionStart()), doc.findBlock(tc.selectionEnd())
        if b != a and tc.selectionEnd() == b.position():
            b = b.previous()
        tc.beginEditBlock()
        blk = a
        while blk.isValid():
            bc = QTextCursor(blk)
            bc.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            bc.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            bc.insertText(shift(blk.text(), out))
            if blk == b:
                break
            blk = blk.next()
        tc.endEditBlock()

    def _insert(self, name):
        m = OPEN_LINK.search(self._before())
        if not m:
            return
        tc = self.textCursor()
        tc.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, len(m.group(1)))
        tc.insertText(name)
        if tc.block().text()[tc.positionInBlock():].startswith("]]"):
            tc.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor, 2)
        else:
            tc.insertText("]]")
        self.setTextCursor(tc)

    # ---- mouse / clipboard -------------------------------------------------------------------
    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            cur = self.cursorForPosition(e.position().toPoint())
            pos = cur.positionInBlock()
            for m in WIKI.finditer(cur.block().text()):
                if m.start() <= pos <= m.end():
                    self.linkClicked.emit(m.group(1).strip())
                    return
        super().mouseReleaseEvent(e)

    def insertFromMimeData(self, src):
        if src.hasImage() and self.note_path is not None and self.root is not None:
            img = src.imageData()
            if isinstance(img, QImage) and not img.isNull():
                img = QImage(img)
                folder = Path(self.root) / "attachments"
                p = folder / f"Pasted image {datetime.now():%Y%m%d-%H%M%S}.png"
                rel = os.path.relpath(p, self.note_path.parent).replace(os.sep, "/")

                def save():
                    folder.mkdir(parents=True, exist_ok=True)
                    return img.save(str(p), "PNG")

                run_async(save, lambda _r: self.imageSaved.emit())
                self.insertPlainText(f"![]({quote(rel)})\n")
                return
        super().insertFromMimeData(src)


# ---- previews ---------------------------------------------------------------------------------
class Preview(QTextBrowser):
    """Qt rich-text preview (fallback when QtWebEngine is not installed; no live math)."""
    linkClicked = pyqtSignal(str)
    is_web = False

    def __init__(self):
        super().__init__()
        self.setObjectName("preview")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setOpenLinks(False)
        f = QFont(theme.font.ui)
        f.setPixelSize(15)
        self.setFont(f)
        self.document().setDefaultStyleSheet(mdhtml.css(theme.font.mono, theme.P))
        self.anchorClicked.connect(self._click)
        self._seq = 0

    def resizeEvent(self, e):
        super().resizeEvent(e)
        _center(self)

    def show_md(self, text, names, base, root):
        self._seq += 1
        n, P = self._seq, dict(theme.P)
        run_async(lambda: mdhtml.render(text, names, P, base, root, web=False), lambda h: self._done(n, h))

    def _done(self, n, h):
        if n != self._seq or isinstance(h, Exception):
            return
        sb = self.verticalScrollBar()
        v = sb.value()
        self.setHtml(h)
        sb.setValue(v)

    def scroll_to_ratio(self, r):
        pb = self.verticalScrollBar()
        pb.setValue(int(r * pb.maximum()))

    def _click(self, url):
        s = url.toString()
        if s.startswith("wiki:"):
            self.linkClicked.emit(unquote(s[5:]))
        else:
            QDesktopServices.openUrl(url)


if HAVE_WEB:
    class _Page(QWebEnginePage):
        linkClicked = pyqtSignal(str)

        def acceptNavigationRequest(self, url, nav_type, is_main):
            if nav_type != QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
                return True
            s = url.toString()
            if s.startswith("wiki:"):
                self.linkClicked.emit(unquote(s[5:]))
            elif url.scheme() in ("http", "https", "mailto"):
                QDesktopServices.openUrl(url)
            elif url.hasFragment():
                self.runJavaScript(f"var e=document.getElementById({json.dumps(url.fragment())});if(e)e.scrollIntoView();")
            return False

    class WebPreview(QWebEngineView):
        """Chromium preview: full CSS, KaTeX math (matrices, aligned, cases…), Mermaid, highlighted code."""
        linkClicked = pyqtSignal(str)
        is_web = True
        proven = False

        def __init__(self):
            super().__init__()
            self.setObjectName("preview")
            self._pg = _Page(self)
            self.setPage(self._pg)
            self._pg.linkClicked.connect(self.linkClicked)
            self._pg.setBackgroundColor(QColor(theme.P["bg"]))
            self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            self._seq, self._ratio = 0, 0.0
            self.loadFinished.connect(self._loaded)

        def show_md(self, text, names, base, root):
            self._seq += 1
            n, P, ui, mono = self._seq, dict(theme.P), theme.font.ui, theme.font.mono

            def work():
                return mdhtml.page(mdhtml.render(text, names, P, base, root, web=True), P, ui, mono, theme.VENDOR)

            run_async(work, lambda h: self._done(n, h, base))

        def _done(self, n, h, base):
            if n == self._seq and not isinstance(h, Exception):
                self.setHtml(h, QUrl.fromLocalFile(str(base) + "/"))

        def _loaded(self, ok):
            if ok:
                WebPreview.proven = True
                settings.put("web_pending", False)  # the engine survived a full page load
            self._apply()
            QTimer.singleShot(300, self._apply)  # math / diagrams change the height after load

        def scroll_to_ratio(self, r):
            self._ratio = r
            self._apply()

        def _apply(self):
            self._pg.runJavaScript(
                f"window.scrollTo(0,(document.documentElement.scrollHeight-window.innerHeight)*{self._ratio:.5f});")


def web_allowed():
    """auto: only after the startup self-test passed; web: forced; text: never."""
    e = settings.get("engine")
    return HAVE_WEB and (e == "web" or (e == "auto" and settings.get("web_ok") == "1"))


def make_preview():
    if web_allowed():
        if not WebPreview.proven:
            settings.put("web_pending", True)  # if the process dies before the page loads, next start falls back
        return WebPreview()
    return Preview()


# ---- note page -----------------------------------------------------------------------------------
class NotePage(QWidget):
    state = pyqtSignal(bool)             # True while there are unsaved edits
    statsChanged = pyqtSignal(int, int)   # words, characters
    linkRequested = pyqtSignal(str)
    outlineChanged = pyqtSignal()
    historyRequested = pyqtSignal()
    deleteRequested = pyqtSignal()

    def __init__(self, vault, path, text):
        super().__init__()
        self.vault, self.path, self.mode = vault, Path(path), 1
        self._dirty = self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QFrame()
        bar.setObjectName("pagebar")
        bar.setFixedHeight(40)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 0, 10, 0)
        bl.setSpacing(2)
        self.crumb = QLabel()
        self.crumb.setObjectName("crumb")
        bl.addWidget(self.crumb, 1)
        hist = tool("history", "Version history")
        hist.clicked.connect(self.historyRequested)
        bl.addWidget(hist)
        trash = tool("trash", "Delete note")
        trash.clicked.connect(self.deleteRequested)
        bl.addWidget(trash)
        group = QButtonGroup(self)
        self.btns = []
        for i, (ic, tip) in enumerate((("edit", "Editor"), ("columns", "Split view"), ("eye", "Preview"))):
            b = tool(ic, tip + ("  (Ctrl E to cycle)" if i == 0 else ""), True)
            group.addButton(b, i)
            bl.addWidget(b)
            self.btns.append(b)
        group.idClicked.connect(self.set_mode)
        lay.addWidget(bar)

        self.editor, self.preview = Editor(settings.get("font_px")), make_preview()
        self.fade_ok = not self.preview.is_web  # opacity effects and WebEngine do not mix
        self.editor.note_path, self.editor.root = self.path, vault.root
        self.split = QSplitter()
        self.split.setHandleWidth(1)
        self.split.addWidget(self.editor)
        self.split.addWidget(self.preview)
        self.split.setSizes([1, 1])
        lay.addWidget(self.split, 1)

        self.save_t, self.view_t = QTimer(self), QTimer(self)
        for t, ms, fn in ((self.save_t, settings.get("autosave_ms"), self._save), (self.view_t, 140, self._refresh)):
            t.setSingleShot(True)
            t.setInterval(ms)
            t.timeout.connect(fn)

        self._loading = True
        self.editor.setPlainText(text)
        self._loading = False
        self.editor.textChanged.connect(self._edited)
        self.editor.linkClicked.connect(self.linkRequested)
        self.editor.imageSaved.connect(self._refresh)
        self.preview.linkClicked.connect(self.linkRequested)
        self.editor.verticalScrollBar().valueChanged.connect(self._sync)
        self.btns[1].setChecked(True)
        self.set_path(self.path)
        self._refresh()

    # ---- state ---------------------------------------------------------------------------
    def set_path(self, path):
        self.path = Path(path)
        self.editor.note_path = self.path
        try:
            parts = list(self.path.relative_to(self.vault.root).parts)
        except ValueError:
            parts = [self.path.name]
        parts[-1] = Path(parts[-1]).stem
        sep = f'<span style="color:{theme.BORDER}"> &nbsp;/&nbsp; </span>'
        head = sep.join(f'<span style="color:{theme.MUTED}">{p}</span>' for p in parts[:-1])
        self.crumb.setText((head + sep if head else "") + f'<span style="color:{theme.TEXT}">{parts[-1]}</span>')

    def set_names(self, names):
        self.editor.model.setStringList(sorted(names))

    def apply_settings(self):
        self.editor.apply_px(settings.get("font_px"))
        self.save_t.setInterval(settings.get("autosave_ms"))

    def text(self):
        return self.editor.toPlainText()

    def headings(self):
        return headings(self.text())

    def focus_editor(self):
        if self.mode != 2:
            self.editor.setFocus()

    def emit_stats(self):
        t = self.text()
        self.statsChanged.emit(len(t.split()), len(t))

    def reload(self, text):
        """Replace the content (external edit / restored version) keeping cursor and scroll."""
        tc = self.editor.textCursor()
        pos, sv = tc.position(), self.editor.verticalScrollBar().value()
        self._loading = True
        self.editor.setPlainText(text)
        self._loading = False
        tc = self.editor.textCursor()
        tc.setPosition(min(pos, len(text)))
        self.editor.setTextCursor(tc)
        self.editor.verticalScrollBar().setValue(sv)
        self._refresh()

    def restore(self, text):
        """Replace the content and mark it for saving (used by version history)."""
        self.reload(text)
        self._edited()

    def goto_line(self, n):
        if self.mode == 2:
            self.set_mode(1)
        blk = self.editor.document().findBlockByNumber(n)
        if blk.isValid():
            self.editor.setTextCursor(QTextCursor(blk))
            self.editor.centerCursor()
            self.editor.setFocus()

    def _edited(self):
        if self._loading:
            return
        self._dirty = True
        self.state.emit(True)
        self.save_t.start()
        self.view_t.start()

    def _refresh(self):
        self.emit_stats()
        self.outlineChanged.emit()
        if self.mode != 0:
            self.preview.show_md(self.text(), set(self.vault.names), self.path.parent, self.vault.root)
            self._sync(self.editor.verticalScrollBar().value())

    def _save(self):
        if not self._dirty:
            return
        self._dirty = False
        self.vault.save(self.path, self.text(), self._saved)

    def _saved(self, _res):
        if not self._dirty and not self.save_t.isActive():
            self.state.emit(False)

    def flush(self):
        if self._dirty:
            self.save_t.stop()
            self._save()

    def discard(self):
        self._dirty = False
        self.save_t.stop()

    @property
    def dirty(self):
        return self._dirty

    # ---- view modes ----------------------------------------------------------------------
    def set_mode(self, m, animate=True):
        self.mode = m
        self.btns[m].setChecked(True)
        if m != 0:
            self._refresh()
        w = max(self.split.width(), 2)
        target = [(w, 0), (w // 2, w - w // 2), (0, w)][m]
        old = getattr(self, "_sa", None)
        if old is not None:
            old.stop()
        cur = self.split.sizes()
        if not animate or sum(cur) == 0:
            self.split.setSizes(list(target))
        else:
            a = self._sa = QVariantAnimation(self)
            a.setDuration(220)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.setStartValue(0.0)
            a.setEndValue(1.0)
            a.valueChanged.connect(
                lambda t: self.split.setSizes([int(c + (g - c) * t) for c, g in zip(cur, target)]))
            a.start()
        if m == 0:
            self.editor.setFocus()

    def cycle_mode(self):
        self.set_mode((self.mode + 1) % 3)

    def _sync(self, v):
        sb = self.editor.verticalScrollBar()
        if self.mode == 1 and sb.maximum() > 0:
            self.preview.scroll_to_ratio(v / sb.maximum())
