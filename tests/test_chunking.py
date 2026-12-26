"""Tests for splitting long text into chunks that fit Kokoro's phoneme limit."""

from __future__ import annotations

import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "engine" / "vendor"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from engine import generate_misaki
from engine.generate_misaki import (
    MAX_PHONEMES,
    MODEL,
    VOICES,
    chunk_phonemes,
    generate_to_wav,
)
from engine.text_normalizer import normalize_english_text

PARAGRAPH = (ROOT / "tests" / "data" / "paragraph_100_words.txt").read_text(encoding="utf-8")
MODEL_ASSETS = MODEL.is_file() and VOICES.is_file()


class ChunkBoundaryTest(unittest.TestCase):
    def test_short_text_is_one_chunk(self) -> None:
        self.assertEqual(chunk_phonemes("həlˈO wˈɜɹld."), ["həlˈO wˈɜɹld."])

    def test_splits_at_sentence_punctuation(self) -> None:
        # The first sentence stays alone; later ones are packed up to the limit.
        self.assertEqual(
            chunk_phonemes("wˈʌn. tˈu! θɹˈi? fˈɔɹ… fˈIv", limit=12),
            ["wˈʌn.", "tˈu! θɹˈi?", "fˈɔɹ… fˈIv"],
        )

    def test_packed_chunks_at_most_double_in_length(self) -> None:
        chunks = chunk_phonemes(" ".join(["aaaaaaaaa."] * 10))
        self.assertEqual([len(chunk) for chunk in chunks], [10, 21, 43, 32])

    def test_splits_after_closing_quote(self) -> None:
        self.assertEqual(chunk_phonemes("“jˈɛs.” nˈO.", limit=7), ["“jˈɛs.”", "nˈO."])

    def test_keeps_sentences_whole_when_they_fit(self) -> None:
        text = "ə " * 100 + "ə."
        self.assertEqual(chunk_phonemes(text), [text.strip()])

    def test_long_sentence_splits_at_clauses_then_words(self) -> None:
        clause = "ab " * 9 + "ab,"  # 30 symbols
        sentence = " ".join([clause] * 4)  # 123 symbols, commas at 30/61/92
        chunks = chunk_phonemes(sentence, limit=64)
        self.assertEqual(chunks, [f"{clause} {clause}", f"{clause} {clause}"])

        no_commas = "abc " * 40  # 159 symbols, no punctuation
        chunks = chunk_phonemes(no_commas, limit=50)
        self.assertTrue(all(len(chunk) <= 50 for chunk in chunks))
        self.assertTrue(all(not chunk.startswith(" ") and not chunk.endswith(" ") for chunk in chunks))
        self.assertEqual(" ".join(chunks), no_commas.strip())

    def test_exact_limit_is_not_split(self) -> None:
        text = "a" * (MAX_PHONEMES - 1) + "."
        self.assertEqual(chunk_phonemes(text), [text])
        with self.assertRaisesRegex(ValueError, "single word"):
            chunk_phonemes("a" * (MAX_PHONEMES + 1))

    def test_empty_input_has_no_chunks(self) -> None:
        self.assertEqual(chunk_phonemes("   "), [])


class LongInputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.g2p = generate_misaki._get_g2p()

    def test_1000_word_input_chunks_within_limit_without_losing_phonemes(self) -> None:
        text = " ".join([PARAGRAPH.strip()] * 10)
        self.assertEqual(len(text.split()), 1000)
        phonemes, _ = self.g2p(normalize_english_text(text))
        phonemes = " ".join(phonemes.split())
        self.assertGreater(len(phonemes), 10 * MAX_PHONEMES)

        chunks = chunk_phonemes(phonemes)

        self.assertEqual(" ".join(chunks), phonemes)
        self.assertTrue(all(0 < len(chunk) <= MAX_PHONEMES for chunk in chunks))
        # 60 sentences, all shorter than the limit: the first stays alone, the rest are packed.
        self.assertEqual(len(chunks), 15)
        self.assertEqual(chunks[0], phonemes[: len(chunks[0])])
        self.assertTrue(chunks[0].endswith("."))

    @unittest.skipUnless(MODEL_ASSETS, "needs the local Kokoro model and voice pack")
    def test_text_over_the_old_limit_renders_as_one_wav(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-chunks-") as temp_dir:
            output = Path(temp_dir) / "long.wav"
            received: list[int] = []
            result = generate_to_wav(
                text=PARAGRAPH,
                voice="af_heart",
                speed=1.0,
                output=output,
                on_chunk=lambda audio: received.append(len(audio)),
            )
            self.assertGreater(result["phonemes"], MAX_PHONEMES)
            self.assertEqual(result["chunks"], 4)
            self.assertEqual(len(received), 4)
            with wave.open(str(output), "rb") as wav_file:
                self.assertEqual(wav_file.getnframes(), sum(received))
                self.assertEqual(wav_file.getframerate(), 24_000)


if __name__ == "__main__":
    unittest.main()
