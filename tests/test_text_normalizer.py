"""Tests for deterministic date/time text normalization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
VENDOR = ROOT / "engine" / "poc" / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from misaki import en
from engine.poc.text_normalizer import normalize_english_text


class TextNormalizerTest(unittest.TestCase):
    def test_normalizes_common_clock_times(self) -> None:
        self.assertEqual(normalize_english_text("It is 3:45."), "It is three forty-five.")
        self.assertEqual(
            normalize_english_text("Call at 11:30 AM."),
            "Call at eleven thirty AM.",
        )
        self.assertEqual(
            normalize_english_text("Doors open at 12:05 p.m."),
            "Doors open at twelve oh five PM.",
        )
        self.assertEqual(
            normalize_english_text("The train leaves at 17:00."),
            "The train leaves at seventeen o'clock.",
        )

    def test_normalizes_common_date_formats(self) -> None:
        expected = "October seventeenth, twenty twenty-six"
        self.assertEqual(normalize_english_text("10/17/2026"), expected)
        self.assertEqual(normalize_english_text("2026-10-17"), expected)
        self.assertEqual(normalize_english_text("October 17, 2026"), expected)
        self.assertEqual(normalize_english_text("May 6th, 2026"), "May sixth, twenty twenty-six")

    def test_leaves_invalid_or_unsupported_formats_unchanged(self) -> None:
        self.assertEqual(normalize_english_text("13/40/2026"), "13/40/2026")
        self.assertEqual(normalize_english_text("24:30 PM"), "24:30 PM")
        self.assertEqual(normalize_english_text("3:45:30"), "3:45:30")

    def test_normalized_examples_are_pronounceable_offline(self) -> None:
        examples = [
            "It is 3:45.",
            "The meeting is at 11:30 AM on May 6th, 2026.",
            "The invoice is $12.50 due on 10/17/2026.",
            "Version 2.4.1 launches on 2026-10-17.",
        ]
        text = " ".join(normalize_english_text(example) for example in examples)

        def fail_unknown(token):
            raise ValueError(f"No offline pronunciation for {token.text!r}")

        g2p = en.G2P(
            trf=False,
            british=False,
            fallback=fail_unknown,
        )

        phonemes, _ = g2p(text)

        self.assertNotIn(g2p.unk, phonemes)
        with self.assertRaisesRegex(ValueError, "No offline pronunciation"):
            g2p(normalize_english_text("It is 3:45:30."))


if __name__ == "__main__":
    unittest.main()
