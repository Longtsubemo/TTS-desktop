"""Render speech with every socket entry point blocked, from a cold start.

Exits 0 only if the render succeeds and no code attempted a network call.
Usage: python scripts/offline_check.py ["text to speak"]
"""

from __future__ import annotations

import socket
import sys

attempts: list[str] = []


def _blocked(name: str):
    def block(*args, **kwargs):
        attempts.append(f"{name}{args[:2]!r}")
        raise OSError(f"network access is blocked by offline_check ({name})")

    return block


# Installed before any engine import so that import-time network calls are caught too.
socket.socket.connect = _blocked("socket.connect")
socket.socket.connect_ex = _blocked("socket.connect_ex")
socket.socket.sendto = _blocked("socket.sendto")
socket.create_connection = _blocked("socket.create_connection")
socket.getaddrinfo = _blocked("socket.getaddrinfo")
socket.gethostbyname = _blocked("socket.gethostbyname")

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.poc.generate_misaki import generate_to_wav  # noqa: E402


def main() -> int:
    text = sys.argv[1] if len(sys.argv) > 1 else (
        "This render runs with the network blocked. On 10/17/2026 at 3:45 PM, "
        "the model, voices and pronunciation data all load from this computer."
    )
    try:
        with tempfile.TemporaryDirectory(prefix="lilt-offline-") as temp_dir:
            result = generate_to_wav(
                text=text, voice="af_heart", speed=1.0, output=Path(temp_dir) / "offline.wav"
            )
    except Exception as exc:  # noqa: BLE001 - report any failure with the attempts
        print(f"FAIL: render raised {type(exc).__name__}: {exc}")
        print(f"network attempts: {attempts}")
        return 1
    print(f"rendered {result['duration']:.2f} s of audio in {result['chunks']} chunk(s)")
    print(f"network attempts: {len(attempts)}")
    if attempts:
        print("\n".join(attempts))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
