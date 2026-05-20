# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None

# 项目根目录
root = Path(SPECPATH)

# 收集需要包含的数据文件
datas = [
    (str(root / "photo_tool" / "gui" / "static"), "photo_tool/gui/static"),
]

a = Analysis(
    [str(root / "photo_tool" / "__main__.py")],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "PIL._imagingtk",
        "PIL._tkinter_finder",
        "pywebview",
        "webview",
        "flask",
        "werkzeug",
        "jinja2",
        "markupsafe",
        "itsdangerous",
        "click",
        "piexif",
        "imagehash",
        "numpy",
        "scipy",
        "send2trash",
    ],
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

# onedir mode for macOS app bundle
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PhotoTidy",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PhotoTidy",
)

# macOS app bundle (only on macOS)
if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="PhotoTidy.app",
        icon=None,
        bundle_identifier="com.soyouwantme.phototidy",
        info_plist={
            "CFBundleDisplayName": "PhotoTidy",
            "CFBundleShortVersionString": "1.0.0",
            "CFBundleVersion": "1.0.0",
            "NSHighResolutionCapable": True,
        },
    )
