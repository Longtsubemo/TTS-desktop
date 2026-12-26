"""Print what makes up a PyInstaller bundle, grouped by component.

Usage: python packaging/size_report.py [dist/Lilt]
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

GROUPS = [
    ("Kokoro model", ("assets/models/kokoro",)),
    ("Voice pack", ("assets/models/voices",)),
    ("Qt / PySide6", ("PySide6/", "shiboken6/")),
    ("spaCy + en_core_web_sm + thinc/blis", ("spacy/", "en_core_web_sm/", "thinc/", "blis/", "srsly/",
                                            "cymem/", "preshed/", "murmurhash/", "pydantic", "catalogue/")),
    ("ONNX Runtime", ("onnxruntime/",)),
    ("NumPy + OpenBLAS", ("numpy/", "numpy.libs/")),
    ("Misaki lexicons", ("misaki/",)),
    ("Python runtime + stdlib", ("python3", "base_library.zip", "lib-dynload/", "_", "ucrtbase", "api-ms-",
                                 "libcrypto", "libssl", "libffi", "unicodedata", "select", "pyexpat",
                                 "vcruntime", "msvcp", "VCRUNTIME", "MSVCP")),
]


def group_of(relative: str) -> str:
    path = relative.removeprefix("_internal/")
    if path == "Lilt.exe":
        return "Lilt.exe launcher"
    for name, prefixes in GROUPS:
        if path.startswith(prefixes):
            return name
    return "Other"


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/Lilt")
    sizes: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    total = 0
    for file in root.rglob("*"):
        if file.is_file():
            size = file.stat().st_size
            group = group_of(file.relative_to(root).as_posix())
            sizes[group] += size
            counts[group] += 1
            total += size
    print(f"| Component | Files | Bytes | MiB | Share |\n|---|---:|---:|---:|---:|")
    for group, size in sorted(sizes.items(), key=lambda item: -item[1]):
        print(f"| {group} | {counts[group]} | {size:,} | {size / 2**20:.1f} | {size / total:.1%} |")
    print(f"| **Total** | **{sum(counts.values())}** | **{total:,}** | **{total / 2**20:.1f}** | 100% |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
