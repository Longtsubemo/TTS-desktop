"""The ONNX session and G2P pipeline are built once and reused across renders."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.poc import generate_misaki
from engine.poc.generate_misaki import MODEL, VOICES, generate_to_wav, load_session, warm_up


@unittest.skipUnless(MODEL.is_file() and VOICES.is_file(), "needs the local Kokoro model and voice pack")
class EngineCacheTest(unittest.TestCase):
    def test_session_is_created_once_and_reused_by_renders(self) -> None:
        warm_up(MODEL)
        session, vocab = load_session(MODEL)
        self.assertIs(load_session(MODEL)[0], session)
        self.assertIn(" ", vocab)
        g2p = generate_misaki._get_g2p()

        with tempfile.TemporaryDirectory(prefix="lilt-cache-") as temp_dir:
            for index in range(2):
                result = generate_to_wav(
                    text="Cached sessions make the second render faster.",
                    voice="af_heart",
                    speed=1.0,
                    output=Path(temp_dir) / f"render-{index}.wav",
                )
                # A cache hit only takes the lock and a dict lookup.
                self.assertLess(result["model_load_seconds"], 0.05)
                self.assertEqual(result["providers"], ["CPUExecutionProvider"])

        self.assertIs(load_session(MODEL)[0], session)
        self.assertIs(generate_misaki._get_g2p(), g2p)
        self.assertEqual(len(generate_misaki._sessions), 1)


if __name__ == "__main__":
    unittest.main()
