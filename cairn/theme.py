import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from . import colors

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
VENDOR = ROOT / "vendor"
P = dict(colors.DARK)  # live palette; see colors.py
font = SimpleNamespace(ui="Segoe UI", mono="Consolas")
BG = SIDE = FIELD = BORDER = TEXT = MUTED = ACCENT = GREEN = LILAC = ""


def apply_palette(name="dark"):
    global BG, SIDE, FIELD, BORDER, TEXT, MUTED, ACCENT, GREEN, LILAC
    P.clear()
    P.update(colors.THEMES.get(name, colors.DARK))
    BG, SIDE, FIELD, BORDER, TEXT, MUTED = P["bg"], P["side"], P["field"], P["border"], P["text"], P["muted"]
    ACCENT, GREEN, LILAC = P["accent"], P["green"], P["accent2"]
    icon.cache_clear()


ICONS = {
    "file-plus": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M12 12v6M9 15h6"/>',
    "folder-plus": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9L9.6 3.9A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"/><path d="M12 10v6M9 13h6"/>',
    "folder": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9L9.6 3.9A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"/>',
    "files": '<path d="M15 2H8a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V6z"/><path d="M15 2v4h4M3 7v13a2 2 0 0 0 2 2h9"/>',
    "plus": '<path d="M5 12h14M12 5v14"/>',
    "search": '<circle cx="11" cy="11" r="7.5"/><path d="m21 21-4.3-4.3"/>',
    "graph": '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="9" r="2.5"/><circle cx="11" cy="18" r="2.5"/><path d="M8.2 7.2l7.6 1M7.2 8.2l2.6 7.6M16.8 11l-4.6 5.2"/>',
    "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "columns": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M12 3v18"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/>',
    "fit": '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>',
    "panel-right": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M15 3v18"/>',
    "tag": '<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
    "settings": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "trash": '<path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
    "ghost": '<path d="M5 21V10a7 7 0 0 1 14 0v11l-3.5-2.5L12 21l-3.5-2.5z"/><path d="M9.5 10h.01M14.5 10h.01"/>',
    "palette": '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16" cy="10" r="1"/>',
    "chev-r": '<path d="m9 18 6-6-6-6"/>',
    "chev-d": '<path d="m6 9 6 6 6-6"/>',
    "github": '<path d="M15 22v-4a4.8 4.8 0 0 0-1-3.5c3 0 6-2 6-5.5.08-1.25-.27-2.48-1-3.5.28-1.15.28-2.35 0-3.5 0 0-1 0-3 1.5-2.64-.5-5.36-.5-8 0C6 2 5 2 5 2c-.3 1.15-.3 2.35 0 3.5A5.403 5.403 0 0 0 4 9c0 3.5 3 5.5 6 5.5-.39.49-.68 1.05-.85 1.65-.17.6-.22 1.23-.15 1.85v4"/><path d="M9 18c-4.51 2-5-2-7-2"/>',
    "sigma": '<path d="M18 7V5H6l6 7-6 7h12v-2"/>',
}
LOGO = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs>'
    '<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4ade80"/>'
    '<stop offset="1" stop-color="#15803d"/></linearGradient></defs>'
    '<rect width="64" height="64" rx="16" fill="url(#g)"/>'
    '<g fill="#fff" stroke="#fff" stroke-width="2" stroke-linejoin="round">'
    '<path d="M14 51h36l-4-9H18z" opacity=".96"/><path d="M20 38h24l-3-8H23z" opacity=".82"/>'
    '<path d="M25 26h14l-3-9h-8z" opacity=".66"/></g></svg>'
)


def _render(svg, size, dpr=2):
    img = QPixmap(size * dpr, size * dpr)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    img.setDevicePixelRatio(dpr)
    return img


def pm(name, color=None, size=16):
    if name not in ICONS:
        return _render("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"/>", size)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color or P["muted"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
           f"{ICONS[name]}</svg>")
    return _render(svg, size)


@lru_cache(maxsize=None)
def icon(name, size=16):
    ic = QIcon()
    N, A, Off, On = QIcon.Mode.Normal, QIcon.Mode.Active, QIcon.State.Off, QIcon.State.On
    ic.addPixmap(pm(name, P["muted"], size), N, Off)
    ic.addPixmap(pm(name, P["text"], size), A, Off)
    ic.addPixmap(pm(name, P["accent2"], size), N, On)
    ic.addPixmap(pm(name, P["accent2"], size), A, On)
    return ic


def logo_pixmap(size):
    return _render(LOGO, size)


def rgba(key, alpha):
    r, g, b = QColor(P[key]).red(), QColor(P[key]).green(), QColor(P[key]).blue()
    return f"rgba({r}, {g}, {b}, {alpha}%)"


def setup(app, name="dark"):
    apply_palette(name)
    fams = set(QFontDatabase.families())
    pick = lambda *n: next((x for x in n if x in fams), None)
    font.ui = pick("Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans") or app.font().family()
    font.mono = pick("JetBrains Mono", "Cascadia Mono", "SF Mono", "Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono") or "monospace"
    app.setStyle("Fusion")
    pal, R = QPalette(), QPalette.ColorRole
    for role, col in ((R.Window, P["bg"]), (R.WindowText, P["text"]), (R.Base, P["field"]), (R.AlternateBase, P["side"]),
                      (R.Text, P["text"]), (R.Button, P["field"]), (R.ButtonText, P["text"]), (R.Highlight, P["accent"]),
                      (R.HighlightedText, P["onaccent"]), (R.ToolTipBase, P["field"]), (R.ToolTipText, P["text"]),
                      (R.PlaceholderText, P["muted"]), (R.Link, P["accent2"])):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    f = QFont(font.ui)
    f.setPixelSize(13)
    app.setFont(f)
    assets = Path(tempfile.gettempdir()) / "cairn-assets"
    assets.mkdir(exist_ok=True)
    for fn, col in (("x.svg", P["muted"]), ("x-hover.svg", P["text"])):
        (assets / fn).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" '
            f'stroke="{col}" stroke-width="2.4" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>')
    tokens = {**P, "sel": rgba("accent", 16), "sel2": rgba("accent", 26), "sel3": rgba("accent", 42),
              "ring": rgba("accent", 55), "UI": font.ui, "MONO": font.mono, "ASSETS": assets.as_posix()}
    qss = (ROOT / "styles.qss").read_text("utf-8")
    for k, v in tokens.items():
        if isinstance(v, str):
            qss = qss.replace(f"@{k}@", v)
    app.setStyleSheet(qss)
