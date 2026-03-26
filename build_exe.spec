# -*- mode: python ; coding: utf-8 -*-
# Build from repo root:  pyinstaller build_exe.spec
# Produces dist/BackgroundRemoval.exe (one file) for Windows when run on Windows.

import os
from pathlib import Path

block_cipher = None

ROOT = Path(SPECPATH).resolve()

datas = []
binaries = []
hiddenimports = [
    "services",
    "services.background_removal",
    "services.background_removal.app",
    "services.background_removal.processor",
]

try:
    from PyInstaller.utils.hooks import collect_all

    for pkg in ("rembg", "onnxruntime", "PIL", "webview", "flask"):
        try:
            ds, bs, hi = collect_all(pkg)
            datas += ds
            binaries += bs
            hiddenimports += hi
        except Exception:
            pass
except ImportError:
    pass

a = Analysis(
    [str(ROOT / "run_desktop.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="BackgroundRemoval",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
