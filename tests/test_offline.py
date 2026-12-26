"""A full cold-start render makes no network calls."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_ASSETS = (ROOT / "assets/models/kokoro-v1.0.onnx").is_file() and (
    ROOT / "assets/models/voices-v1.0.bin"
).is_file()


class OfflineRenderTest(unittest.TestCase):
    @unittest.skipUnless(MODEL_ASSETS, "needs the local Kokoro model and voice pack")
    def test_cold_render_with_sockets_blocked(self) -> None:
        # A fresh interpreter, so imports and the model load happen under the block.
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "offline_check.py")],
            capture_output=True,
            text=True,
            timeout=300,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("network attempts: 0", completed.stdout)

    def test_blocker_catches_a_real_request(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import runpy, urllib.request\n"
                f"g = runpy.run_path({str(ROOT / 'scripts' / 'offline_check.py')!r}, run_name='check')\n"
                "try:\n"
                "    urllib.request.urlopen('https://example.com', timeout=3)\n"
                "except OSError:\n"
                "    pass\n"
                "print(len(g['attempts']))\n",
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(completed.stdout.strip(), "1", completed.stderr)


if __name__ == "__main__":
    unittest.main()
