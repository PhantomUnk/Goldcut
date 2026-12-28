# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-конфиг: onedir, без консоли, с CUDA-библиотеками Whisper и встроенным ffmpeg 7.1.1 (если лежит в tools/ffmpeg)."""
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH)
SITE = Path(sys.prefix) / "Lib" / "site-packages"
APP_NAME = os.environ.get("APP_NAME", "Narezchik")

datas = [
    (str(ROOT / "app" / "static"), "app/static"),
]
for ff_name in ("ffmpeg.exe", "ffprobe.exe"):
    ff_path = ROOT / "tools" / "ffmpeg" / "bin" / ff_name
    if ff_path.is_file():
        datas.append((str(ff_path), "tools/ffmpeg/bin"))
    else:
        print(f"WARNING: {ff_path} not found; exe will rely on ffmpeg from PATH. Run scripts/get_ffmpeg.py first to bundle it.")

binaries = []
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "clr",
    "pythonnet",
    "tkinter",
    "tkinter.filedialog",
]

# Strict: fail the build immediately if a required package is missing instead of producing a broken exe.
for pkg in ("faster_whisper", "ctranslate2", "onnxruntime", "webview", "pythonnet", "clr_loader", "av", "tokenizers", "huggingface_hub"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

for libs in SITE.glob("*.libs"):
    for f in libs.iterdir():
        if f.is_file():
            binaries.append((str(f), libs.name))

pn = SITE / "pythonnet"
if pn.exists():
    for f in pn.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".dll", ".pyd"):
            binaries.append((str(f), str(f.parent.relative_to(SITE))))

nv = SITE / "nvidia"
if nv.exists():
    for bin_dir in nv.glob("*/bin"):
        for f in bin_dir.iterdir():
            if f.is_file() and f.suffix.lower() in (".dll", ".exe"):
                binaries.append((str(f), f"nvidia/{bin_dir.parent.name}/bin"))

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["torch", "matplotlib", "pandas", "scipy", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "app" / "static" / "icon.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)
