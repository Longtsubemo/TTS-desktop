# Pronunciation evaluation

`pronunciation_eval.py` renders the 100 sentences in `pronunciation_sentences.tsv` (plain text, numbers, dates, times, currency, names, abbreviations, mixed) with Lilt, transcribes each WAV with a local faster-whisper model, and reports word error rate after normalizing both sides the same way. Results are in [`results/`](results/PRONUNCIATION_RESULTS.md).

Whisper is a **dev-only** dependency. It lives in its own virtual environment and is not part of the app or the PyInstaller bundle:

```powershell
py -3.13 -m venv .venv-eval
.venv-eval\Scripts\python.exe -m pip install -r requirements.eval.txt
.venv-eval\Scripts\python.exe eval\pronunciation_eval.py            # small.en by default
.venv-eval\Scripts\python.exe eval\pronunciation_eval.py --whisper base.en
```

The first run downloads the Whisper model from Hugging Face. Rendering itself stays offline.

## How to read the numbers

- WER counts Whisper's own mistakes too, so it is an upper bound on mispronunciations. Spelling differences that the normalizer doesn't cover count as errors too. For example, "2345" for "23:45" counts as 3 errors.
- Words missing from the offline lexicon are spelled out letter by letter, so names like "Chen" or "Patel" score as errors (Whisper hears "C.H.E.N."). Before spell-out was added, those 6 sentences failed to render and were left out, which is why the earlier 0.50% covered only 94 sentences. Sentences that still cannot be rendered (letters the lexicon cannot spell) are reported as render failures, not scored.
- **Normalizer history:** the first run (2026-12-02, same commit and model) scored **5.04% WER**. Most of those errors were Whisper writing clock times as `9.30`, writing `p.m.` (split into two tokens), and abbreviating `Jan.`. The normalizer now maps these forms for both reference and hypothesis, with self-checks in `_self_check()`. The rerun scored **0.50% WER**. No audio or app code changed between the two runs.
