# PyInstaller one-folder bundle. Model assets and G2P data remain on disk
# beside the embedded Python runtime so the app can run without extraction or
# a system Python installation.
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


ROOT = Path(SPEC).resolve().parent
model_path = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
voices_path = ROOT / "assets" / "models" / "voices-v1.0.bin"
if not model_path.is_file() or not voices_path.is_file():
    raise SystemExit("Model assets are required. See assets/models/README.md.")

model_datas, model_binaries, model_hiddenimports = collect_all("en_core_web_sm")
hiddenimports = sorted(
    set(model_hiddenimports)
    | set(collect_submodules("misaki"))
    | {"en_core_web_sm", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets"}
)
datas = [
    (str(model_path), "assets/models"),
    (str(voices_path), "assets/models"),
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
    excludes=["phonemizer", "espeakng_loader"],
    noarchive=False,
    optimize=0,
)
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
