# Lilt

Lilt is an offline Windows text-to-speech desktop prototype. It turns English text into a WAV using a local Kokoro ONNX model and a vendored English-only Misaki pronunciation component. Text processing and speech generation run on the user's computer; the app has no account, hosted API, or telemetry path.

> **Status:** development prototype. The portable Windows folder builds and passes an offline inference check on the development PC. It has not yet been verified on a clean Windows machine, and it is not ready for paid distribution.

## Features

- PySide6 desktop interface with English voice selection and speaking-speed control.
- Offline generation through ONNX Runtime on CPU.
- Streaming preview: the first sentence starts playing while later sentences are still generating.
- WAV preview with play, pause, stop, seek, and volume controls.
- WAV export through a Save dialog.
- Offline expansion of common clock times and date formats.
- Clear errors for unsupported words; no online or eSpeak pronunciation fallback.

## Current limitations

- English only. Long text is split into sentence chunks of up to 510 phonemes (long sentences break at commas, then between words) and joined with a 0.15 s pause.
- The model and voice pack are large downloads and are not stored in this Git repository. Follow [SETUP.md](SETUP.md) to get them.
- There is no installer. Clean-machine startup, playback, and export still need verification.
- Licensing and speaker-provenance work remains before commercial distribution. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [the model notes](assets/models/README.md).

## Getting started

See the [Windows setup guide](SETUP.md) for Python setup, model downloads, hash checks, launch, tests, and portable packaging.

For a quick launch after setup:

```powershell
.\run_app.ps1
```

## Project layout

- `app/` — PySide6 desktop application.
- `engine/poc/` — direct Misaki-to-Kokoro ONNX inference and text normalization.
- `engine/poc/vendor/misaki/` — small English-only Misaki source subset and its notices.
- `assets/models/` — model download instructions and SHA-256 checksums; model binaries are downloaded separately.
- `tests/` — text normalization and desktop flow regression tests.
- `build_windows.ps1`, `Lilt.spec` — PyInstaller one-folder build for Windows.

## Development status

The current test suite covers local generation, UI responsiveness, playback and WAV export, missing model files, unsupported pronunciation, and normalization of common dates and times. Run it as described in [SETUP.md](SETUP.md); the desktop integration test requires the local model assets.

The portable bundle is approximately 732 MB on the development machine. The exact size depends on the frozen runtime and should be remeasured for each build. No minimum hardware or clean-machine compatibility claim is made yet.
