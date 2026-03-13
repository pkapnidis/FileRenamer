# -*- mode: python ; coding: utf-8 -*-
#
# Build with:  pyinstaller filerenamer.spec
# Output:      dist/FileRenamer.exe

from PyInstaller.utils.hooks import collect_all

# Collect all PyQt6 binaries, data files, and hidden imports so the Qt
# platform plugin (qwindows.dll) and other DLLs are reliably included.
qt_datas, qt_binaries, qt_hiddenimports = collect_all("PyQt6")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=qt_binaries,
    datas=qt_datas,
    hiddenimports=qt_hiddenimports + [
        "PyQt6.QtWidgets",
        "PyQt6.QtCore",
        "PyQt6.QtGui",
        "src.core.scanner",
        "src.core.renamer",
        "src.core.backup",
        "src.ui.main_window",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "email", "http", "xml", "pydoc"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="FileRenamer",
    debug=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # no terminal window
    disable_windowed_traceback=False,
    # icon="assets/icon.ico",  # uncomment once an icon is added
)
