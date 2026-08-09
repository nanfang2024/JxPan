# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：JxPan Desktop

执行：python -m PyInstaller JxPan.spec --noconfirm
产物：dist/JxPanDesktop/JxPanDesktop.exe
"""

import sys
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

hidden = []
for mod in ("PyQt5", "PyQt5.QtCore", "PyQt5.QtWidgets", "PyQt5.QtGui"):
    hidden.append(mod)
hidden += collect_submodules("qrcode")
hidden += collect_submodules("Crypto")
hidden += collect_submodules("Crypto.Cipher")
hidden += collect_submodules("Crypto.Protocol")
hidden += collect_submodules("Crypto.Hash")

datas = []
datas += collect_data_files("qrcode")
datas += collect_data_files("PyQt5", include_py_files=False)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "PIL.ImageQt"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="JxPanDesktop",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon="assets/icon.ico" if __import__("os").path.exists("assets/icon.ico") else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="JxPanDesktop",
)
