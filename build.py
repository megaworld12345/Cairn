"""Build a standalone app with PyInstaller:  pip install -r requirements-dev.txt && python build.py"""
import os

import PyInstaller.__main__ as pyi

sep = os.pathsep
pyi.run([
    "main.py", "--name", "Cairn", "--windowed", "--icon", "assets/cairn.ico", "--noconfirm", "--clean",
    "--add-data", f"styles.qss{sep}.", "--add-data", f"vendor{sep}vendor", "--add-data", f"assets{sep}assets",
    "--collect-submodules", "pymdownx", "--collect-submodules", "markdown", "--collect-submodules", "pygments",
])
