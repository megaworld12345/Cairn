"""Per-note version snapshots and date grouping (no Qt)."""
import difflib
import hashlib
import shutil
import time
from datetime import datetime
from pathlib import Path

KEEP = 60


def _dir(root, path):
    rel = Path(path).relative_to(root).as_posix().lower()
    return Path(root) / ".cairn" / "history" / hashlib.sha1(rel.encode()).hexdigest()[:16]


def versions(root, path):
    """-> [(timestamp_seconds, file)] newest first."""
    d = _dir(root, path)
    out = []
    for f in d.glob("*.md") if d.exists() else []:
        try:
            out.append((int(f.stem) / 1000.0, f))
        except ValueError:
            pass
    return sorted(out, reverse=True)


def record(root, path, old_text, interval=300, now=None):
    """Save `old_text` (the content about to be overwritten) as a version, at most once per `interval` seconds."""
    if not old_text or not old_text.strip():
        return None
    now = time.time() if now is None else now
    vs = versions(root, path)
    if vs and (now - vs[0][0] < interval or vs[0][1].read_text("utf-8", errors="replace") == old_text):
        return None
    d = _dir(root, path)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{int(now * 1000)}.md"
    f.write_text(old_text, "utf-8")
    for _, extra in vs[KEEP - 1:]:
        extra.unlink(missing_ok=True)
    return f


def read(f):
    return Path(f).read_text("utf-8", errors="replace")


def delete_version(f):
    Path(f).unlink(missing_ok=True)


def purge(root, path):
    shutil.rmtree(_dir(root, path), ignore_errors=True)


def move(root, old, new):
    """Keep a note's history when it is renamed or moved."""
    a, b = _dir(root, old), _dir(root, new)
    if a.exists() and not b.exists():
        b.parent.mkdir(parents=True, exist_ok=True)
        a.rename(b)


def diff(old, new, context=3):
    """-> [(kind, text)] kind in '+', '-', ' ', '@' (unified diff of old -> new)."""
    out = []
    for ln in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=context):
        if ln.startswith(("---", "+++")):
            continue
        out.append(("@" if ln.startswith("@@") else ln[0], ln if ln.startswith("@@") else ln[1:]))
    return out


def group_label(ts, now=None):
    now = datetime.fromtimestamp(now) if now is not None else datetime.now()
    d = (now.date() - datetime.fromtimestamp(ts).date()).days
    if d <= 0:
        return "Today"
    if d == 1:
        return "Yesterday"
    if d <= 7:
        return "Previous 7 days"
    if d <= 30:
        return "Previous 30 days"
    return datetime.fromtimestamp(ts).strftime("%B %Y")


def ago(ts, now=None):
    now = time.time() if now is None else now
    s = max(0, now - ts)
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{int(s // 60)} min ago"
    if s < 86400:
        return f"{int(s // 3600)} h ago"
    if s < 7 * 86400:
        return f"{int(s // 86400)} d ago"
    return datetime.fromtimestamp(ts).strftime("%b %d, %Y")
