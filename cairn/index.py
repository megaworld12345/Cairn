"""Pure-Python vault scanning, link/tag indexing and text helpers (no Qt)."""
import os
import re
from collections import namedtuple
from pathlib import Path

WIKI = re.compile(r"\[\[([^\[\]\n|#]+)(?:#[^\[\]\n|]*)?(?:\|([^\[\]\n]*))?\]\]")
TAG = re.compile(r"(?<![\w&#/(`])#([A-Za-z][\w/-]*)")
FENCE = re.compile(r"(^[ \t]*```.*?^[ \t]*```)", re.S | re.M)
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
Index = namedtuple("Index", "names links lower tags ghosts gnames")


def norm(name):
    n = name.strip().replace("\\", "/").rsplit("/", 1)[-1].lower()
    return n[:-3] if n.endswith(".md") else n


def outside_fences(text, fn):
    """Apply fn to every part of text that is not inside a ``` fence."""
    parts = FENCE.split(text)
    parts[::2] = [fn(p) for p in parts[::2]]
    return "".join(parts)


CODE_SPAN = re.compile(r"`+[^`\n]*`+")
MATH = re.compile(
    r"\$\$.+?\$\$|\\\[.+?\\\]|\\begin\{(\w+\*?)\}.+?\\end\{\1\}"
    r"|(?<![\\$\w])\$(?!\s)[^$\n]+?(?<!\s)\$(?![\d$])", re.S)


def mask(text):
    """Hide code fences, inline code and math so regex rewrites cannot touch them."""
    saved = []

    def keep(m):
        saved.append(m.group(0))
        return f"\ue000{len(saved) - 1}\ue001"

    for rx in (FENCE, CODE_SPAN, MATH):
        text = rx.sub(keep, text)
    return text, saved


def unmask(text, saved):
    return re.sub("\ue000(\\d+)\ue001", lambda m: saved[int(m.group(1))], text)


# ---- scanning ----------------------------------------------------------------------
def scan(root, cache):
    """Walk the vault. Re-reads only files whose mtime changed."""
    dirs, files, stack = [], {}, [str(root)]
    while stack:
        try:
            entries = list(os.scandir(stack.pop()))
        except OSError:
            continue
        for e in entries:
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    dirs.append(Path(e.path))
                    stack.append(e.path)
                elif e.name.lower().endswith(".md"):
                    p, m = Path(e.path), e.stat().st_mtime_ns
                    old = cache.get(p)
                    files[p] = old if old and old[0] == m else (m, p.read_text("utf-8", errors="replace"))
            except OSError:
                continue
    return dirs, files


# ---- frontmatter / tags / headings ----------------------------------------------------
def _props(lines):
    props, key = {}, None
    for ln in lines:
        m = re.match(r"^([\w-]+):\s*(.*)$", ln)
        if m:
            key, v = m.group(1), m.group(2).strip()
            if v.startswith("[") and v.endswith("]"):
                props[key] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
            else:
                props[key] = v.strip("'\"") if v else []
        elif key is not None and isinstance(props.get(key), list) and re.match(r"^\s*-\s+", ln):
            props[key].append(re.sub(r"^\s*-\s+", "", ln).strip().strip("'\""))
    return props


def split_frontmatter(text):
    """-> (props, body, number_of_lines_removed)."""
    if not text.startswith("---"):
        return {}, text, 0
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}, text, 0
    for i in range(1, min(len(lines), 200)):
        if lines[i].strip() in ("---", "..."):
            return _props(lines[1:i]), "\n".join(lines[i + 1:]), i + 1
    return {}, text, 0


def tags_of(text):
    props, body, _ = split_frontmatter(text)
    out = set()
    fm = props.get("tags", props.get("tag", []))
    if isinstance(fm, str):
        fm = re.split(r"[,\s]+", fm)
    out.update(t.lstrip("#").lower() for t in fm if t.strip("# "))

    def scan_part(part):
        for line in part.split("\n"):
            for m in TAG.finditer(re.sub(r"`[^`]*`", "", line)):
                out.add(m.group(1).lower())
        return part

    outside_fences(body, scan_part)
    return out


def headings(text):
    """-> [(level, title, line_index_in_original_text)] skipping code fences and frontmatter."""
    _, body, off = split_frontmatter(text)
    res, in_code = [], False
    for i, line in enumerate(body.split("\n")):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        elif not in_code:
            m = HEADING.match(line)
            if m:
                res.append((len(m.group(1)), m.group(2), i + off))
    return res


# ---- links ----------------------------------------------------------------------------
def targets(text, names, me=None):
    out = set()
    for m in WIKI.finditer(text):
        q = names.get(norm(m.group(1)))
        if q and q != me:
            out.add(q)
    return out


def unresolved(text, names):
    """-> {key: display name} for [[links]] that point to notes that do not exist."""
    out = {}
    for m in WIKI.finditer(text):
        k = norm(m.group(1))
        if k and k not in names:
            out.setdefault(k, Path(m.group(1).strip().replace("\\", "/")).name)
    return out


def build(files):
    names = {}
    for p in sorted(files):
        names.setdefault(p.stem.lower(), p)
    links, lower, tags, ghosts, gnames = {}, {}, {}, {}, {}
    for p, (_, t) in files.items():
        links[p] = targets(t, names, p)
        lower[p] = t.lower()
        tags[p] = tags_of(t)
        g = unresolved(t, names)
        ghosts[p] = set(g)
        gnames.update(g)
    return Index(names, links, lower, tags, ghosts, gnames)


def _line_around(text, start, end, width=110):
    ls = text.rfind("\n", 0, start) + 1
    le = text.find("\n", end)
    le = len(text) if le < 0 else le
    line = re.sub(r"^\s*(?:[-*+>]|\d+\.|#{1,6})\s+", "", text[ls:le]).strip()
    pos = max(0, start - ls - (len(text[ls:le]) - len(text[ls:le].lstrip())))
    if len(line) > width:
        a = max(0, pos - 40)
        line = ("…" if a else "") + line[a:a + width] + "…"
    return line


def link_context(text, key):
    """Line containing the first [[link]] to the note with normalised name `key`."""
    for m in WIKI.finditer(text):
        if norm(m.group(1)) == key:
            return _line_around(text, m.start(), m.end())
    return ""


def mention_context(text, title):
    """Line containing an unlinked mention of `title` (whole word, case-insensitive), or ''."""
    m = re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", text, re.I)
    return _line_around(text, m.start(), m.end()) if m else ""


def rewrite_links(text, old_key, new_name):
    """Point every [[old]] link (keeping folder prefix, #heading and |alias) at new_name."""
    def fix(m):
        full, target = m.group(0), m.group(1)
        if norm(target) != old_key:
            return full
        head = target.strip().replace("\\", "/").rpartition("/")[0]
        return full[:2] + (head + "/" if head else "") + new_name + full[2 + len(target):]

    return outside_fences(text, lambda part: WIKI.sub(fix, part))


# ---- fuzzy matching ---------------------------------------------------------------------
def fuzzy(query, text):
    """Subsequence match score (higher is better) or None."""
    q, t = query.lower().strip(), text.lower()
    if not q:
        return 0
    score, pos, prev = 0, 0, -2
    for ch in q:
        i = t.find(ch, pos)
        if i < 0:
            return None
        score += 5 if i == prev + 1 else 1
        if i == 0 or t[i - 1] in " -_/.":
            score += 8
        prev, pos = i, i + 1
    if t.startswith(q):
        score += 60
    elif q in t:
        score += 30
    return score - len(t) * 0.05
