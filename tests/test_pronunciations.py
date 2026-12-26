"""Unknown words are spelled out; the user dictionary overrides how words are said."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.generate_misaki import MODEL, VOICES, apply_pronunciations, generate_to_wav, load_pronunciations


class DictionaryTest(unittest.TestCase):
    def test_load_skips_comments_and_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "pronunciations.txt"
            path.write_text("# header\n\nPriya = pree yah  # a name\nLilt = /lˈɪlt/\n", encoding="utf-8")
            self.assertEqual(load_pronunciations(path), {"Priya": "pree yah", "Lilt": "/lˈɪlt/"})
            self.assertEqual(load_pronunciations(Path(temp_dir) / "missing.txt"), {})

    def test_load_rejects_a_line_without_equals(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "pronunciations.txt"
            path.write_text("Priya pree yah\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 1"):
                load_pronunciations(path)

    def test_apply_replaces_whole_words_in_any_case(self) -> None:
        entries = {"Priya": "pree yah", "Lilt": "/lˈɪlt/"}
        self.assertEqual(
            apply_pronunciations("PRIYA likes Lilt, not Lilting or Priyanka.", entries),
            "pree yah likes [Lilt](/lˈɪlt/), not Lilting or Priyanka.",
        )


@unittest.skipUnless(MODEL.is_file() and VOICES.is_file(), "needs the local Kokoro model and voice pack")
class SpellOutTest(unittest.TestCase):
    def render(self, text: str, pronunciations: dict[str, str] | None = None) -> dict:
        with tempfile.TemporaryDirectory() as temp_dir:
            return generate_to_wav(text, "af_heart", 1.0, Path(temp_dir) / "a.wav", pronunciations=pronunciations)

    def test_unknown_words_are_spelled_and_reported(self) -> None:
        result = self.render("Priya met Zoë at noon.")
        self.assertEqual(result["spelled_out"], ["Priya", "Zoë"])
        self.assertGreater(result["frames"], 0)

    def test_dictionary_entry_avoids_spelling(self) -> None:
        result = self.render("Priya met Zoë at noon.", {"Priya": "/pɹˈijə/", "Zoë": "Joey"})
        self.assertEqual(result["spelled_out"], [])

    def test_letters_without_a_spelling_still_fail_clearly(self) -> None:
        with self.assertRaisesRegex(ValueError, "Add it to your pronunciation dictionary"):
            self.render("Привет.")


if __name__ == "__main__":
    unittest.main()
