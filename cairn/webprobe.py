"""Test QtWebEngine in a separate process, so a crash there cannot take the app down."""
import os
import subprocess
import sys

PROBE = r'''
import sys
from PyQt6.QtCore import QCoreApplication, QTimer, Qt
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
v = QWebEngineView()
v.loadFinished.connect(lambda ok: (print("ok" if ok else "bad"), app.exit(0 if ok else 3)))
v.setHtml("<p>probe</p>")
QTimer.singleShot(20000, lambda: app.exit(4))
sys.exit(app.exec())
'''


def probe(timeout=30):
    """-> (ok, details)"""
    if getattr(sys, "frozen", False):
        return False, "frozen build"
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}  # no console window
    try:
        r = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, timeout=timeout, **flags)
    except Exception as e:
        return False, repr(e)
    return (r.returncode == 0 and "ok" in r.stdout), f"exit {r.returncode}: {(r.stdout + r.stderr)[-400:]}"
