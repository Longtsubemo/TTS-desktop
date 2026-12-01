"""Render a fixed sentence set with Lilt, transcribe it with local Whisper, report WER.

Dev-only: needs faster-whisper (requirements.eval.txt), which the app does not bundle.
Usage: python eval/pronunciation_eval.py [--whisper small.en] [--out eval/results]
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from num2words import num2words

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.poc.text_normalizer import normalize_english_text  # noqa: E402

ABBREVIATIONS = {"dr": "doctor", "mr": "mister", "mrs": "missus", "ms": "miz", "vs": "versus"}
# Tokens dropped from both sides: "o'clock" is optional in speech ("ten PM"), and
# "and" inside numbers varies ("two hundred and fourteen") without being a mistake.
DROPPED = {"oclock", "and"}
MONTHS = {"jan": "January", "feb": "February", "mar": "March", "apr": "April", "jun": "June", "jul": "July",
          "aug": "August", "sep": "September", "sept": "September", "oct": "October", "nov": "November",
          "dec": "December"}


def _number(value: str) -> str:
    return num2words(Decimal(value)).replace(",", "")


def _money(match: re.Match[str]) -> str:
    dollars = int(match["dollars"].replace(",", ""))
    cents = int(match["cents"] or 0)
    words = []
    if dollars or not cents:
        words.append(f"{num2words(dollars)} dollar{'s' if dollars != 1 else ''}")
    if cents:
        words.append(f"{num2words(cents)} cent{'s' if cents != 1 else ''}")
    return " ".join(words)


def normalize(text: str) -> list[str]:
    """Spell numbers, dates, times and money as words, then compare plain lowercase words.

    The same function is applied to the reference text and to Whisper's output.
    """
    text = text.replace("’", "'")
    # Whisper's spelling conventions: "p.m.", "Jan. 15", and "9.30" for clock times.
    text = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\.", lambda m: MONTHS[m[1].lower()],
                  text, flags=re.IGNORECASE)
    text = re.sub(r"\b(at\s+)(\d{1,2})\.([0-5]\d)\b", r"\1\2:\3", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(\d{1,2})\.([0-5]\d)(?=\s*[ap]m\b)", r"\1:\2", text, flags=re.IGNORECASE)
    text = normalize_english_text(text)
    text = re.sub(r"\$(?P<dollars>\d[\d,]*)(?:\.(?P<cents>\d\d))?", _money, text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: num2words(int(m[1]), to="ordinal"), text)
    text = text.replace("%", " percent ")
    text = re.sub(r"\d+(?:\.\d+)?", lambda m: f" {_number(m[0])} ", text)
    words = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("-", " ")).replace("'", "").split()
    words = " ".join(ABBREVIATIONS.get(word, word) for word in words).split()
    return [word for word in words if word not in DROPPED]


def word_errors(reference: list[str], hypothesis: list[str]) -> int:
    """Levenshtein distance over words (substitutions + deletions + insertions)."""
    previous = list(range(len(hypothesis) + 1))
    for i, ref_word in enumerate(reference, start=1):
        current = [i]
        for j, hyp_word in enumerate(hypothesis, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ref_word != hyp_word)))
        previous = current
    return previous[-1]


def _self_check() -> None:
    assert normalize("On 10/17/2026 at 3:45 PM, Dr. Smith paid $12.50.") == normalize(
        "On October 17th, 2026 at 3:45 p.m., Doctor Smith paid 12 dollars and 50 cents."
    )
    assert normalize("$0.75") == ["seventy", "five", "cents"]
    assert normalize("45,000 people, 21st, 2.5") == "forty five thousand people twenty first two point five".split()
    assert normalize("Doors open at 7.15 p.m.") == normalize("Doors open at 7:15 PM.")
    assert normalize("due Jan. 15, 2026") == normalize("due 2026-01-15")
    assert normalize("The recipe needs 2.5 cups, 4.75 kilograms") == (
        "the recipe needs two point five cups four point seven five kilograms".split())
    assert word_errors("a b c".split(), "a x c d".split()) == 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sentences", type=Path, default=ROOT / "eval" / "pronunciation_sentences.tsv")
    parser.add_argument("--whisper", default="small.en", help="faster-whisper model name")
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "results")
    args = parser.parse_args()
    _self_check()

    from faster_whisper import WhisperModel  # noqa: PLC0415 - dev-only dependency
    import faster_whisper  # noqa: PLC0415

    from engine.poc.generate_misaki import generate_to_wav, warm_up  # noqa: PLC0415

    with args.sentences.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    started = time.perf_counter()
    warm_up()
    asr = WhisperModel(args.whisper, device="cpu", compute_type="int8")
    results = []
    with tempfile.TemporaryDirectory(prefix="lilt-eval-") as temp_dir:
        for row in rows:
            wav = Path(temp_dir) / f"{row['id']}.wav"
            entry = {**row, "status": "ok"}
            try:
                generate_to_wav(text=row["text"], voice=args.voice, speed=1.0, output=wav)
            except Exception as exc:  # noqa: BLE001 - a render failure is a result
                entry.update(status="render_failed", error=str(exc))
                results.append(entry)
                continue
            segments, _ = asr.transcribe(
                str(wav), language="en", beam_size=5, condition_on_previous_text=False
            )
            hypothesis = " ".join(segment.text.strip() for segment in segments)
            reference, heard = normalize(row["text"]), normalize(hypothesis)
            entry.update(
                hypothesis=hypothesis,
                reference_normalized=" ".join(reference),
                hypothesis_normalized=" ".join(heard),
                reference_words=len(reference),
                errors=word_errors(reference, heard),
            )
            results.append(entry)
            print(f"{row['id']}: {entry['errors']} error(s) | {hypothesis}", flush=True)

    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])  # errors, words, sentences, failures
    for entry in results:
        for key in (entry["category"], "ALL"):
            if entry["status"] == "ok":
                totals[key][0] += entry["errors"]
                totals[key][1] += entry["reference_words"]
                totals[key][2] += 1
            else:
                totals[key][3] += 1
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    summary = {
        "date": date.today().isoformat(),
        "commit": commit,
        "whisper_model": args.whisper,
        "whisper_compute_type": "int8 (CPU)",
        "faster_whisper_version": faster_whisper.__version__,
        "voice": args.voice,
        "python": platform.python_version(),
        "seconds": round(time.perf_counter() - started, 1),
        "by_category": {
            key: {"wer": errors / words if words else None, "errors": errors, "reference_words": words,
                  "sentences_scored": scored, "render_failures": failed,
                  "exact_sentences": sum(1 for e in results if e["status"] == "ok" and e["errors"] == 0
                                         and key in (e["category"], "ALL"))}
            for key, (errors, words, scored, failed) in totals.items()
        },
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "pronunciation_results.json").write_text(
        json.dumps({"summary": summary, "sentences": results}, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    lines = [
        "# Pronunciation evaluation (Whisper round trip)",
        "",
        f"{summary['date']} · commit `{commit}` · voice `{args.voice}` · faster-whisper {summary['faster_whisper_version']} "
        f"`{args.whisper}` int8 on CPU · {len(rows)} sentences · {summary['seconds']} s total.",
        "",
        "WER = (substitutions + deletions + insertions) / reference words, after the same normalization on both "
        "sides (numbers, dates, times and money spelled out; punctuation, case, `o'clock` and `and` ignored; "
        "Dr./Mr./Mrs./Ms./vs. expanded). Whisper's own mistakes count too, so this is an upper bound on "
        "mispronunciations. Sentences the strict offline G2P refuses are counted separately, not scored.",
        "",
        "| Category | Sentences scored | Render failures | Reference words | Word errors | WER | Sentences with 0 errors |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    order = ["plain", "numbers", "dates", "times", "currency", "names", "abbreviations", "mixed", "ALL"]
    for key in sorted(summary["by_category"], key=lambda k: order.index(k) if k in order else 99):
        c = summary["by_category"][key]
        wer = f"{c['wer']:.1%}" if c["wer"] is not None else "n/a"
        name = f"**{key}**" if key == "ALL" else key
        lines.append(f"| {name} | {c['sentences_scored']} | {c['render_failures']} | {c['reference_words']} | "
                     f"{c['errors']} | {wer} | {c['exact_sentences']} |")
    lines += ["", "## Sentences with errors or render failures", "",
              "| id | Text | Whisper heard | Errors |", "|---|---|---|---:|"]
    for entry in results:
        if entry["status"] != "ok":
            lines.append(f"| {entry['id']} | {entry['text']} | *render failed: {entry['error']}* | – |")
        elif entry["errors"]:
            lines.append(f"| {entry['id']} | {entry['text']} | {entry['hypothesis']} | {entry['errors']} |")
    (args.out / "PRONUNCIATION_RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    overall = summary["by_category"]["ALL"]
    print(f"WER {overall['wer']:.2%} over {overall['sentences_scored']} sentences; "
          f"{overall['render_failures']} render failure(s); {summary['seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
