# Lilt bundle size report

Measured on 2026-12-02 with `packaging/size_report.py` on `dist/Lilt` (PyInstaller 6.22.3 one-folder build, Windows 11, Python 3.13.7). MiB = 2^20 bytes.

## Before trimming (commit 17f8a61, original `Lilt.spec`)

| Component | Files | Bytes | MiB | Share |
|---|---:|---:|---:|---:|
| Kokoro model | 1 | 325,505,369 | 310.4 | 44.7% |
| spaCy + en_core_web_sm + thinc/blis | 287 | 140,512,789 | 134.0 | 19.3% |
| Qt / PySide6 | 187 | 119,824,909 | 114.3 | 16.4% |
| ONNX Runtime | 3 | 39,308,752 | 37.5 | 5.4% |
| Voice pack | 1 | 28,214,398 | 26.9 | 3.9% |
| NumPy + OpenBLAS | 15 | 27,520,080 | 26.2 | 3.8% |
| Python runtime + stdlib | 68 | 25,158,143 | 24.0 | 3.5% |
| Lilt.exe launcher | 1 | 14,934,497 | 14.2 | 2.0% |
| Misaki lexicons | 2 | 6,099,986 | 5.8 | 0.8% |
| Other | 70 | 1,712,808 | 1.6 | 0.2% |
| **Total** | **635** | **728,791,731** | **695.0** | 100% |

## After trimming (this commit)

| Component | Files | Bytes | MiB | Share |
|---|---:|---:|---:|---:|
| Kokoro model | 1 | 325,505,369 | 310.4 | 57.3% |
| Qt / PySide6 | 30 | 65,910,416 | 62.9 | 11.6% |
| spaCy + en_core_web_sm + thinc/blis | 134 | 54,165,299 | 51.7 | 9.5% |
| ONNX Runtime | 3 | 39,308,752 | 37.5 | 6.9% |
| NumPy + OpenBLAS | 15 | 27,520,080 | 26.2 | 4.8% |
| Python runtime + stdlib | 66 | 18,340,551 | 17.5 | 3.2% |
| Lilt.exe launcher | 1 | 14,935,263 | 14.2 | 2.6% |
| Voice pack | 1 | 14,629,684 | 14.0 | 2.6% |
| Misaki lexicons | 2 | 6,099,986 | 5.8 | 1.1% |
| Other | 70 | 1,712,982 | 1.6 | 0.3% |
| **Total** | **323** | **568,128,382** | **541.8** | 100% |

Zip of the trimmed folder (`dist/Lilt-windows-x64.zip`, Python `shutil.make_archive`, deflate): **414,705,969 bytes (395.5 MiB)**.

## What was removed, and why it is safe

Per-rule bytes are summed from PyInstaller's pre-filter `Analysis-00.toc`. Together they account for 160.5 MB of the measured 160,663,349-byte drop; the remainder comes from excluding `PySide6.QtMultimediaWidgets` at analysis time and a slightly different launcher size.

| Removed | Bytes saved (files) | Why the app does not need it |
|---|---:|---|
| Cython sources (`*.cpp`, `*.c`, `*.pyx`, `*.pxd`) shipped by spaCy and thinc | 86,347,490 (153) | Compiled `.pyd` modules are what runs; sources are never read. |
| Software OpenGL (`opengl32sw.dll`) | 20,639,544 (1) | The UI is Qt Widgets, which does not use OpenGL. |
| Qt Quick / QML / Pdf / VirtualKeyboard / OpenGL / Svg / MultimediaWidgets DLLs | 21,648,120 (9) | Only loaded by the plugins below, never by the app. |
| Qt plugins: image formats, icon engines, input contexts, TLS, network information, generic, the unused platform plugins, the Windows Media Foundation media plugin | 4,397,464 (21) | The app shows no images, makes no network or TLS connections, and uses the FFmpeg media backend. |
| Qt translations | 7,025,989 (124) | The UI is English only. |
| Qt's OpenSSL (`libcrypto-3-x64.dll`, `libssl-3-x64.dll`) | 6,817,592 (2) | Only used by the removed Qt TLS plugin. Python's own OpenSSL stays because spaCy imports `ssl`. |
| 26 non-English voices from `voices-v1.0.bin` | 13,584,714 (voice pack 28,214,398 → 14,629,684) | The app only offers the 28 `af/am/bf/bm` voices. |

**Kept on purpose:** the FFmpeg media backend (~19 MB). With the Windows Media Foundation backend, a seek issued right after play/pause was dropped while the media was still loading, and the existing desktop test failed. The full `en_core_web_sm` pipeline also stays, because the vendored Misaki code loads all of it (only `tok2vec` and `tagger` are enabled).

**Checks after the trim:** `build_windows.ps1` runs `Lilt.exe --verify-bundle`. This now covers offline inference on CPU, all 28 voices present, the Qt media backend opening the WAV, and the streaming audio sink. The full test suite (19 tests) passes against the same code in the development environment.
