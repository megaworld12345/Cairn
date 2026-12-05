"""Crash diagnostics: Python errors, Qt messages and native crashes go to ~/.cairn/cairn.log."""
import faulthandler
import sys
import time
import traceback
from pathlib import Path

LOG = Path.home() / ".cairn" / "cairn.log"
_file, _handler, _shown, _seen = None, None, [0], set()


def _write(text):
    try:
        _file.write(text)
        _file.flush()
    except Exception:
        pass


def install():
    global _file, _handler
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > 400_000:
        LOG.write_text("", "utf-8")
    _file = open(LOG, "a", buffering=1, encoding="utf-8")
    _write(f"\n--- {time.ctime()} | python {sys.version.split()[0]} | {sys.executable}\n")
    faulthandler.enable(_file)

    def hook(t, v, tb):
        msg = "".join(traceback.format_exception(t, v, tb))
        _write(msg)
        sys.stderr.write(msg)
        sys.stderr.flush()
        try:  # a custom hook also stops PyQt from aborting the process on errors inside slots
            from PyQt6.QtCore import QTimer
            from PyQt6.QtWidgets import QApplication, QMessageBox
            key = str(v)
            if QApplication.instance() is not None and _shown[0] < 3 and key not in _seen:
                _shown[0] += 1
                _seen.add(key)
                QTimer.singleShot(0, lambda: QMessageBox.critical(
                    None, "Cairn", f"Something went wrong:\n\n{key}\n\nDetails: {LOG}"))
        except Exception:
            pass

    sys.excepthook = hook
    try:
        from PyQt6.QtCore import qInstallMessageHandler

        def qt(mode, ctx, msg):
            _write(f"[qt] {msg}\n")
            sys.stderr.write(msg + "\n")

        _handler = qt
        qInstallMessageHandler(qt)
    except Exception:
        pass
