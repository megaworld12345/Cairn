"""Markdown -> HTML (no Qt). Math ($..$, $$..$$, matrices), callouts, mermaid, task lists, footnotes, tables."""
import html
import os
import re
from pathlib import Path
from urllib.parse import quote, unquote

import markdown

from .colors import DARK
from .index import WIKI, TAG, mask, norm, outside_fences, split_frontmatter, unmask

try:
    import pymdownx.superfences as _sf
    RICH = True
except ImportError:  # still works, without math/mermaid/etc.
    RICH = False

IMG_EXT = r"png|jpe?g|gif|webp|svg|bmp"
EMBED = re.compile(rf"!\[\[([^\]|\n]+?\.(?:{IMG_EXT}))(?:\|(\d+))?\]\]", re.I)
CALLOUT = re.compile(r"^>\s*\[!(\w+)\][+-]?[ \t]*(.*)$")
IMG_TAG = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")', re.I)


def _extensions(P):
    base = ["tables", "footnotes", "def_list", "abbr", "attr_list", "md_in_html", "sane_lists", "nl2br",
            "admonition", "toc"]
    if not RICH:
        return base + ["fenced_code"], {}
    exts = base + [
        "pymdownx.arithmatex", "pymdownx.superfences", "pymdownx.highlight", "pymdownx.tasklist",
        "pymdownx.tilde", "pymdownx.mark", "pymdownx.caret", "pymdownx.betterem", "pymdownx.magiclink",
        "pymdownx.keys",
    ]
    cfg = {
        "pymdownx.arithmatex": {"generic": True},
        "pymdownx.superfences": {"custom_fences": [
            {"name": "mermaid", "class": "mermaid", "format": _sf.fence_div_format}]},
        "pymdownx.highlight": {"use_pygments": True, "noclasses": True, "pygments_style": P["pyg"],
                               "guess_lang": False},
        "pymdownx.tasklist": {"clickable_checkbox": False},
        "pymdownx.magiclink": {"repo_url_shorthand": False},
    }
    return exts, cfg


def _pad_display(text):
    """Display math ($$..$$ and \\begin..\\end) needs blank lines around it; add them."""
    lines, out, state = text.split("\n"), [], None
    for i, ln in enumerate(lines):
        s = ln.strip()
        close = False
        if state is None and (s.startswith("$$") or s.startswith("\\begin{")):
            if out and out[-1].strip():
                out.append("")
            state = "$$" if s.startswith("$$") else "env"
            if state == "$$":
                close = len(s) > 2 and s.endswith("$$") and s.count("$$") >= 2
            else:
                close = "\\end{" in s
        elif state is not None:
            close = s.endswith("$$") if state == "$$" else "\\end{" in s
        out.append(ln)
        if close:
            state = None
            if i + 1 < len(lines) and lines[i + 1].strip():
                out.append("")
    return "\n".join(out)


def _callouts(text):
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        m = CALLOUT.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        title = (m.group(2).strip() or m.group(1).capitalize()).replace('"', "'")
        out += ["", f'!!! {m.group(1).lower()} "{title}"']
        i += 1
        while i < len(lines) and lines[i].startswith(">"):
            out.append("    " + re.sub(r"^>\s?", "", lines[i]))
            i += 1
        out.append("")
    return "\n".join(out)


def resolve_asset(name, base, root):
    """Find an image by name: note folder, <vault>/attachments, vault root."""
    name = unquote(name)
    for d in (base, Path(root) / "attachments" if root else None, root):
        if d:
            p = Path(os.path.normpath(Path(d) / name))
            if p.is_file():
                return p
    return None


def _embeds(text, base, root):
    def sub(m):
        p = resolve_asset(m.group(1), base, root)
        if not p:
            return m.group(0)
        w = f' width="{m.group(2)}"' if m.group(2) else ""
        return f'<img src="{p.as_uri()}" alt="{html.escape(p.name)}"{w}>'

    return EMBED.sub(sub, text)


def _images(h, base, root):
    def sub(m):
        src = m.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", src, re.I):
            return m.group(0)
        p = resolve_asset(html.unescape(src), base, root)
        return m.group(1) + (p.as_uri() if p else src) + m.group(3)

    return IMG_TAG.sub(sub, h)


def _wiki(names, P):
    def sub(m):
        target = m.group(1).strip()
        label = (m.group(2) or "").strip() or target
        style = "" if norm(target) in names else f' style="color:{P["muted"]};"'
        return f'<a href="wiki:{quote(target)}"{style}>{html.escape(label)}</a>'

    return sub


def _props_html(props, P, web):
    if not props:
        return ""
    rows = "".join(
        f'<tr><td style="color:{P["muted"]};padding-right:14px;">{html.escape(k)}</td>'
        f'<td>{html.escape(", ".join(v) if isinstance(v, list) else str(v))}</td></tr>'
        for k, v in props.items())
    return f'<table class="props" cellpadding="3" cellspacing="0">{rows}</table>'


def _qt_fixups(h, P):
    h = re.sub(r'<span class="arithmatex">(.*?)</span>', r"<code>\1</code>", h, flags=re.S)
    h = re.sub(r'<div class="arithmatex">(.*?)</div>', r"<pre>\1</pre>", h, flags=re.S)
    h = re.sub(r'<input[^>]*type="checkbox"[^>]*\bchecked\b[^>]*/?>', "☑", h)
    h = re.sub(r'<input[^>]*type="checkbox"[^>]*/?>', "☐", h)
    h = h.replace("<mark>", f'<span style="background-color:{P["math"]};color:#000;">').replace("</mark>", "</span>")
    h = h.replace("<ins>", "<u>").replace("</ins>", "</u>").replace("<kbd", "<code").replace("</kbd>", "</code>")
    h = re.sub(r'<p class="admonition-title">(.*?)</p>', r"<p><b>\1</b></p>", h)
    h = h.replace("<table>", '<table border="1" cellspacing="0" cellpadding="7" width="100%">')
    return h


def render(text, names, P=DARK, base=None, root=None, web=False):
    """Markdown source -> HTML fragment. `names`: set of existing note names (lowercase)."""
    props, body, _ = split_frontmatter(text)
    t, saved = mask(body)
    t = _callouts(t)
    t = _embeds(t, base, root)
    t = WIKI.sub(_wiki(names, P), t)
    t = TAG.sub(lambda m: f'<span style="color:{P["tag"]};">#{m.group(1)}</span>', t)
    exts, cfg = _extensions(P)
    t = outside_fences(unmask(t, saved), _pad_display)
    h = markdown.markdown(t, extensions=exts, extension_configs=cfg)
    h = _images(h, base, root)
    if not web:
        h = _qt_fixups(h, P)
    return _props_html(props, P, web) + h


# ---- Qt rich-text fallback stylesheet -------------------------------------------------
def css(mono, P=DARK):
    return f"""
body {{ color:{P['body']}; }}
p, li {{ line-height:155%; }}
h1 {{ font-size:32px; font-weight:700; color:{P['text']}; margin-top:22px; margin-bottom:8px; }}
h2 {{ font-size:25px; font-weight:700; color:{P['text']}; margin-top:20px; margin-bottom:6px; }}
h3 {{ font-size:20px; font-weight:600; color:{P['text']}; margin-top:16px; margin-bottom:4px; }}
h4, h5, h6 {{ font-size:17px; font-weight:600; color:{P['text']}; margin-top:12px; }}
a {{ color:{P['accent2']}; text-decoration:none; }}
code {{ font-family:'{mono}'; font-size:13px; color:{P['code']}; background-color:{P['field']}; }}
pre {{ font-family:'{mono}'; font-size:13px; color:{P['soft']}; background-color:{P['side']}; margin-top:10px; margin-bottom:10px; }}
blockquote {{ color:{P['muted']}; margin-left:16px; }}
th {{ background-color:{P['side']}; font-weight:600; }}
table {{ border-color:{P['border']}; }}
hr {{ color:{P['border']}; }}
"""


# ---- WebEngine page ------------------------------------------------------------------------
def web_css(P, ui, mono):
    return f"""
:root {{ color-scheme: {'dark' if P is DARK or P['bg'] < '#888' else 'light'}; }}
html {{ background:{P['bg']}; }}
body {{ margin:0 auto; padding:28px 40px 120px; max-width:780px; color:{P['body']}; background:{P['bg']};
  font:15px/1.7 '{ui}', system-ui, sans-serif; overflow-wrap:anywhere; }}
h1,h2,h3,h4,h5,h6 {{ color:{P['text']}; line-height:1.25; margin:1.5em 0 .5em; font-weight:700; }}
h1 {{ font-size:2.1em; }} h2 {{ font-size:1.65em; border-bottom:1px solid {P['border']}; padding-bottom:.25em; }}
h3 {{ font-size:1.3em; }} h4 {{ font-size:1.1em; }} h5,h6 {{ font-size:1em; color:{P['muted']}; }}
body > :first-child {{ margin-top:0; }}
a {{ color:{P['accent2']}; text-decoration:none; }} a:hover {{ text-decoration:underline; }}
code {{ font-family:'{mono}', monospace; font-size:.88em; color:{P['code']}; background:{P['field']}; padding:.15em .4em; border-radius:5px; }}
pre {{ background:{P['side']}; border:1px solid {P['border']}; border-radius:10px; padding:14px 16px; overflow-x:auto; }}
pre code {{ background:none; padding:0; color:inherit; }}
.highlight pre {{ background:{P['side']} !important; }}
blockquote {{ margin:1em 0; padding:.2em 1em; border-left:3px solid {P['accent']}; color:{P['muted']}; background:{P['hover']}; border-radius:0 8px 8px 0; }}
table {{ border-collapse:collapse; margin:1em 0; display:block; overflow-x:auto; }}
th,td {{ border:1px solid {P['border']}; padding:7px 13px; }} th {{ background:{P['side']}; text-align:left; }}
hr {{ border:none; border-top:1px solid {P['border']}; margin:2em 0; }}
img {{ max-width:100%; border-radius:8px; }}
mark {{ background:{P['math']}; color:#000; border-radius:3px; padding:0 .2em; }}
kbd {{ font-family:'{mono}', monospace; font-size:.8em; background:{P['field']}; border:1px solid {P['border']}; border-bottom-width:2px; border-radius:5px; padding:.1em .45em; }}
ul.task-list, .task-list-item {{ list-style:none; }} .task-list-item input {{ accent-color:{P['accent']}; margin:0 .5em 0 -1.4em; }}
.katex-display {{ overflow-x:auto; overflow-y:hidden; padding:.3em 0; }} .katex {{ font-size:1.1em; }}
.arithmatex {{ color:{P['math']}; }} .mermaid {{ text-align:center; margin:1em 0; }}
.props {{ margin:0 0 1.4em; padding:8px 14px; background:{P['side']}; border:1px solid {P['border']}; border-radius:10px; font-size:.9em; }}
.admonition {{ margin:1em 0; padding:.1em 1em .6em; border-left:4px solid {P['accent']}; border-radius:0 10px 10px 0; background:{P['hover']}; }}
.admonition-title {{ font-weight:700; color:{P['accent2']}; margin:.6em 0 .2em; }}
.admonition.warning,.admonition.caution,.admonition.attention {{ border-color:{P['math']}; }} .admonition.warning .admonition-title {{ color:{P['math']}; }}
.admonition.danger,.admonition.error,.admonition.bug,.admonition.failure {{ border-color:{P['danger']}; }} .admonition.danger .admonition-title {{ color:{P['danger']}; }}
.admonition.info,.admonition.note,.admonition.abstract,.admonition.todo {{ border-color:{P['link']}; }} .admonition.info .admonition-title,.admonition.note .admonition-title {{ color:{P['link']}; }}
.footnote {{ font-size:.88em; color:{P['muted']}; border-top:1px solid {P['border']}; margin-top:2.5em; }}
dt {{ font-weight:700; margin-top:.8em; }} dd {{ margin-left:1.5em; color:{P['soft']}; }}
::selection {{ background:rgba({P['selc'][0]},{P['selc'][1]},{P['selc'][2]},.45); }}
::-webkit-scrollbar {{ width:10px; height:10px; }} ::-webkit-scrollbar-thumb {{ background:{P['border']}; border-radius:5px; }}
"""


GLUE = r"""
(function () {
  function run() {
    if (window.katex) document.querySelectorAll('.arithmatex').forEach(function (el) {
      var t = el.textContent.trim(), d = el.tagName === 'DIV';
      if (t.indexOf('\\(') === 0) { t = t.slice(2, -2); d = false; }
      else if (t.indexOf('\\[') === 0) { t = t.slice(2, -2); d = true; }
      try { katex.render(t, el, {displayMode: d, throwOnError: false, strict: 'ignore', trust: false}); } catch (e) {}
    });
    if (window.mermaid) {
      mermaid.initialize({startOnLoad: false, theme: '__THEME__', securityLevel: 'strict'});
      mermaid.run({querySelector: '.mermaid'}).catch(function () {});
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();
"""


def page(fragment, P, ui, mono, vendor):
    """Wrap a rendered fragment into a full HTML document; loads bundled KaTeX / Mermaid only when needed."""
    vendor = Path(vendor)
    head, tail = "", ""
    if 'class="arithmatex"' in fragment and (vendor / "katex" / "katex.min.js").exists():
        k = (vendor / "katex").as_uri()
        head += f'<link rel="stylesheet" href="{k}/katex.min.css">'
        tail += f'<script src="{k}/katex.min.js"></script>'
    if 'class="mermaid"' in fragment and (vendor / "mermaid" / "mermaid.min.js").exists():
        tail += f'<script src="{(vendor / "mermaid").as_uri()}/mermaid.min.js"></script>'
    glue = GLUE.replace("__THEME__", P["mermaid"])
    return (f'<!doctype html><html><head><meta charset="utf-8">{head}<style>{web_css(P, ui, mono)}</style></head>'
            f"<body>{fragment}{tail}<script>{glue}</script></body></html>")
