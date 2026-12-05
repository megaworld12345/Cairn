"""Render the main views to PNGs so you can compare them with your reference design.
Usage: python tools/screenshot.py [dark|light]   ->  ./shots/*.png"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from cairn import settings, theme
from cairn.window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Cairn")
    app.setOrganizationName("Cairn")
    theme.setup(app, sys.argv[1] if len(sys.argv) > 1 else settings.get("theme"))
    out = Path("shots")
    out.mkdir(exist_ok=True)
    win = MainWindow(Path(tempfile.mkdtemp()) / "vault")
    win.resize(1360, 840)
    win.show()
    note = lambda n: win.open_note(win.vault.root / n)
    steps = [
        (1500, lambda: note("Math and diagrams.md")),
        (3500, lambda: win.grab().save(str(out / "1-note-math.png"))),
        (3600, lambda: win._on_view("history")),
        (4200, lambda: win.grab().save(str(out / "2-history.png"))),
        (4300, win.open_graph),
        (6500, lambda: win.grab().save(str(out / "3-graph.png"))),
        (6600, win.open_palette),
        (7200, lambda: win.grab().save(str(out / "4-palette.png"))),
        (7400, app.quit),
    ]
    for ms, fn in steps:
        QTimer.singleShot(ms, fn)
    app.exec()
    print("saved to", out.resolve())


if __name__ == "__main__":
    main()
