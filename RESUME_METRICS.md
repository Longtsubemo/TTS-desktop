# Lilt — Resume Metrics

Every number here was counted from the repository or measured in a run on the machine below. Anything not measured is listed under [Not measured yet](#9-not-measured-yet-dont-claim-these).

| | |
|---|---|
| Date measured | 2026-12-02 |
| Commit | `2f435ad4aab729fdc2c8e15625f83976a88ee55b` (`main`) |
| CPU | 11th Gen Intel Core i7-11800H @ 2.30 GHz, 8 cores / 16 threads |
| RAM | 16,889,040,896 bytes (15.7 GiB) |
| GPU present | NVIDIA GeForce RTX 3050 Ti Laptop + Intel UHD (**not used**: inference is CPU-only) |
| OS | Windows 11 Home Single Language, 10.0.26300 |
| Python | 3.13.7 (`.venv-app`, pinned `requirements.desktop.lock.txt`) |

Line counts exclude blank lines. "MB" in RAM and size figures means MiB (2^20 bytes) unless bytes are given.

---

## 1. Project summary

Lilt is an offline Windows desktop text-to-speech app. You type English text, pick a voice and speed, and it creates a WAV on the local CPU, which you can preview and export. There is no network call, account, or telemetry. It turns the text into phonemes with a vendored English-only Misaki G2P and a strict no-fallback policy, then runs Kokoro-82M through ONNX Runtime.

**Stack:** Python 3.13 · PySide6 / Qt 6.10 (Widgets, QtMultimedia, QThread) · ONNX Runtime 1.31 (CPUExecutionProvider) · Kokoro v1.0 ONNX model · Misaki 0.9.4 G2P (vendored subset) · spaCy 3.8 + en_core_web_sm · num2words · NumPy · `wave` (PCM16) · unittest + QtTest · PyInstaller 6.22 · PowerShell build scripts.

## 2. Codebase size

| Area | Files | Non-blank lines |
|---|---:|---:|
| App / UI (`app/main.py`) | 1 | 511 |
| TTS / inference (`engine/poc/generate_misaki.py`, `engine/poc/generate.py`) | 2 | 262 |
| Text normalization (`engine/poc/text_normalizer.py`) | 1 | 70 |
| Tests (`tests/*.py`) | 2 | 260 |
| Packaging / build (`Lilt.spec`, `build_windows.ps1`, `run_app.ps1`) | 3 | 101 |
| **Authored code total** | **9** | **1,204** |
| Docs (`README.md`, `SETUP.md`, `THIRD_PARTY_NOTICES.md`, `assets/models/README.md`, `packaging/README.txt`) | 5 | 129 |
| *Vendored third-party code: Misaki (`engine/poc/vendor/misaki/*.py`), not authored* | *3* | *687* |

Authored Python alone (app + inference + normalization + tests) is 1,103 lines. `engine/poc/generate.py` is an earlier proof-of-concept script; the app does not call it.

## 3. Features (counted)

| Feature | Count / range | Source |
|---|---|---|
| Voices available in the app | **28** English voices: 11 US feminine, 9 US masculine, 4 UK feminine, 4 UK masculine. The voice pack has 54 voices; the app filters to `af/am/bf/bm`. | Counted by loading `voices-v1.0.bin` |
| Speed range (UI) | **0.60× – 1.40×** in 0.05 steps (17 settings) | `QSlider` range 60–140 in `app/main.py` |
| Speed range (engine) | 0.5× – 2.0× accepted by `generate_to_wav` | validation in `generate_misaki.py` |
| Audio export formats | **1**: WAV (mono, 16-bit PCM, 24,000 Hz) | `write_wav`; Save dialog filter `*.wav` |
| Normalization rules (authored) | **4** regex rules: ISO dates (`2026-10-17`), US slash dates (`10/17/2026`), written dates (`October 17, 2026` / `May 6th, 2026`), clock times (24-hour and `AM`/`PM`/`a.m.`/`p.m.`) | `text_normalizer.py` |
| Normalization cases under test | 8 conversions plus 3 invalid inputs that are left unchanged | `tests/test_text_normalizer.py` |
| Max input per render | 510 phonemes (one voice-style vector per token length); longer text is rejected, not split into chunks | `generate_misaki.py` |

Other numbers, currency and abbreviations are handled inside the vendored Misaki library, not by authored rules, so they are not counted here.

## 4. Performance (CPU)

**How it was measured:** each run started a fresh Python process (cold model load) and called the app's own `generate_to_wav` with voice `af_heart`, speed 1.0. Wall time came from `time.perf_counter`. Peak RAM was the process `PeakWorkingSetSize` from Win32 `K32GetProcessMemoryInfo`. Results are the median of 3 runs.

### Test texts

- **~100-word paragraph:** 100 words, 545 characters, 540 phonemes. **It was rejected in all attempts** ("supports up to 510 phonemes per render").
- **Benchmarked text:** the longest whole-sentence prefix of that paragraph that fits, **86 words / 468 characters / 464 phonemes**.
- **~1,000-word text:** the 100-word paragraph repeated 10 times, **1,000 words / 5,459 characters**. **Rejected in 3/3 runs** by the 510-phoneme limit, so no speed figure exists for it.

### Results, 86-word text (3 runs: 9.49 s, 9.56 s, 9.78 s total)

| Metric | Median |
|---|---:|
| Audio produced | 26.825 s (643,800 frames @ 24 kHz) |
| Total generation call (G2P + model load + synthesis + WAV write) | 9.560 s |
| **Real-time factor, end-to-end** (9.560 ÷ 26.825) | **0.356 → 2.81× faster than real time** |
| Synthesis only (ONNX `session.run`) | 7.448 s → RTF 0.278 → **3.60× faster than real time** |
| ONNX model load (`InferenceSession`) | 1.366 s |
| G2P + normalization | 0.661 s |
| Python import of the engine module | 0.769 s |
| Time to first audio | 9.560 s after clicking generate (plus 0.769 s import on first use). There is no streaming: audio becomes available only when the whole render finishes. The model is reloaded on every render. |
| **Peak RAM (working set) during generation** | **1,044.9 MB** (peak commit 1,529.0 MB) |
| Peak RAM in the 1,000-word attempt (before rejection) | 569.1 MB |

### UI responsiveness (3 runs through the real `MainWindow`)

A 20 ms `QTimer` heartbeat ran on the UI thread while the 86-word text was generated by clicking **Create audio**.

| Metric | Median |
|---|---:|
| Generation through the UI (click → `succeeded` signal) | 10.419 s |
| Heartbeat ticks during generation | 520 |
| Typical tick interval | 20.0 ms |
| **Longest UI-thread stall** | **60.6 ms** (runs: 59.3 / 60.6 / 60.6 ms) |
| Dev launch → main window shown (unpackaged) | 0.617 s |

**Verdict: yes.** Generation runs on a background `QThread` (`GenerationWorker`), and the event loop never stalled longer than about 61 ms during a 10.4 s render.

## 5. Packaging

Rebuilt at this commit with `build_windows.ps1` (PyInstaller 6.22.3, one-folder mode). The build took 77 s wall time, including the script's built-in packaged inference self-check, which passed.

| Metric | Measured |
|---|---:|
| Output folder `dist/Lilt` | **728,786,587 bytes (695.0 MB)**, 635 files |
| `Lilt.exe` launcher | 14,929,353 bytes |
| Bundled model + voices (`_internal/assets`) | 353,723,561 bytes |
| Bundled PySide6 / Qt (`_internal/PySide6`) | 118,675,133 bytes |
| Packaged launch → main window visible (3 runs: 1.035 / 0.697 / 0.694 s) | **0.697 s median** |
| Packaged `--verify-bundle`: launch, offline inference of a 6-word sentence, exit (3 runs: 4.07 / 4.04 / 4.06 s) | **4.056 s median** |

The startup numbers are warm-cache launches right after the build. They are not cold boots after a reboot.

**Prerequisites:**
- **Python:** not needed at runtime. The bundle contains its own interpreter.
- **GPU:** not needed. Only `CPUExecutionProvider` is used; `--verify-bundle` checks this.
- **Internet:** not needed by design. The model, voices and spaCy model are bundled, and there are no network calls in the code. Running with the network disconnected was **not** tested.
- **Clean-machine runs** (no VC++ runtime, other Windows builds) were **not** verified.

## 6. Quality and testing

| Metric | Measured |
|---|---|
| Automated tests | **7** (`unittest`): 3 desktop end-to-end/integration, 4 text-normalizer |
| Pass rate | **7/7 passed** in each of 3 runs |
| Suite run time | 13.361 / 13.570 / 13.595 s → **13.570 s median** |
| What they cover | real local inference through the UI, a UI-thread heartbeat during generation, play/pause/seek/volume, WAV format (mono / 16-bit / 24 kHz), WAV export, missing-model error, unsupported-word error, date/time normalization, offline pronounceability |

There is no coverage tool, linter config or CI in the repo.

## 7. Delivery

| Metric | Value |
|---|---|
| Commits | **1** (`2f435ad`, "Add Lilt offline TTS prototype") |
| Timeline (git) | First and last commit are the same: 2026-11-14 01:11 +0530 |

Git history cannot show how long development took, because everything landed in one commit. (Untracked file timestamps start on 2026-10-15, but those are not git evidence and should not be claimed.)

## 8. Suggested resume bullets

- Built **Lilt**, an offline Windows text-to-speech app (PySide6, ONNX Runtime, Kokoro-82M), with **28 English voices**, generating speech **2.8× faster than real time** on a laptop CPU.
- Kept the UI responsive by moving inference to a background **QThread**: the longest UI-thread stall measured was **61 ms** during a 10-second render (20 ms Qt heartbeat).
- Built an offline English pipeline: date/time normalization (**4 rules**), Misaki G2P with strict no-fallback errors, and **16-bit 24 kHz WAV** export, covered by **7 passing automated tests**.
- Packaged it with PyInstaller as a **695 MB** portable folder that needs no Python or GPU, opens its window in **0.7 s**, and runs a self-check of offline inference at build time.

## 9. Not measured yet (don't claim these)

| Not measured | What it would take |
|---|---|
| Speed on ~100-word and ~1,000-word input | The app rejects anything over 510 phonemes (~86 words of plain prose). Add sentence chunking and concatenation, then rerun the same 3-run benchmark on the 100- and 1,000-word texts. |
| Time to first audio with streaming | Stream audio chunk by chunk and measure click → first audible sample. |
| Model reuse / warm render speed | The model is reloaded on every render. Cache the `InferenceSession` and time the second and later renders. |
| Pronunciation accuracy | Build a labeled set (e.g. 200 sentences with numbers, names and abbreviations), have listeners or an ASR round-trip (Whisper WER on the generated audio) score it. |
| Share of real text the app can say without errors | Run a corpus (e.g. 1,000 news sentences) through G2P and count how many hit the "no offline pronunciation" error. |
| MOS / naturalness ratings | A listening test (≥20 raters, 1–5 scale), or an automatic MOS predictor such as UTMOS. |
| Performance on other hardware | Run the same benchmark on a low-end CPU (e.g. 4-core, 8 GB) and record the minimum specs that work. |
| True cold start (after reboot) and clean-machine install | A fresh Windows VM without Python or a VC++ runtime: unzip, launch, time it, check playback and export. |
| Offline operation of the packaged build | Disconnect the network or block the exe in the firewall, then run `--verify-bundle` and a GUI render. |
| Installer / compressed download size | Zip or build an installer (e.g. Inno Setup) and measure the file. |
| Test coverage % | `coverage run -m unittest discover -s tests` and then `coverage report`. |
| Users, downloads, stars | Nothing is published yet. Release it (GitHub Releases), then use the download counts and analytics. |
| Development time | Git has a single commit. Commit incrementally from now on for a real timeline. |
