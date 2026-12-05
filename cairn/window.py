import json
import time
from datetime import date
from pathlib import Path

from PyQt6.QtCore import QThreadPool, QUrl
from PyQt6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMessageBox,
                             QSizePolicy, QStackedWidget, QWidget)

from . import GITHUB_URL, settings, theme
from .commandbar import CommandBar
from .editor import NotePage
from .explorer import Inspector, Sidebar
from .graph import GraphView
from .historydlg import VersionDialog
from .index import norm
from .seed import ensure_vault
from .settingsdlg import SettingsDialog
from .textlogic import SNIPPETS, fill_template
from .vault import Vault
from .widgets import EmptyState, Ribbon, Tabs, animate_width, fade, tool

SIDE_W, INSP_W = 280, 260


class MainWindow(QMainWindow):
    def __init__(self, root=None):
        super().__init__()
        self.cfg = settings.cfg()
        root = Path(root or self.cfg.value("vault", "") or Path.home() / "Cairn Vault")
        ensure_vault(root)
        self.graph, self.last_note, self.view = None, None, "files"
        self.open_flags = {"side": True, "insp": False}
        self._restore = self._load_session()
        self.setWindowTitle("Cairn")
        self.setWindowIcon(QIcon(theme.logo_pixmap(64)))
        self.resize(1360, 840)
        self.setMinimumSize(960, 580)
        geo = self.cfg.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)

        self.vault = Vault(root)
        self.vault.snapshot_s = settings.get("snapshot_s")
        self.ribbon, self.side, self.insp = Ribbon(), Sidebar(), Inspector()
        for panel, w in ((self.side, SIDE_W), (self.insp, 0)):
            panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            panel.setFixedWidth(w)
        self.tabs, self.empty = Tabs(), EmptyState()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.tabs)
        body = QWidget()
        body.setObjectName("root")
        row = QHBoxLayout(body)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        for w, s in ((self.ribbon, 0), (self.side, 0), (self.stack, 1), (self.insp, 0)):
            row.addWidget(w, s)
        self.setCentralWidget(body)
        self.cmd = CommandBar(body)
        self.ribbon.set_view("files")

        corner = QWidget()
        cl = QHBoxLayout(corner)
        cl.setContentsMargins(4, 4, 8, 0)
        cl.setSpacing(0)
        self.b_new, self.b_insp = tool("plus", "New note  (Ctrl N)"), tool("panel-right", "Backlinks & outline  (Ctrl J)")
        cl.addWidget(self.b_new)
        cl.addWidget(self.b_insp)
        self.tabs.setCornerWidget(corner)

        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.st_state, self.st_words, self.st_notes = QLabel(), QLabel(), QLabel()
        sb.addWidget(self.st_state)
        sb.addPermanentWidget(self.st_words)
        sb.addPermanentWidget(self.st_notes)
        self._set_state(False)

        v = self.vault
        v.reloaded.connect(self._reloaded)
        v.indexed.connect(self._indexed)
        v.external.connect(self._external)
        self.ribbon.viewClicked.connect(self._on_view)
        self.ribbon.action.connect(self._ribbon_action)
        self.side.openRequested.connect(self.open_note)
        self.side.action.connect(self._action)
        self.side.moveRequested.connect(self._move_to)
        self.side.vaultRequested.connect(self.pick_vault)
        self.side.b_note.clicked.connect(lambda: self.new_note())
        self.side.b_dir.clicked.connect(lambda: self._action("new_folder", self._cur_dir()))
        self.insp.openRequested.connect(self.open_note)
        self.insp.gotoRequested.connect(self._goto)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.b_new.clicked.connect(lambda: self.new_note())
        self.b_insp.clicked.connect(self.toggle_inspector)

        for seq, fn in (
            ("Ctrl+N", self.new_note), ("Ctrl+K", self.focus_search), ("Ctrl+G", self.open_graph),
            ("Ctrl+\\", self.toggle_sidebar), ("Ctrl+J", self.toggle_inspector), ("Ctrl+O", self.pick_vault),
            ("Ctrl+P", self.open_palette), ("Ctrl+D", self.daily_note), ("Ctrl+,", self.settings_dialog),
            ("Ctrl+Shift+H", self.history_current),
            ("Ctrl+W", lambda: self.close_tab(self.tabs.currentIndex())), ("Ctrl+E", self._cycle),
            ("Ctrl+S", self._flush_all), ("Ctrl+Tab", lambda: self._step(1)), ("Ctrl+Shift+Tab", lambda: self._step(-1)),
        ):
            QShortcut(QKeySequence(seq), self).activated.connect(fn)

    # ---- helpers ----------------------------------------------------------------------------------
    def pages(self):
        return [w for w in (self.tabs.widget(i) for i in range(self.tabs.count())) if isinstance(w, NotePage)]

    def page_for(self, path):
        return next((p for p in self.pages() if p.path == path), None)

    def current_page(self):
        w = self.tabs.currentWidget()
        return w if isinstance(w, NotePage) else None

    def _cur_dir(self):
        p = self.current_page()
        return p.path.parent if p else self.vault.root

    def _set_state(self, saving):
        c, t = (theme.MUTED, "Saving…") if saving else (theme.GREEN, "Saved")
        self.st_state.setText(f'<span style="color:{c}">●</span>&nbsp; {t}')

    def _err(self, e):
        QMessageBox.warning(self, "Cairn", str(e))

    def _ok(self, fn):
        return lambda r: self._err(r) if isinstance(r, Exception) else fn(r)

    def _step(self, d):
        n = self.tabs.count()
        if n:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + d) % n)

    def _cycle(self):
        p = self.current_page()
        if p:
            p.cycle_mode()

    def _flush_all(self):
        for p in self.pages():
            p.flush()

    # ---- session -----------------------------------------------------------------------------------
    def _load_session(self):
        try:
            return json.loads(self.cfg.value("tabs", "[]")), int(self.cfg.value("active", 0))
        except (ValueError, TypeError):
            return [], 0

    def closeEvent(self, e):
        tabs = ["graph" if w is self.graph else str(w.path) for w in (self.tabs.widget(i) for i in range(self.tabs.count()))]
        self.cfg.setValue("tabs", json.dumps(tabs))
        self.cfg.setValue("active", self.tabs.currentIndex())
        self.cfg.setValue("vault", str(self.vault.root))
        self.cfg.setValue("geometry", self.saveGeometry())
        self._flush_all()
        settings.put("web_pending", False)  # clean exit
        self.vault.wpool.waitForDone(3000)
        QThreadPool.globalInstance().waitForDone(1000)
        super().closeEvent(e)

    # ---- vault events ------------------------------------------------------------------------------
    def _reloaded(self):
        v = self.vault
        self.side.rebuild(v)
        names = [p.stem for p in v.cache]
        for p in self.pages():
            p.set_names(names)
        self.st_notes.setText(f"{len(v.cache)} notes")
        if self._restore is not None:
            saved, active = self._restore
            self._restore = None
            for t in saved:
                if t == "graph":
                    self.open_graph()
                elif Path(t) in v.cache:
                    self.open_note(Path(t))
            if saved and 0 <= active < self.tabs.count():
                self.tabs.setCurrentIndex(active)
            elif not self.tabs.count() and (v.root / "Welcome.md") in v.cache:
                self.open_note(v.root / "Welcome.md")
        p = self.current_page()
        if p:
            self.side.select(p.path)

    def _indexed(self):
        self.side.index_changed()
        p = self.current_page()
        if p:
            self.insp.show_for(self.vault, p.path)
        elif self.graph is not None and self.tabs.currentWidget() is self.graph:
            self.graph.sync(self.vault, self.last_note)

    def _external(self, paths):
        for q in paths:
            pg = self.page_for(q)
            if pg is not None and not pg.dirty and pg.text() != self.vault.text(q):
                pg.reload(self.vault.text(q))

    # ---- tabs ----------------------------------------------------------------------------------------
    def open_note(self, path):
        path = Path(path)
        pg = self.page_for(path)
        if pg:
            self.tabs.setCurrentWidget(pg)
            return
        text = self.vault.text(path)
        if text is None:
            self.vault.read(path, self._ok(lambda t: self._add_note(path, t)))
        else:
            self._add_note(path, text)

    def _add_note(self, path, text):
        if self.page_for(path):
            return self.open_note(path)
        page = NotePage(self.vault, path, text)
        page.set_names([p.stem for p in self.vault.cache])
        page.linkRequested.connect(self.follow)
        page.state.connect(self._set_state)
        page.statsChanged.connect(lambda w, c, pg=page: self._stats(pg, w, c))
        page.outlineChanged.connect(lambda pg=page: self._outline(pg))
        page.historyRequested.connect(lambda pg=page: self.open_history(pg.path))
        page.deleteRequested.connect(lambda pg=page: self._delete([pg.path]))
        self.vault.watch_file(path)
        i = self.tabs.addTab(page, path.stem)
        self.tabs.setTabToolTip(i, str(path))
        self.stack.setCurrentIndex(1)
        self.tabs.setCurrentIndex(i)

    def open_graph(self):
        if self.graph is None:
            self.graph = GraphView()
            self.graph.openRequested.connect(self.open_note)
            self.graph.ghostRequested.connect(self.follow)
            self.tabs.addTab(self.graph, theme.icon("graph"), "Graph view")
        self.stack.setCurrentIndex(1)
        self.tabs.setCurrentWidget(self.graph)

    def close_tab(self, i):
        w = self.tabs.widget(i)
        if w is None:
            return
        if isinstance(w, NotePage):
            w.flush()
            self.vault.unwatch_file(w.path)
        elif w is self.graph:
            self.graph = None
        self.tabs.removeTab(i)
        w.deleteLater()

    def _stats(self, page, words, chars):
        if self.tabs.currentWidget() is page:
            self.st_words.setText(f"{words:,} words  ·  {chars:,} chars")

    def _outline(self, page):
        if self.tabs.currentWidget() is page:
            self.insp.set_outline(page.headings())

    def _goto(self, line):
        p = self.current_page()
        if p:
            p.goto_line(line)

    def _tab_changed(self, i):
        w = self.tabs.widget(i)
        if w is None:
            self.stack.setCurrentIndex(0)
            self.insp.show_for(None, None)
            self.insp.set_outline([])
            self.side.select(None)
            self.st_words.setText("")
            self.setWindowTitle("Cairn")
            return
        if getattr(w, "fade_ok", True):
            fade(w)
        if isinstance(w, NotePage):
            self.last_note = w.path
            settings.touch_recent(w.path, time.time())
            self.side.select(w.path)
            self.insp.show_for(self.vault, w.path)
            self.insp.set_outline(w.headings())
            w.emit_stats()
            w.focus_editor()
            self.setWindowTitle(f"{w.path.stem} — Cairn")
        else:
            self.st_words.setText("")
            self.insp.set_outline([])
            self.setWindowTitle("Graph view — Cairn")
            self.graph.sync(self.vault, self.last_note)

    # ---- navigation ---------------------------------------------------------------------------------------
    def follow(self, name):
        p = self.vault.names.get(norm(name))
        if p:
            self.open_note(p)
        else:
            self.vault.new_note(self.vault.root, name, self._ok(self.open_note))

    def new_note(self, folder=None):
        self.vault.new_note(folder or self._cur_dir(), None, self._ok(self.open_note))

    def daily_note(self):
        v, name = self.vault, date.today().isoformat()
        folder = v.root / settings.get("daily_folder")
        p = folder / f"{name}.md"
        if p in v.cache or p.exists():
            return self.open_note(p)
        tpl = v.root / settings.get("template_folder") / "Daily.md"
        text = fill_template(v.text(tpl), name) if tpl in v.cache else f"# {name}\n\n"
        v.new_note(folder, name, self._ok(self.open_note), text)

    def focus_search(self):
        if not self.open_flags["side"]:
            self.toggle_sidebar()
        self.side.focus_search()

    def _on_view(self, key):
        if key == self.view and self.open_flags["side"]:
            self.toggle_sidebar()
            return
        self.view = key
        self.side.set_view(key)
        self.ribbon.set_view(key)
        if not self.open_flags["side"]:
            self.toggle_sidebar()

    def open_github(self):
        QDesktopServices.openUrl(QUrl(GITHUB_URL))

    def _ribbon_action(self, key):
        {"graph": self.open_graph, "daily": self.daily_note, "github": self.open_github,
         "settings": self.settings_dialog}[key]()

    def toggle_sidebar(self):
        self.open_flags["side"] = not self.open_flags["side"]
        animate_width(self.side, SIDE_W if self.open_flags["side"] else 0)
        self.ribbon.set_view(self.view if self.open_flags["side"] else None)

    def toggle_inspector(self):
        self.open_flags["insp"] = not self.open_flags["insp"]
        animate_width(self.insp, INSP_W if self.open_flags["insp"] else 0)

    def pick_vault(self):
        d = QFileDialog.getExistingDirectory(self, "Open vault folder", str(self.vault.root))
        if not d:
            return
        for i in reversed(range(self.tabs.count())):
            self.close_tab(i)
        self.side.edit.clear()
        self.side._items = {}
        self._restore = ([], 0)
        self.vault.open(Path(d))

    # ---- command palette -----------------------------------------------------------------------------------
    def open_palette(self):
        v, pg = self.vault, self.current_page()
        cmds = [
            ("New note", "Ctrl N", self.new_note), ("Open daily note", "Ctrl D", self.daily_note),
            ("Open graph view", "Ctrl G", self.open_graph), ("Search all notes", "Ctrl K", self.focus_search),
            ("Show files", "", lambda: self._on_view("files")), ("Show tags", "", lambda: self._on_view("tags")),
            ("Show history (recent notes)", "", lambda: self._on_view("history")),
            ("Toggle sidebar", "Ctrl \\", self.toggle_sidebar), ("Toggle backlinks & outline", "Ctrl J", self.toggle_inspector),
            ("Switch vault…", "Ctrl O", self.pick_vault), ("Settings", "Ctrl ,", self.settings_dialog),
            ("Open Cairn on GitHub", "", self.open_github),
        ]
        if pg:
            cmds += [
                ("Version history of this note", "Ctrl Shift H", self.history_current),
                ("Cycle editor / split / preview", "Ctrl E", self._cycle),
                ("Rename this note…", "", lambda p=pg.path: self._action("rename", p)),
                ("Duplicate this note", "", lambda p=pg.path: self._action("duplicate", p)),
                ("Move this note…", "", lambda p=pg.path: self._action("move", p)),
                ("Delete this note", "", lambda p=pg.path: self._action("delete", [p])),
            ]
            for label, snip in SNIPPETS:
                cmds.append((label, "insert", lambda s=snip: self._snippet(s)))
        tdir = v.root / settings.get("template_folder")
        for t in sorted((q for q in v.cache if q.parent == tdir), key=lambda q: q.stem.lower()):
            if pg:
                cmds.append((f"Insert template: {t.stem}", "template", lambda q=t: self._insert_template(q)))
            cmds.append((f"New note from template: {t.stem}", "template", lambda q=t: self._from_template(q)))
        entries = [(t, h, fn, "cmd") for t, h, fn in cmds]
        rec = settings.recent()
        notes = sorted(v.cache, key=lambda q: max(v.mtime(q), rec.get(str(q), 0.0)), reverse=True)
        for q in notes:
            try:
                hint = q.parent.relative_to(v.root).as_posix()
            except ValueError:
                hint = ""
            entries.append((q.stem, "" if hint == "." else hint, lambda p=q: self.open_note(p), "note"))
        self.cmd.open(entries)

    def _snippet(self, text):
        pg = self.current_page()
        if pg:
            if pg.mode == 2:
                pg.set_mode(1)
            pg.editor.insert_snippet(text)

    def _insert_template(self, tpl):
        pg = self.current_page()
        if pg and self.vault.text(tpl) is not None:
            pg.editor.insertPlainText(fill_template(self.vault.text(tpl), pg.path.stem))

    def _from_template(self, tpl):
        name, ok = QInputDialog.getText(self, "New note from template", "Note name", text=date.today().isoformat())
        if ok and name.strip():
            self.vault.new_note(self._cur_dir(), name.strip(), self._ok(self.open_note),
                                fill_template(self.vault.text(tpl) or "", name.strip()))

    # ---- settings / history ---------------------------------------------------------------------------------
    def settings_dialog(self):
        before = (settings.get("theme"), settings.get("engine"))
        if not SettingsDialog(self).exec():
            return
        self.vault.snapshot_s = settings.get("snapshot_s")
        for p in self.pages():
            p.apply_settings()
        if before != (settings.get("theme"), settings.get("engine")):
            QMessageBox.information(self, "Cairn", "Restart Cairn to apply the new theme / preview engine.")

    def history_current(self):
        p = self.current_page()
        if p:
            self.open_history(p.path)

    def open_history(self, path):
        pg = self.page_for(path)
        if pg:
            pg.flush()
            text = pg.text()
        else:
            text = self.vault.text(path) or ""

        def restore(old):
            cur = self.page_for(path)
            if cur:
                cur.restore(old)
            else:
                self.vault.save(path, old)

        VersionDialog(self, self.vault.root, path, text, restore).exec()

    # ---- file actions ------------------------------------------------------------------------------------------
    def _action(self, act, payload):
        v = self.vault
        if act == "delete":
            return self._delete(payload if isinstance(payload, list) else [payload])
        path = Path(payload)
        if act == "new_note":
            self.new_note(path)
        elif act == "new_folder":
            name, ok = QInputDialog.getText(self, "New folder", "Folder name", text="New folder")
            if ok and name.strip():
                v.new_folder(path, name, self._ok(lambda p: None))
        elif act == "rename":
            cur = path.stem if path.is_file() else path.name
            name, ok = QInputDialog.getText(self, "Rename", "New name", text=cur)
            if ok and name.strip() and name.strip() != cur:
                self._flush_all()
                v.rename(path, name, self._ok(self._renamed))
        elif act == "duplicate":
            v.duplicate(path, self._ok(self.open_note))
        elif act == "move":
            labels = ["/  (vault root)"] + [d.relative_to(v.root).as_posix() for d in sorted(v.dirs)]
            dirs = [v.root] + sorted(v.dirs)
            label, ok = QInputDialog.getItem(self, "Move", f"Move “{path.name}” to", labels, 0, False)
            if ok:
                self._move_to(path, dirs[labels.index(label)])
        elif act == "history":
            self.open_history(path)
        elif act == "reveal":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path if path.is_dir() else path.parent)))

    def _move_to(self, src, dest):
        self._flush_all()
        self.vault.move(Path(src), Path(dest), self._ok(self._renamed))

    def _delete(self, paths):
        paths = [Path(p) for p in paths]
        if not paths:
            return
        trash = settings.get("trash")
        if len(paths) > 1:
            what = f"{len(paths)} items"
        elif paths[0].is_dir():
            what = f"the folder “{paths[0].name}” and everything in it"
        else:
            what = f"“{paths[0].stem}”"
        text = f"Move {what} to the trash?" if trash else f"Permanently delete {what}? This cannot be undone."
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, "Delete", text, yes | no, no) != yes:
            return
        for i in reversed(range(self.tabs.count())):
            w = self.tabs.widget(i)
            if isinstance(w, NotePage) and any(w.path == p or p in w.path.parents for p in paths):
                w.discard()
                self.close_tab(i)
        self._do_delete(paths, trash)

    def _do_delete(self, paths, trash):
        def done(res):
            if not isinstance(res, Exception):
                self.statusBar().showMessage(f"Deleted {len(paths)} item{'s' if len(paths) > 1 else ''}", 4000)
                return
            yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
            if trash and QMessageBox.question(self, "Delete", f"Could not move to the trash:\n{res}\n\n"
                                              "Delete permanently instead?", yes | no, no) == yes:
                self._do_delete(paths, False)
            elif not trash:
                self._err(res)

        self.vault.delete(paths, done, trash)

    def _renamed(self, res):
        old, new, rewritten = res
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if isinstance(w, NotePage) and (w.path == old or old in w.path.parents):
                self.vault.unwatch_file(w.path)
                w.set_path(new.joinpath(w.path.relative_to(old)))
                self.vault.watch_file(w.path)
                self.tabs.setTabText(i, w.path.stem)
                self.tabs.setTabToolTip(i, str(w.path))
        for q in rewritten:  # notes whose [[links]] were updated on disk
            pg = self.page_for(q)
            if pg is not None and not pg.dirty:
                self.vault.read(q, self._ok(lambda t, pg=pg: pg.reload(t) if not pg.dirty else None))
