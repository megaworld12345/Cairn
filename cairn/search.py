"""Full-text search: SQLite FTS5 with a substring fallback (no Qt)."""
import re
import sqlite3

MARK_A, MARK_B = "\x01", "\x02"


class SearchIndex:
    def __init__(self, docs=()):
        """docs: iterable of (path, title, text). Safe to build in a worker and use from the GUI thread."""
        self.rows = {}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        try:
            self.db.execute("CREATE VIRTUAL TABLE d USING fts5(path UNINDEXED, title, body, "
                            "tokenize='unicode61 remove_diacritics 2')")
            self.fts = True
        except sqlite3.OperationalError:
            self.fts = False
        docs = list(docs)
        if self.fts:
            self.db.executemany("INSERT INTO d(path, title, body) VALUES (?,?,?)", [(str(p), t, b) for p, t, b in docs])
            self.db.commit()
        else:
            self.rows = {str(p): (t, b) for p, t, b in docs}

    def put(self, path, title, text):
        path = str(path)
        if self.fts:
            self.db.execute("DELETE FROM d WHERE path = ?", (path,))
            self.db.execute("INSERT INTO d(path, title, body) VALUES (?,?,?)", (path, title, text))
        else:
            self.rows[path] = (title, text)

    def remove(self, path):
        if self.fts:
            self.db.execute("DELETE FROM d WHERE path = ?", (str(path),))
        else:
            self.rows.pop(str(path), None)

    def query(self, q, limit=40):
        """-> [(path, title, snippet)] with MARK_A/MARK_B around matches."""
        words = re.findall(r"\w+", q, re.U)
        if not words:
            return []
        if self.fts:
            expr = " ".join(f'"{w}"*' for w in words)
            try:
                return self.db.execute(
                    "SELECT path, title, snippet(d, 2, ?, ?, '…', 14) FROM d WHERE d MATCH ? "
                    "ORDER BY bm25(d, 0.0, 6.0, 1.0) LIMIT ?", (MARK_A, MARK_B, expr, limit)).fetchall()
            except sqlite3.OperationalError:
                return []
        out = []
        for path, (title, body) in self.rows.items():
            low = body.lower()
            idx = [low.find(w.lower()) for w in words]
            if all(i >= 0 for i in idx) or all(w.lower() in title.lower() for w in words):
                i = max(0, min(i for i in idx if i >= 0) - 30) if any(i >= 0 for i in idx) else 0
                snip = body[i:i + 110].replace("\n", " ")
                for w in words:
                    snip = re.sub(f"({re.escape(w)})", MARK_A + r"\1" + MARK_B, snip, flags=re.I)
                out.append((path, title, snip))
        return out[:limit]
