# Third-party components — preliminary audit

This is a working inventory for the development prototype, not the final distribution notice bundle. Recheck licenses against the exact files and versions included in every release build.

| Component | Version or asset | License finding | Release action |
| --- | --- | --- | --- |
| Kokoro-82M ONNX model | Local `kokoro-v1.0.onnx` | Kokoro model repository and Kokoro-ONNX README identify the weights/model as Apache-2.0 | Preserve Apache-2.0 and attribution for the exact model revision; retain the disclosed training-source credits |
| Kokoro ONNX voices | Local `voices-v1.0.bin` | Evidence supports Apache-2.0: upstream Hugging Face voice tensors are in the Apache-2.0 Kokoro model repository, and Kokoro-ONNX documents converting those tensors into the released NumPy archive | Include Apache-2.0 notices and pin source revisions. Before a paid release, request written confirmation of English voice-source provenance and performer/voice-likeness clearance; see `assets/models/README.md` |
| Misaki English subset | Vendored 0.9.4 source subset | Apache-2.0; license and upstream source hash are in `engine/vendor/misaki/` | Preserve license and record exactly which files are vendored |
| spaCy | `3.8.16` | MIT | Include license and inventory transitive packages |
| `en_core_web_sm` | `3.8.0` model | Model metadata reports MIT; Explosion says it licensed OntoNotes for commercial release of this model | Include model license/attribution and pin exact artifact/hash |
| `num2words` | `0.5.14` | LGPL-2.1-or-later | Include LGPL notice and preserve applicable source/relinking rights |
| ONNX Runtime | `1.31.0` | MIT | Include license and inventory bundled runtime binaries |
| PySide6 / Qt for Python | `6.10.3` Community Edition | Qt for Python identifies the Community Edition as LGPLv3/GPLv3 | Audit shipped modules and Qt Multimedia backend, include license texts/notices, and keep LGPL-covered components replaceable |
| `soundfile` | `0.14.0` | BSD-3-Clause | Include license |
| libsndfile (with LAME, mpg123, FLAC, Ogg/Vorbis/Opus) | `1.2.2`, the `libsndfile_x64.dll` shipped by `soundfile` | LGPL-2.1 for libsndfile, LAME and mpg123; BSD-style for FLAC, Ogg, Vorbis and Opus. The license text ships as `_soundfile_data/COPYING` | Keep the DLL a separate, replaceable file; used only for MP3/FLAC export |

## Primary references

- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [voice files](https://huggingface.co/hexgrad/Kokoro-82M/tree/main/voices), [voice table](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md), [Kokoro-ONNX conversion script](https://github.com/thewh1teagle/kokoro-onnx/blob/main/scripts/fetch_voices.py), [Kokoro-ONNX README and releases](https://github.com/thewh1teagle/kokoro-onnx/releases)
- [Misaki](https://github.com/hexgrad/misaki)
- [spaCy model metadata](https://github.com/explosion/spacy-models/blob/master/meta/en_core_web_sm-3.8.0.json), [model licensing clarification](https://github.com/explosion/spaCy/discussions/13698)
- [`num2words`](https://github.com/savoirfairelinux/num2words)
- [python-soundfile](https://github.com/bastibe/python-soundfile), [libsndfile](https://github.com/libsndfile/libsndfile)
- [Qt for Python licensing and commercial-use information](https://doc.qt.io/qtforpython-6/commercial/index.html)
