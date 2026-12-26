# Lilt

**[Try Lilt in your browser](https://portfolio-ce1.pages.dev/lilt/)**: a slower web version of the desktop app, with nothing to install.

Lilt is an offline Windows text-to-speech desktop prototype. It turns English text into speech (WAV, MP3 or FLAC) using a local Kokoro ONNX model and a vendored English-only Misaki pronunciation component. Text processing and speech generation run on the user's computer; the app has no account, hosted API, or telemetry path.

> **Status:** development prototype. The portable folder and the installer build and pass an offline inference check on the development PC and in GitHub Actions (windows-latest). It has not yet been verified on a clean Windows machine, and it is not ready for paid distribution.

![Lilt typing a passage, creating audio and playing it back](docs/demo/lilt-demo.gif)

**[Watch the demo with sound (MP4)](https://github.com/Longtsubemo/TTS-desktop/releases/download/v0.1.0/lilt-demo.mp4)**

## Download

Get the latest build from [Releases](https://github.com/Longtsubemo/TTS-desktop/releases/latest). It runs on Windows 10 or 11 (x64), with no Python, GPU or internet connection needed.

- **`Lilt-setup-x64.exe`**: installer, about 385 MB. It installs for the current user only, so there's no admin prompt.
- **`Lilt-windows-x64.zip`**: portable folder, about 416 MB. Unzip it and run `Lilt.exe`.

The installer isn't code-signed yet, so Windows SmartScreen may show "Windows protected your PC". Choose **More info → Run anyway**.

## Features

- PySide6 desktop interface with English voice selection and speaking-speed control.
- Offline generation through ONNX Runtime on CPU.
- Streaming preview: the first sentence starts playing while later sentences are still generating.
- WAV preview with play, pause, stop, seek, and volume controls.
- Export as WAV, MP3 or FLAC.
- Windows installer (per user, no admin prompt) as well as a portable zip.
- Offline expansion of common clock times and date formats.
- Words missing from the offline dictionary are spelled out letter by letter and listed after each render; a user pronunciation dictionary (**Pronunciations…**) fixes them. There is no online or eSpeak fallback.
- The model loads in the background once you start typing, so an idle window uses about 130 MB.

## Current limitations

- English only. Long text is split into chunks of up to 510 phonemes. The first sentence is rendered alone so audio starts fast; later sentences are packed together, each chunk at most twice the previous one, which sounds more natural than one sentence at a time. Long sentences break at commas, then between words; chunks are joined with a 0.15 s pause.
- The model and voice pack are large downloads and are not stored in this Git repository. Follow [SETUP.md](SETUP.md) to get them.
- Clean-machine startup, playback, and export still need verification. The installer is not code-signed, so Windows SmartScreen will warn on first run.
- Names the dictionary doesn't know are spelled out until you add them to the pronunciation dictionary.
- Licensing and speaker-provenance work remains before commercial distribution. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [the model notes](assets/models/README.md).

## Getting started

See the [Windows setup guide](SETUP.md) for Python setup, model downloads, hash checks, launch, tests, and portable packaging.

For a quick launch after setup:

```powershell
.\run_app.ps1
```

## Project layout

- `app/` — PySide6 desktop application.
- `engine/` — direct Misaki-to-Kokoro ONNX inference and text normalization.
- `engine/vendor/misaki/` — small English-only Misaki source subset and its notices.
- `assets/models/` — model download instructions and SHA-256 checksums; model binaries are downloaded separately.
- `tests/` — engine, chunking, offline, pronunciation-dictionary and desktop flow tests.
- `eval/` — Whisper round-trip pronunciation evaluation (dev-only).
- `build_windows.ps1`, `Lilt.spec`, `packaging/Lilt.iss` — PyInstaller one-folder build, zip and Inno Setup installer.

## Development status

The test suite (30 tests) covers local generation, sentence chunking, model caching, streaming playback, UI responsiveness, WAV/MP3/FLAC export, the pronunciation dictionary, missing model files, a socket-blocked offline render, and normalization of common dates and times. GitHub Actions runs it on windows-latest and then builds and verifies the bundle. Run it as described in [SETUP.md](SETUP.md); the desktop integration test requires the local model assets.

The portable folder is about 571 MB (415.8 MB zipped; the installer is 384.8 MB) on the development machine. The exact size depends on the frozen runtime and should be remeasured for each build. No minimum hardware or clean-machine compatibility claim is made yet.

## License

Lilt's own code is released under the [MIT License](LICENSE). This covers everything in the repository except the vendored Misaki subset in `engine/vendor/misaki/` (Apache-2.0) and the third-party components the app depends on or bundles. Those include the Kokoro model and voices, PySide6/Qt, spaCy, ONNX Runtime, num2words and libsndfile, and each keeps its own license. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
