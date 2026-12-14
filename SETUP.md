# Windows setup guide

This guide sets up the Lilt development app from a fresh clone. The model and voice files are downloaded separately because they are large and are not committed to GitHub.

## Requirements

- Windows 10 or 11, x64.
- Python 3.13 (the development environment was Python 3.13.7).
- Git and PowerShell.
- About 360 MB for the model and voice files, plus disk space for Python dependencies and the optional portable build.

Clean-machine support has not yet been verified; these are development setup instructions, not a finalized system-requirements claim.

## 1. Clone the repository

```powershell
git clone https://github.com/Longtsubemo/TTS-desktop.git
cd TTS-desktop
```

## 2. Create the Python environment

The environment is created without pip so the locked dependencies can be installed by the system pip using its `--python` option:

```powershell
py -3.13 -m venv --without-pip .venv-app
pip --python .venv-app\Scripts\python.exe install -r requirements.desktop.lock.txt
```

If the `pip` command is not on `PATH`, install Python 3.13 with its pip launcher or run the equivalent `pip.exe` from that Python installation's `Scripts` directory.

## 3. Download the local model and voice pack

From the repository root, run:

```powershell
Invoke-WebRequest `
  -Uri 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx' `
  -OutFile 'assets/models/kokoro-v1.0.onnx'
Invoke-WebRequest `
  -Uri 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin' `
  -OutFile 'assets/models/voices-v1.0.bin'
```

Check each download against [`assets/models/SHA256SUMS.txt`](assets/models/SHA256SUMS.txt):

```powershell
Get-FileHash assets\models\kokoro-v1.0.onnx -Algorithm SHA256
Get-FileHash assets\models\voices-v1.0.bin -Algorithm SHA256
```

The expected hashes are pinned in that file. The downloads are not needed for Git clone itself, but are required to run generation and the full desktop integration tests.

## 4. Launch Lilt

```powershell
.\run_app.ps1
```

Enter English text, select a voice and speed, then choose **Create audio**. The app stores its preview under the current user's local application data directory. Use **Save audio** to export WAV, MP3 or FLAC. If the status line says a word was spelled out, choose **Pronunciations…** and add a line such as `Priya = pree uh` or `Priya = /pɹˈijə/`; it applies from the next render.

## 5. Run tests

```powershell
.\.venv-app\Scripts\python.exe -m unittest discover -s tests -v
```

The suite exercises offline generation, streaming and playback controls, WAV/MP3/FLAC export and the pronunciation dictionary. It also checks missing-model errors and renders once with network sockets blocked. Streaming tests skip when there is no audio output device. Temporary test audio is written outside the repository.

## 6. Build the portable folder and installer (optional)

Install the pinned build tools and create the one-folder bundle:

```powershell
pip --python .venv-app\Scripts\python.exe install -r requirements.build.txt
.\build_windows.ps1
```

The result is `dist\Lilt\Lilt.exe` with the model, voices, pronunciation data, Python runtime, Qt, and dependencies alongside it. The script runs an offline inference check on the bundle and zips it to `dist\Lilt-windows-x64.zip`. If Inno Setup 6 is installed (`winget install JRSoftware.InnoSetup`), it also builds `dist\Lilt-setup-x64.exe`, installs it silently to a temp folder, checks the installed app and uninstalls it. Clean-machine operation and offline deployment still need separate verification.

## Notes on assets and licensing

- The model and voice pack are excluded from Git because of their size. Their sources, hashes, and current license research are documented in [`assets/models/README.md`](assets/models/README.md).
- [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) is a preliminary inventory, not a complete release notice bundle.
- Voice-source provenance and the exact Qt/LGPL distribution requirements remain to be reviewed before commercial distribution. Do not treat this prototype setup as a release approval.
