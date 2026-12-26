# Lilt — Resume Metrics

Every number here was counted from the repository or measured in a run on the machine below. Anything not measured is listed under [Not measured yet](#9-not-measured-yet-dont-claim-these). The baseline version of this file is in git at commit `c8a2978`.

| | Before | After |
|---|---|---|
| Commit measured | `2f435ad` (baseline file committed as `c8a2978`) | `f41a9eda4421c637ca2c5bd036a04608918df869` (branch `lilt-improvements`) |
| Date | 2026-12-02 | 2026-12-02 |

**Machine for all runs:** 11th Gen Intel Core i7-11800H @ 2.30 GHz (8 cores / 16 threads), 16,889,040,896 bytes RAM (15.7 GiB), Windows 11 Home Single Language 10.0.26300, Python 3.13.7. There is an NVIDIA RTX 3050 Ti Laptop GPU, but **it is not used**: inference is CPU-only (`CPUExecutionProvider`).

Line counts exclude blank lines. "MB" in RAM and size figures means MiB (2^20 bytes) unless bytes are given.

---

## Before → After

All runs use the same method as the baseline: a fresh Python process per run, `time.perf_counter`, the Win32 `PeakWorkingSetSize`, voice `af_heart`, speed 1.0, and the median of 3 runs. "Warm" means a second render in the same process. The real-time factor (RTF) is each run's generation time ÷ its own audio length.

| Metric | Before | After |
|---|---|---|
| **~100-word paragraph** (100 words, 545 chars) | **Rejected** (540 phonemes > 510 limit) | **Renders**: 6 chunks, 34.875 s audio. Cold 9.693 s (RTF 0.278, **3.60× real time**); warm 7.680 s (RTF 0.220, **4.54×**) |
| **1,000-word text** (the paragraph ×10, 5,459 chars) | **Rejected** in 3/3 runs | **Renders**: 60 chunks, 350.1 s audio. Cold 81.47 s (RTF 0.233, **4.30×**); warm 78.64 s (RTF 0.225, **4.45×**) |
| End-to-end RTF, 86-word text (the longest the old build accepted) | 0.356 → **2.81×** real time (9.560 s for 26.825 s audio) | Cold 0.288 → **3.47×** (8.540 s for 29.650 s audio); warm 0.220 → **4.54×** (6.525 s) |
| Warm render time (86 words) | No cache: every render repeated the 1.37 s model load and G2P setup. A separate warm measurement was not taken. | **6.525 s**: model load 0.0004 s, G2P 0.009 s |
| Model load per render | 1.366 s, every render | 1.340 s once (cold), then 0.0004 s. The app also preloads it on a background thread at startup; warm-up finishes 3.70 s after launch. |
| **Time to first audio** (in the app, 100-word text) | The first sound was only possible after the whole render: **10.419 s** click → render done for the 86-word text, and then the user had to press Play | **0.919 s** click → audible (sink has played samples), 0.889 s to the first chunk. 1,000 words: **0.958 s** |
| Time to first audio (engine only, 100 words) | n/a (rejected); 86 words: 9.560 s, whole render | First chunk 0.778 s warm / 2.881 s cold |
| **Peak RAM** during generation | 1,044.9 MB (86 words) | **705.7 MB** (86 words, cold); 708.4 MB (100 words); 897.1 MB (1,000 words) |
| Longest UI-thread stall during generation | 60.6 ms (86 words) | **21.6 ms** (100 words); 24.3 ms (1,000 words, 79.7 s render with live playback) |
| Portable folder `dist/Lilt` | 728,786,587 bytes (695.0 MB), 635 files | **568,129,624 bytes (541.8 MB), 323 files (−22.0%)** |
| Zip of `dist/Lilt` | Not measured originally. A rebuild of the baseline commit today (728,972,596-byte folder) zips to **461,627,048 bytes (440.2 MB)**. | **414,708,646 bytes (395.5 MB), −10.2%** |
| Automated tests | 7, all passing, 13.570 s | **21**, all passing in 3/3 runs, 35.745 s median (35.502 / 35.829 / 35.745 s) |
| Pronunciation WER (Whisper round trip) | Not measured | **0.50%** (4 word errors / 793 words, 94 sentences). 6 of 100 sentences can't be rendered (unknown names). |
| Network calls during a cold render | Not measured | **0** (`scripts/offline_check.py`, every socket entry point blocked) |
| Authored code (non-blank lines) | 1,204 | 2,098 |

Two side effects are worth knowing:
- **Longer audio for the same text.** The 86-word text produces 29.650 s of audio instead of 26.825 s, because each sentence is now synthesized separately and joined with a 0.15 s pause.
- **More memory at idle.** The app holds the model in memory from startup. The packaged app's working set was 645.7 MB 6 s after launch. The baseline's 131.5 MB was read at the moment its window appeared, before any model load, so the two figures don't compare like for like.

---

## Follow-up round (branch `lilt-followups`, 2026-12-02, same machine)

| Metric | Before (`lilt-improvements`) | After (`lilt-followups`) |
|---|---|---|
| Unknown words | Render fails with an error | Spelled out letter by letter and listed in the status line; a user pronunciation dictionary (`word = respelling` or `word = /phonemes/`) overrides them |
| Eval render failures (100 sentences) | 6 | **0** |
| Eval WER | 0.50% over the 94 sentences that rendered | **2.36%** (20 word errors / 849 words) over all 100. 15 of the 20 errors are in the 4 sentences with spelled-out names (Chen, Priya, Dickinson, Patel), which Whisper hears as letters |
| Idle window working set, 10 s after a dev launch (median of 3: 130 / 131 / 132 vs 699 / 699 / 700 MB) | **699 MB** (model loaded at launch) | **131 MB** (model loads in the background on the first keystroke) |
| Export formats | 1 (WAV) | **3** (WAV, MP3, FLAC via libsndfile 1.2.2) |
| Live time display while streaming | None | Elapsed / created-so-far, updated every 100 ms |
| Portable folder | 568,129,624 bytes, 323 files | 570,737,849 bytes, 326 files (+2.4 MB libsndfile) |
| Zip | 414,708,646 bytes | 415,820,635 bytes (local); 416,588,014 bytes on the CI runner |
| Installer | None | **384,814,054 bytes** (Inno Setup 6.7.3, LZMA2 solid, per-user). The build installs it silently, runs `--verify-bundle` on the installed app and uninstalls: passed |
| Automated tests | 21 | **30**, all passing locally (29 before the chunk-packing test was added) |
| CI | Tests only | Run `46935136481` on windows-latest at `b060bf4`: 30 ran, 28 passed, 2 skipped (no audio device on the runner). It then built the bundle, which passed `--verify-bundle`, and built the installer, which passed the install / verify / uninstall check |

**Packing sentences into bigger chunks (adopted after a listening test).** The first sentence stays alone so audio starts fast. Later sentences are packed together, and each chunk is at most twice as long as the one before it. Medians of 3 warm renders:

| Text | One sentence per chunk | Packed | Change |
|---|---|---|---|
| 100 words | 6 chunks, 7.16 s for 34.9 s of audio | 4 chunks, 8.33 s for 34.2 s of audio | 4.87× → 4.11× real time |
| 1,000 words | 60 chunks, 80.50 s for 350.1 s of audio | 15 chunks, 90.77 s for 318.2 s of audio | 4.35× → 3.51× real time |

- **First audio:** about the same, 0.73 → 0.81 s (100 words) and 0.86 → 0.88 s (1,000 words).
- **Playback gaps:** none in either version (each chunk was ready before the audio before it ran out).
- **Trade-off:** packing renders more slowly, and the model reads the packed text about 10% faster.
- **Listening test:** the packed version was chosen as more natural in a single-listener A/B comparison (the developer). This is not a MOS score. The samples are in `build/chunk-samples/` (not in git).

The 4.30× figure for 1,000 words in the table above and in section 4 was measured with one sentence per chunk.

---

## First public release (v0.1.0, 2026-12-14)

| Item | Measured |
|---|---|
| Release | [v0.1.0](https://github.com/Longtsubemo/TTS-desktop/releases/tag/v0.1.0), published 2026-12-14 08:30 UTC from `7609cbc`. It's a full release, not a pre-release, so `releases/latest` points to it |
| `Lilt-setup-x64.exe` | 384,826,828 bytes. Rebuilt from `b060bf4`; the build's silent install / `--verify-bundle` / uninstall check passed |
| `Lilt-windows-x64.zip` | 415,818,913 bytes |
| `lilt-demo.mp4` | 391,906 bytes, 23.1 s, 1524×1000 H.264 + AAC, with the generated voice as the audio track |
| README media | `docs/demo/lilt-demo.gif`: 74,506 bytes, 9 s, 820×538, 10 fps. `docs/demo/screenshot.png`: 66,555 bytes |
| How the demo was made | `scripts/record_demo.py` drives the real app window: it types a 35-word passage, clicks **Create audio** and lets the live stream play. It captures frames with `QWidget.grab()` at 15 fps with their real timestamps, and ffmpeg adds the rendered WAV at the moment the first chunk arrived. No screen recorder is used. In the recording the voice is audible from 5.4 s; most of that is the scripted typing before the click |
| License | Lilt's own code is MIT from `a0a7c94` (after the v0.1.0 tag). Vendored and third-party parts keep their own licenses |
| Downloads | At publication: installer 1, zip 1, video 2; 0 stars, 0 forks. These counts include the developer's own checks, so they are **not** user numbers yet |

---

## 1. Project summary

Lilt is an offline Windows desktop text-to-speech app. You type English text of any length and pick one of 28 voices and a speed. It speaks the first sentence within about a second, keeps generating the rest on the local CPU, and exports WAV, MP3 or FLAC. It ships as a per-user installer and a portable zip on GitHub Releases. It makes no network calls; a socket-blocked test checks this. It turns text into phonemes with a vendored English-only Misaki G2P. Words missing from its lexicon are spelled out letter by letter (no online or eSpeak fallback), and a user pronunciation dictionary can override them. It packs whole sentences into chunks that fit Kokoro's 510-phoneme limit (the first sentence alone, so audio starts fast), and runs Kokoro-82M through ONNX Runtime.

**Stack:**
- **App and UI:** Python 3.13, PySide6 / Qt 6.10 (Widgets, QtMultimedia `QMediaPlayer` + `QAudioSink`, QThread).
- **Speech pipeline:** ONNX Runtime 1.31 (CPUExecutionProvider), Kokoro v1.0 ONNX, Misaki 0.9.4 (vendored subset), spaCy 3.8 + en_core_web_sm, num2words, NumPy, `wave`.
- **Testing and CI:** unittest + QtTest, GitHub Actions (windows-latest).
- **Packaging:** PyInstaller 6.22, Inno Setup 6.7 installer, GitHub Releases.
- **Audio export:** soundfile 0.14 / libsndfile 1.2.2 (MP3, FLAC).
- **Dev-only evaluation:** faster-whisper 1.2.1.

## 2. Codebase size (after)

| Area | Files | Non-blank lines (before → after) |
|---|---:|---:|
| App / UI (`app/main.py`) | 1 | 511 → 701 |
| TTS / inference (`engine/poc/generate_misaki.py`, `engine/poc/generate.py`) | 2 | 262 → 334 |
| Text normalization (`engine/poc/text_normalizer.py`) | 1 | 70 → 70 |
| Tests (`tests/*.py`) | 5 (was 2) | 260 → 523 |
| Packaging / build (`Lilt.spec`, `build_windows.ps1`, `run_app.ps1`, `packaging/size_report.py`) | 4 (was 3) | 101 → 185 |
| CI, offline check, eval (`.github/workflows/tests.yml`, `scripts/offline_check.py`, `eval/pronunciation_eval.py`) | 3 (new) | 0 → 285 |
| **Authored total** | **16** | **1,204 → 2,098** |
| *Vendored Misaki (not authored)* | *3* | *687 (unchanged)* |

## 3. Features (counted)

| Feature | Count / range |
|---|---|
| Voices | **28** English voices (11 US feminine, 9 US masculine, 4 UK feminine, 4 UK masculine); the packaged voice pack now holds only these 28 |
| Speed range | UI 0.60×–1.40× in 0.05 steps (17 settings); engine accepts 0.5–2.0 |
| Export formats | **3**: WAV (mono, 16-bit PCM, 24,000 Hz), MP3 and FLAC (follow-up round; was 1) |
| Normalization rules (authored) | **4** (ISO dates, US slash dates, written dates, clock times incl. AM/PM) |
| Input length | **No limit.** Chunks of ≤510 phonemes split at sentence ends, then clause punctuation, then between words. Before: 510 phonemes, longer text rejected. |
| Streaming | The first chunk plays while later chunks generate; pause/stop/volume work during the stream; seeking hands over to the full-WAV player |

## 4. Performance (after)

All figures are in the Before → After table. Raw medians and per-run values:

| Text | Mode | Total (runs) | Audio | RTF | × real time | First chunk | Peak RAM |
|---|---|---|---:|---:|---:|---:|---:|
| 86 words / 464 phonemes / 5 chunks | cold | 8.540 s (9.047, 8.523, 8.540) | 29.650 s | 0.288 | 3.47× | 2.819 s | 705.7 MB |
| | warm | 6.525 s (7.110, 6.472, 6.525) | 29.650 s | 0.220 | 4.54× | 0.820 s | 777.5 MB |
| 100 words / 540 phonemes / 6 chunks | cold | 9.693 s (9.575, 10.142, 9.693) | 34.875 s | 0.278 | 3.60× | 2.881 s | 708.4 MB |
| | warm | 7.680 s (7.645, 7.680, 8.325) | 34.875 s | 0.220 | 4.54× | 0.778 s | 780.3 MB |
| 1,000 words / 5,409 phonemes / 60 chunks | cold | 81.47 s (81.91, 81.47, 80.75) | 350.1 s | 0.233 | 4.30× | 3.067 s | 897.1 MB |
| | warm | 78.64 s (80.31, 78.64, 77.61) | 350.1 s | 0.225 | 4.45× | 0.895 s | 897.3 MB |

The cold breakdown for 100 words is G2P 0.713 s, model load 1.348 s and synthesis 7.623 s. The engine import took 0.826 s.

**In the app** (3 runs each, warm-up finished before the click; a 20 ms `QTimer` heartbeat on the UI thread):

| Text | Click → first chunk | Click → audible | Render time | Longest UI stall |
|---|---:|---:|---:|---:|
| 100 words | 0.889 s | 0.919 s | 7.690 s | 21.6 ms |
| 1,000 words | 0.934 s | 0.958 s | 79.66 s | 24.3 ms |

The dev launch shows the window in 0.657 s, and the background warm-up finishes 3.70 s after launch.

**A regression caught by this benchmark.** The first post-streaming build stalled the UI for about 646 ms when the first chunk arrived, because `QAudioSink.start()` opens WASAPI on the UI thread. Moving the sink to its own thread (commit `ef27d8f`) brought the stall to 21.6 ms. Opening it at the click instead of at the first chunk (`f41a9ed`) cut click → audible from 1.399 s to 0.919 s.

## 5. Packaging (after)

`build_windows.ps1` rebuilt the bundle at `f41a9ed` in 96 s wall time, including `--verify-bundle` and the zip.

| Metric | Measured |
|---|---|
| `dist/Lilt` | 568,129,624 bytes (541.8 MB), 323 files |
| `dist/Lilt-windows-x64.zip` | 414,708,646 bytes (395.5 MB) |
| Packaged launch → window (1.045 / 0.764 / 0.848 s) | **0.848 s median** (baseline 0.697 s; the background warm-up now starts at launch) |
| `--verify-bundle` (5.086 / 5.025 / 5.056 s) | **5.056 s median**. Not comparable to the baseline's 4.056 s: it now also checks the voice count, the media backend opening the WAV, and the streaming sink. |

**Where the space goes, by component** (`packaging/size_report.py`; details and the removal list are in [packaging/SIZE_REPORT.md](packaging/SIZE_REPORT.md)):

| Component | Bytes | Share |
|---|---:|---:|
| Kokoro model | 325,505,369 | 57.3% |
| Qt / PySide6 | 65,910,416 | 11.6% |
| spaCy + en_core_web_sm + thinc/blis | 54,165,299 | 9.5% |
| ONNX Runtime | 39,308,752 | 6.9% |
| Everything else | 83,239,788 | 14.7% |

Removed:
- Cython sources: 86,347,490 bytes.
- Software OpenGL: 20,639,544 bytes.
- Unused Qt DLLs: 21,648,120 bytes.
- Unused Qt plugins: 4,397,464 bytes.
- Qt translations: 7,025,989 bytes.
- Qt's OpenSSL: 6,817,592 bytes.
- Non-English voices: 13,584,714 bytes.

FFmpeg was kept: with the Windows Media Foundation backend, a seek right after play/pause was dropped while the media was still loading, and the existing desktop test failed.

**Prerequisites:**
- **Python:** not needed.
- **GPU:** not needed.
- **Internet:** not needed. A cold render made 0 network attempts with sockets blocked, measured in the dev environment.
- **Clean machine:** still not verified.

## 6. Quality and testing (after)

| Metric | Measured |
|---|---|
| Automated tests | **21**: 9 chunking (7 boundary, 2 long-input), 5 desktop (UI flow, streaming, stream end, missing model, unknown word), 1 engine cache, 2 offline, 4 normalizer |
| Pass rate | 21/21 in 3/3 runs, 0 skipped on this machine |
| Suite time | 35.745 s median (35.502 / 35.829 / 35.745 s). Before: 7 tests, 13.570 s. |
| Without the model (CI fallback) | Measured locally by hiding the model: 21 ran, **7 skipped**, all passed (3.067 s). The skipped tests are `test_text_over_the_old_limit_renders_as_one_wav`, `test_first_chunk_plays_while_later_chunks_generate`, `test_generate_preview_and_export_wav_without_blocking_ui`, `test_live_stream_ends_by_itself_and_hands_controls_to_the_player`, `test_unsupported_pronunciation_is_shown_as_a_desktop_error`, `test_session_is_created_once_and_reused_by_renders` and `test_cold_render_with_sockets_blocked`. |
| CI | `.github/workflows/tests.yml` (windows-latest, Python 3.13). It downloads and checksums the model, caches it, and lets model tests skip if the download fails. **It hasn't run on GitHub yet**, because the branch isn't pushed. |
| Pronunciation | [eval/results/PRONUNCIATION_RESULTS.md](eval/results/PRONUNCIATION_RESULTS.md): 100 sentences, faster-whisper `small.en` int8 on CPU, 235.9 s. **WER 0.50%** over 94 rendered sentences: 0% for plain, numbers, dates, currency, abbreviations and mixed; 4.3% for times (Whisper wrote "2345" for 23:45); 1.3% for names ("Ana" for Anna). **6 render failures**: Chen ×2, Priya, Lucas, Dickinson, Patel. The first run with a weaker normalizer scored 5.04%; see [eval/README.md](eval/README.md). |

## 7. Delivery

| Metric | Value |
|---|---|
| Commits | **24** total: 1 original, 12 on `lilt-improvements` (PR #1), and 11 on `lilt-followups` (PR #2, `8607f0f` … `a0a7c94`) |
| Timeline (git) | First commit 2026-11-14 01:11 +0530. The improvements round ran 2026-12-02 03:50 → 04:56 +0530. The follow-up round ran 2026-12-02 22:33 → 23:26 +0530. The release commits are from 2026-12-14 13:57 and 14:25 +0530. |
| Pull requests | 2 open, neither merged yet. CI is green on both |
| Release | v0.1.0 on GitHub Releases: installer, portable zip and demo video |

## 8. Suggested resume bullets

- Built **Lilt**, an offline Windows text-to-speech app (PySide6, ONNX Runtime, Kokoro-82M) that narrates 1,000-word documents **3.5× faster than real time** on a laptop CPU.
- Cut time-to-first-audio from **10.4 s to 0.92 s** by streaming sentence chunks through a threaded `QAudioSink` during generation, with UI stalls held under **25 ms**.
- Shrank the PyInstaller bundle **22% (729 → 568 MB)** and peak RAM **32% (1,045 → 706 MB)** by pruning unused Qt modules and sources, and by chunked inference.
- Grew the test suite from **7 to 30 tests**, with GitHub Actions building and verifying the Windows bundle. Proved **zero network calls** with a socket-blocked test, and measured pronunciation with a local Whisper round-trip evaluation (**2.4% WER** over 100 sentences, 0 render failures).
- Cut idle memory **81% (699 → 131 MB)** by loading the model on the first keystroke, and shipped a **385 MB** per-user Inno Setup installer with WAV/MP3/FLAC export.
- Published **v0.1.0** on GitHub Releases with an installer, a portable zip and a scripted demo video. The demo is recorded by driving the real app, so it can be re-recorded after UI changes.

## 9. Not measured yet (don't claim these)

| Not measured | What it would take |
|---|---|
| Audio quality at chunk boundaries | A listening test, or a MOS predictor such as UTMOS, comparing chunked vs single-render audio for the same text. |
| MOS / naturalness | A listening test (≥20 raters, 1–5 scale), or UTMOS over the eval set. |
| WER for other voices and speeds | Run `eval/pronunciation_eval.py --voice <id>` for each of the 28 voices, and at 0.6× / 1.4×. |
| Pronunciation coverage of real text | Run a large corpus (e.g. 1,000 news sentences) through G2P and count spelled-out words. The 100-sentence set had 6 sentences with spelled-out names. |
| Offline proof for the packaged exe | `offline_check.py` runs in the dev environment. Block `Lilt.exe` in Windows Firewall, or run it in a VM with no network, then run `--verify-bundle` and a GUI render. |
| Performance on other hardware | Rerun the benchmarks on a low-end CPU (e.g. 4 cores, 8 GB) to set minimum specs. |
| True cold start and clean-machine install | A fresh Windows VM without Python or a VC++ runtime: unzip, launch after a reboot, and time it. |
| Idle RAM of the packaged exe | The 699 → 131 MB figure is from a dev launch. Sample `Lilt.exe` 10 s after launch for both versions. |
| Test coverage % | `coverage run -m unittest discover -s tests` and then `coverage report`. |
| Installer on a clean machine | Install `Lilt-setup-x64.exe` on a fresh Windows VM, including the SmartScreen prompt for an unsigned installer. |
| Users, downloads, stars | v0.1.0 is published, but the counts at publication (installer 1, zip 1) are the developer's own checks. Re-read them in a few weeks: `gh release view v0.1.0 --json assets`. |
