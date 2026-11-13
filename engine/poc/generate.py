"""Generate a WAV locally with Kokoro-ONNX for the initial engine proof."""

from __future__ import annotations

import argparse
import time
import wave
from pathlib import Path

import numpy as np
import onnxruntime as ort
from kokoro_onnx import Kokoro


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
DEFAULT_VOICES = ROOT / "assets" / "models" / "voices-v1.0.bin"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a local Kokoro speech WAV.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Text to speak.")
    source.add_argument("--text-file", type=Path, help="UTF-8 text file to speak.")
    parser.add_argument("--voice", default="af_heart", help="Kokoro voice identifier.")
    parser.add_argument("--speed", type=float, default=1.0, help="Speech speed (default: 1.0).")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "poc.wav")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--voices", type=Path, default=DEFAULT_VOICES)
    return parser.parse_args()


def read_text(args: argparse.Namespace) -> str:
    text = args.text if args.text is not None else args.text_file.read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        raise ValueError("Input text is empty.")
    return text


def write_pcm16_wav(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    samples = np.asarray(audio, dtype=np.float32).reshape(-1)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2", copy=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())


def main() -> int:
    args = parse_args()
    text = read_text(args)
    if not args.model.is_file():
        raise FileNotFoundError(f"Model file not found: {args.model}")
    if not args.voices.is_file():
        raise FileNotFoundError(f"Voice file not found: {args.voices}")

    started = time.perf_counter()
    print("Loading Kokoro-ONNX on the CPU...")
    session = ort.InferenceSession(
        str(args.model), providers=["CPUExecutionProvider"]
    )
    print(f"Execution providers: {session.get_providers()}")
    tts = Kokoro.from_session(session, str(args.voices))
    loaded_at = time.perf_counter()
    print("Generating speech...")
    audio, sample_rate = tts.create(text, voice=args.voice, speed=args.speed, lang="en-us")
    generated_at = time.perf_counter()

    write_pcm16_wav(args.output, audio, sample_rate)
    print(f"WAV: {args.output.resolve()}")
    print(f"Sample rate: {sample_rate} Hz; samples: {len(audio)}")
    print(f"Model load: {loaded_at - started:.2f}s; generation: {generated_at - loaded_at:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
