import os
import re
import shutil
from pathlib import Path

from PyQt6.QtCore import QFile, QFileSystemWatcher, QObject, QThreadPool, QTimer, pyqtSignal

from . import history, index
from .aio import run_async
from .search import SearchIndex

BAD = re.compile(r'[\\/:*?"<>|]')


def _write_atomic(p, text):
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, p)
    return p.stat().st_mtime_ns


def _trash(p):
    r = QFile.moveToTrash(str(p))
    if not (r[0] if isinstance(r, tuple) else bool(r)):
        raise OSError(f"Could not move '{p.name}' to the trash")


class Vault(QObject):
    reloaded = pyqtSignal()    # files/folders added, removed or renamed
    indexed = pyqtSignal()     # links, tags or unresolved links changed
    external = pyqtSignal(object)  # paths whose content was changed outside Cairn

    def __init__(self, root):
        super().__init__()
        self._seq, self._once, self.snapshot_s = 0, False, 300
        self.wpool = QThreadPool(self)  # one writer: saves and file operations stay in order
        self.wpool.setMaxThreadCount(1)
        self.watch = QFileSystemWatcher(self)
        self.watch.directoryChanged.connect(self._poke)
        self.watch.fileChanged.connect(self._poke)
        self._tm = QTimer(self)
        self._tm.setSingleShot(True)
        self._tm.setInterval(400)
        self._tm.timeout.connect(self.refresh)
        self._wfiles = set()
        self.open(root)

    def open(self, root):
        self.root = Path(root)
        self._once = False
        self.dirs, self.cache = [], {}
        self.names, self.links, self.lower, self.tags, self.ghosts, self.gnames = {}, {}, {}, {}, {}, {}
        self.sindex = SearchIndex()
        self._wfiles.clear()
        old = self.watch.directories() + self.watch.files()
        if old:
            self.watch.removePaths(old)
        self.refresh()

    # ---- scanning ---------------------------------------------------------------------
    def refresh(self):
        self._seq += 1
        seq, root, cache = self._seq, self.root, dict(self.cache)

        def work():
            dirs, files = index.scan(root, cache)
            return seq, dirs, files, index.build(files), SearchIndex((p, p.stem, t) for p, (_, t) in files.items())

        run_async(work, self._loaded)

    def _loaded(self, res):
        if isinstance(res, Exception) or res[0] != self._seq:
            return
        _, dirs, files, idx, sindex = res
        old, merged, kept = self.cache, {}, []
        for p, e in files.items():
            o = old.get(p)
            if o and o[0] >= e[0] and o[1] != e[1]:  # in-memory text is newer than what the scan read
                merged[p] = o
                kept.append(p)
            else:
                merged[p] = e
        if kept:
            idx = index.build(merged)
            for p in kept:
                sindex.put(p, p.stem, merged[p][1])
        changed = [p for p in merged if p in old and old[p][1] != merged[p][1]]
        structure = (not self._once) or set(merged) != set(old) or set(dirs) != set(self.dirs)
        graph = idx.links != self.links or idx.tags != self.tags or idx.ghosts != self.ghosts
        self._once = True
        self.dirs, self.cache, self.sindex = dirs, merged, sindex
        self.names, self.links, self.lower, self.tags, self.ghosts, self.gnames = idx
        self._sync_watch()
        if structure:
            self.reloaded.emit()
        if structure or graph:
            self.indexed.emit()
        if changed:
            self.external.emit(changed)

    def _sync_watch(self):
        want = {str(self.root)} | {str(d) for d in self.dirs[:1500]}
        cur = set(self.watch.directories())
        if want - cur:
            self.watch.addPaths(sorted(want - cur))
        if cur - want:
            self.watch.removePaths(sorted(cur - want))
        have = set(self.watch.files())
        for f in self._wfiles:
            if str(f) not in have and f.exists():
                self.watch.addPath(str(f))

    def _poke(self, _path=""):
        self._tm.start()

    def watch_file(self, p):
        self._wfiles.add(p)
        if p.exists():
            self.watch.addPath(str(p))

    def unwatch_file(self, p):
        self._wfiles.discard(p)
        self.watch.removePath(str(p))

    # ---- reading / saving -----------------------------------------------------------------
    def text(self, p):
        e = self.cache.get(p)
        return e[1] if e else None

    def mtime(self, p):
        e = self.cache.get(p)
        return e[0] / 1e9 if e else 0.0

    def read(self, p, cb):
        run_async(lambda: p.read_text("utf-8", errors="replace"), cb)

    def search(self, q):
        return self.sindex.query(q)

    def update(self, p, text):
        self.cache[p] = (self.cache.get(p, (0,))[0], text)
        self.lower[p] = text.lower()
        self.sindex.put(p, p.stem, text)
        links, tags = index.targets(text, self.names, p), index.tags_of(text)
        g = index.unresolved(text, self.names)
        if links != self.links.get(p) or tags != self.tags.get(p) or set(g) != self.ghosts.get(p):
            self.links[p], self.tags[p], self.ghosts[p] = links, tags, set(g)
            self.gnames.update(g)
            self.indexed.emit()

    def save(self, p, text, cb=None):
        self.update(p, text)
        root, interval = self.root, self.snapshot_s

        def work():
            old = p.read_text("utf-8", errors="replace") if p.exists() else None
            try:
                history.record(root, p, old, interval)
            except (OSError, ValueError):
                pass
            return _write_atomic(p, text)

        def done(res):
            if isinstance(res, int) and p in self.cache:
                self.cache[p] = (res, self.cache[p][1])
            if cb:
                cb(res)

        run_async(work, done, self.wpool)

    # ---- file operations (all run on the writer thread, then rescan) --------------------------
    def _op(self, fn, cb):
        def done(res):
            if cb:
                cb(res)
            if not isinstance(res, Exception):
                self.refresh()

        run_async(fn, done, self.wpool)

    def new_note(self, folder, name=None, cb=None, content=""):
        def work():
            folder.mkdir(parents=True, exist_ok=True)
            if name:
                p = folder / (BAD.sub("-", name.strip()) + ".md")
            else:
                p, n = folder / "Untitled.md", 1
                while p.exists():
                    n += 1
                    p = folder / f"Untitled {n}.md"
            if not p.exists():
                p.write_text(content, "utf-8")
            return p

        self._op(work, cb)

    def new_folder(self, parent, name, cb=None):
        def work():
            p = parent / BAD.sub("-", name.strip())
            p.mkdir(parents=True, exist_ok=True)
            return p

        self._op(work, cb)

    def duplicate(self, src, cb=None):
        def work():
            n, new = 1, src.with_name(f"{src.stem} copy.md")
            while new.exists():
                n += 1
                new = src.with_name(f"{src.stem} copy {n}.md")
            shutil.copy2(src, new)
            return new

        self._op(work, cb)

    def rename(self, old, name, cb=None):
        """Rename a note or folder. Renaming a note rewrites [[links]] to it in other notes."""
        is_file = old.is_file()
        n = BAD.sub("-", name.strip())
        if is_file:
            n = n[:-3] if n.lower().endswith(".md") else n
        new = old.with_name(n + ".md" if is_file else n)
        key = old.stem.lower()
        affected = ([q for q, outs in self.links.items() if old in outs and q != old]
                    if is_file and self.names.get(key) == old else [])
        inside = [q for q in self.cache if old in q.parents]
        root = self.root

        def work():
            if new.exists():
                raise FileExistsError(f"'{new.name}' already exists")
            old.rename(new)
            rewritten = []
            if is_file:
                for q in affected + [new]:
                    t = q.read_text("utf-8", errors="replace")
                    t2 = index.rewrite_links(t, key, new.stem)
                    if t2 != t:
                        _write_atomic(q, t2)
                        rewritten.append(q)
            for q in [old] if is_file else inside:
                try:
                    history.move(root, q, new if is_file else new / q.relative_to(old))
                except (OSError, ValueError):
                    pass
            return old, new, rewritten

        self._op(work, cb)

    def move(self, src, dest_dir, cb=None):
        new = dest_dir / src.name
        inside = [q for q in self.cache if src in q.parents]
        root = self.root

        def work():
            if new.exists():
                raise FileExistsError(f"'{new.name}' already exists in that folder")
            if dest_dir == src or src in dest_dir.parents:
                raise ValueError("A folder cannot be moved into itself")
            shutil.move(str(src), str(new))
            for q in [src] if src.is_file() or not new.is_dir() else inside:
                try:
                    history.move(root, q, new if q == src else new / q.relative_to(src))
                except (OSError, ValueError):
                    pass
            return src, new, []

        self._op(work, cb)

    def delete(self, paths, cb=None, trash=True):
        paths = list(paths)
        inside = [q for p in paths for q in self.cache if p == q or p in q.parents]
        root = self.root

        def work():
            for p in paths:
                if trash:
                    _trash(p)
                elif p.is_dir():
                    shutil.rmtree(p)
                else:
                    p.unlink()
            for q in inside:
                try:
                    history.purge(root, q)
                except (OSError, ValueError):
                    pass
            return paths

        self._op(work, cb)
