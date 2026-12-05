import json

from PyQt6.QtCore import QSettings

DEFAULTS = {"theme": "dark", "font_px": 15, "autosave_ms": 650, "daily_folder": "Journal",
            "template_folder": "Templates", "engine": "auto", "trash": True, "snapshot_s": 300,
            "web_ok": "", "web_ver": "", "web_pending": False}
_cfg = None


def cfg():
    global _cfg
    if _cfg is None:
        _cfg = QSettings("Cairn", "Cairn")
    return _cfg


def get(key):
    d = DEFAULTS[key]
    v = cfg().value("s/" + key, d)
    if isinstance(d, bool):
        return str(v).lower() in ("true", "1")
    try:
        return type(d)(v)
    except (TypeError, ValueError):
        return d


def put(key, value):
    cfg().setValue("s/" + key, value)
    cfg().sync()


def recent():
    try:
        return {k: float(v) for k, v in json.loads(cfg().value("recent", "{}")).items()}
    except (ValueError, TypeError, AttributeError):
        return {}


def touch_recent(path, ts):
    r = recent()
    r[str(path)] = ts
    if len(r) > 400:
        r = dict(sorted(r.items(), key=lambda kv: kv[1])[-300:])
    cfg().setValue("recent", json.dumps(r))
