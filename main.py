import os
import sys

# Stable defaults for QtWebEngine (software rendering, no sandbox); users can override via the environment.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --disable-logging")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

from PyQt6.QtCore import PYQT_VERSION_STR, QCoreApplication, QTimer, Qt
from PyQt6.QtWidgets import QApplication, QMessageBox

from cairn import crashlog, settings, theme, webprobe
from cairn.aio import run_async
from cairn.editor import HAVE_WEB
from cairn.window import MainWindow  # imported before QApplication exists, as QtWebEngine requires


def main():
    crashlog.install()
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName("Cairn")
    app.setOrganizationName("Cairn")

    notice = None
    if settings.get("web_pending"):  # the previous run died while starting the full preview
        settings.put("web_pending", False)
        settings.put("web_ok", "0")
        notice = ("The full preview (math, diagrams) crashed last time, so Cairn switched to the basic preview.\n\n"
                  f"Details were saved to {crashlog.LOG}.\nYou can retry in Settings → Preview engine.")

    theme.setup(app, settings.get("theme"))
    win = MainWindow(sys.argv[1] if len(sys.argv) > 1 else None)
    win.show()
    if notice:
        QTimer.singleShot(900, lambda: QMessageBox.information(win, "Cairn", notice))

    engine = settings.get("engine")
    if HAVE_WEB and engine == "auto" and (settings.get("web_ok") == "" or settings.get("web_ver") != PYQT_VERSION_STR):
        def done(res):
            ok, info = res if isinstance(res, tuple) else (False, repr(res))
            settings.put("web_ok", "1" if ok else "0")
            settings.put("web_ver", PYQT_VERSION_STR)
            crashlog._write(f"[webprobe] ok={ok} {info}\n")
            if ok:
                win.statusBar().showMessage("Full preview (math, diagrams) is ready. Notes you open from now on use it.", 12000)

        run_async(webprobe.probe, done)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
