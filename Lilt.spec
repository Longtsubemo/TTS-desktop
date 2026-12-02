# PyInstaller one-folder bundle. Model assets and G2P data remain on disk
# beside the embedded Python runtime so the app can run without extraction or
# a system Python installation.
from pathlib import Path, PurePath

import numpy as np
from PyInstaller.utils.hooks import collect_all, collect_submodules


ROOT = Path(SPEC).resolve().parent
model_path = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
voices_path = ROOT / "assets" / "models" / "voices-v1.0.bin"
if not model_path.is_file() or not voices_path.is_file():
    raise SystemExit("Model assets are required. See assets/models/README.md.")

# The app only offers the US/UK English voices, so ship a pack with just those.
trimmed_voices = ROOT / "build" / "trimmed-voices" / "voices-v1.0.bin"
trimmed_voices.parent.mkdir(parents=True, exist_ok=True)
with np.load(voices_path) as voices:
    english = {name: voices[name] for name in voices.files if name[:2] in {"af", "am", "bf", "bm"}}
with trimmed_voices.open("wb") as handle:
    np.savez(handle, **english)

model_datas, model_binaries, model_hiddenimports = collect_all("en_core_web_sm")
hiddenimports = sorted(
    set(model_hiddenimports)
    | set(collect_submodules("misaki"))
    | {"en_core_web_sm", "PySide6.QtMultimedia"}
)
datas = [
    (str(model_path), "assets/models"),
    (str(trimmed_voices), "assets/models"),
    (str(ROOT / "assets" / "models" / "README.md"), "assets/models"),
    (str(ROOT / "assets" / "models" / "SHA256SUMS.txt"), "assets/models"),
    (str(ROOT / "engine" / "poc" / "vendor" / "misaki" / "data" / "us_gold.json"), "misaki/data"),
    (str(ROOT / "engine" / "poc" / "vendor" / "misaki" / "data" / "us_silver.json"), "misaki/data"),
    *model_datas,
]

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT), str(ROOT / "engine" / "poc" / "vendor")],
    binaries=model_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["phonemizer", "espeakng_loader", "PySide6.QtMultimediaWidgets"],
    noarchive=False,
    optimize=0,
)

# Files the app never loads at runtime. --verify-bundle and a GUI launch are
# checked after every build (see build_windows.ps1 and RESUME_METRICS.md).
SOURCE_SUFFIXES = {".cpp", ".c", ".h", ".pyx", ".pxd"}  # Cython sources shipped by spaCy/thinc
QT_UNUSED = (
    "PySide6/opengl32sw.dll",  # software OpenGL fallback; the UI is plain Widgets
    "PySide6/Qt6Quick", "PySide6/Qt6Qml", "PySide6/Qt6Pdf", "PySide6/Qt6VirtualKeyboard",
    "PySide6/Qt6OpenGL", "PySide6/Qt6Svg", "PySide6/Qt6MultimediaWidgets",
    # FFmpeg stays: with the Windows Media Foundation backend a seek right after
    # play/pause is dropped while media is still loading (seen in the desktop test).
    "PySide6/plugins/multimedia/windowsmediaplugin",
    "PySide6/plugins/imageformats/", "PySide6/plugins/iconengines/",
    "PySide6/plugins/platforminputcontexts/", "PySide6/plugins/tls/",
    "PySide6/plugins/networkinformation/", "PySide6/plugins/generic/",
    "PySide6/plugins/platforms/qdirect2d", "PySide6/plugins/platforms/qminimal",
    "PySide6/plugins/platforms/qoffscreen",
    "PySide6/translations/",  # the UI is English only
    "libcrypto-3-x64.dll", "libssl-3-x64.dll",  # only used by Qt's OpenSSL TLS plugin
)


def keep(dest: str) -> bool:
    path = PurePath(dest).as_posix()
    return PurePath(path).suffix not in SOURCE_SUFFIXES and not path.startswith(QT_UNUSED)


a.binaries = [entry for entry in a.binaries if keep(entry[0])]
a.datas = [entry for entry in a.datas if keep(entry[0])]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Lilt",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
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
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Lilt",
)
