"""Offline English G2P + direct Kokoro ONNX inference proof."""

from __future__ import annotations

import argparse
import json
import sys
import time
import wave
from pathlib import Path
from typing import Callable

import numpy as np
import onnxruntime as ort
import spacy


ROOT = Path(__file__).resolve().parents[2]
VENDOR = Path(__file__).resolve().parent / "vendor"
MODEL = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
VOICES = ROOT / "assets" / "models" / "voices-v1.0.bin"
SAMPLE_RATE = 24_000
VOCAB_METADATA_KEY = "kokoro_config"
ORT_DTYPES = {
    "tensor(float)": np.float32,
    "tensor(float16)": np.float16,
    "tensor(double)": np.float64,
    "tensor(int32)": np.int32,
    "tensor(int64)": np.int64,
}
ProgressCallback = Callable[[str], None]


class StrictOfflineFallback:
    """Fail clearly on unknown words; never download a fallback model."""

    def __call__(self, token):
        raise ValueError(
            f"No offline pronunciation is available for {token.text!r}. "
            "This engine does not use an online or eSpeak fallback."
        )


def available_voices(voices_path: Path = VOICES) -> list[str]:
    """Return the supported English Kokoro voice IDs in the local voice pack."""
    if not voices_path.is_file():
        raise FileNotFoundError(f"Voice file not found: {voices_path}")
    with np.load(voices_path) as voices:
        return sorted(
            name for name in voices.files if name[:2] in {"af", "am", "bf", "bm"}
        )


def write_wav(path: Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    samples = np.asarray(audio, dtype=np.float32).reshape(-1)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2", copy=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())


def generate_to_wav(
    text: str,
    voice: str,
    speed: float,
    output: Path,
    model_path: Path = MODEL,
    voices_path: Path = VOICES,
    progress: ProgressCallback | None = None,
) -> dict[str, object]:
    """Generate mono PCM16 speech locally and return basic render metadata."""
    text = text.strip()
    if not text:
        raise ValueError("Enter some text before generating speech.")
    if not model_path.is_file():
        raise FileNotFoundError(f"Kokoro model file not found: {model_path}")
    if not voices_path.is_file():
        raise FileNotFoundError(f"Voice file not found: {voices_path}")
    if not 0.5 <= speed <= 2.0:
        raise ValueError("Speed must be between 0.5 and 2.0.")
    if not spacy.util.is_package("en_core_web_sm"):
        raise RuntimeError(
            "The local en_core_web_sm 3.8.0 model is required. Install it before "
            "running this app; no model download is attempted at runtime."
        )

    def report(message: str) -> None:
        if progress:
            progress(message)

    if str(VENDOR) not in sys.path:
        sys.path.insert(0, str(VENDOR))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from misaki import en  # noqa: PLC0415 - use the bundled English-only subset
    from engine.poc.text_normalizer import normalize_english_text

    report("Preparing pronunciation")
    g2p_started = time.perf_counter()
    g2p = en.G2P(trf=False, british=False, fallback=StrictOfflineFallback())
    normalized_text = normalize_english_text(text)
    phonemes, _ = g2p(normalized_text)
    if g2p.unk in phonemes:
        raise ValueError(
            "This text contains a word or expression the offline English engine "
            "cannot pronounce yet. Try simpler English text."
        )
    phonemes = " ".join(phonemes.split())
    g2p_elapsed = time.perf_counter() - g2p_started

    report("Loading the local speech model")
    model_started = time.perf_counter()
    session = ort.InferenceSession(
        str(model_path), providers=["CPUExecutionProvider"]
    )
    model_loaded = time.perf_counter()
    metadata = session.get_modelmeta().custom_metadata_map
    embedded_config = metadata.get(VOCAB_METADATA_KEY)
    if not embedded_config:
        raise RuntimeError(f"Model has no {VOCAB_METADATA_KEY!r} vocabulary metadata.")
    vocab = json.loads(embedded_config)["vocab"]
    missing = sorted(set(phonemes) - vocab.keys())
    if missing:
        raise ValueError(f"English phonemes missing from the model vocabulary: {missing!r}")

    with np.load(voices_path) as voices:
        if voice not in voices:
            raise ValueError(f"Voice {voice!r} was not found in the local voice pack.")
        voice_style = voices[voice]

    tokens = [vocab[char] for char in phonemes]
    if not tokens:
        raise ValueError("The text did not produce any speech sounds.")
    if len(tokens) > len(voice_style):
        raise ValueError(
            f"This version supports up to {len(voice_style)} phonemes per render. "
            "Shorten the text and try again."
        )

    inputs_info = {item.name: item.type for item in session.get_inputs()}
    token_input = "input_ids" if "input_ids" in inputs_info else "tokens"
    dtype = {name: ORT_DTYPES.get(kind, np.float32) for name, kind in inputs_info.items()}
    inputs = {
        token_input: np.asarray([[0, *tokens, 0]], dtype=dtype[token_input]),
        "style": np.asarray(
            voice_style[min(len(tokens), len(voice_style)) - 1],
            dtype=dtype["style"],
        ),
        "speed": np.asarray([speed], dtype=dtype["speed"]),
    }

    report("Generating speech on this PC")
    audio = np.asarray(session.run(None, inputs)[0]).ravel()
    generated = time.perf_counter()

    report("Saving WAV preview")
    write_wav(output, audio, SAMPLE_RATE)
    loaded_gpl = [
        name for name in ("phonemizer", "espeakng_loader") if name in sys.modules
    ]
    if loaded_gpl:
        raise RuntimeError(f"Unexpected GPL phonemizer modules imported: {loaded_gpl}")
    with wave.open(str(output), "rb") as wav_file:
        frame_count = wav_file.getnframes()
        sample_rate = wav_file.getframerate()

    return {
        "path": output.resolve(),
        "sample_rate": sample_rate,
        "frames": frame_count,
        "duration": frame_count / sample_rate,
        "phonemes": len(phonemes),
        "g2p_seconds": g2p_elapsed,
        "model_load_seconds": model_loaded - model_started,
        "synthesis_seconds": generated - model_loaded,
        "providers": session.get_providers(),
        "gpl_modules": loaded_gpl,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a WAV using local English G2P and Kokoro ONNX."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Text to speak.")
    source.add_argument("--text-file", type=Path, help="UTF-8 text file to speak.")
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "misaki-direct.wav")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--voices", type=Path, default=VOICES)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    text = args.text if args.text is not None else args.text_file.read_text(encoding="utf-8")

    def log_progress(message: str) -> None:
        print(f"{message}...", flush=True)

    result = generate_to_wav(
        text=text,
        voice=args.voice,
        speed=args.speed,
        output=args.output,
        model_path=args.model,
        voices_path=args.voices,
        progress=log_progress,
    )
    with wave.open(str(result["path"]), "rb") as wav_file:
        print(f"WAV: {result['path']}")
        print(f"Format: {wav_file.getparams()}")
    print(f"Misaki phonemes: {result['phonemes']}; vocabulary misses: 0")
    print(f"Execution providers: {result['providers']}")
    print(f"GPL phonemizer modules loaded: {result['gpl_modules']}")
    print(
        "Timings: "
        f"G2P {result['g2p_seconds']:.2f}s; "
        f"ONNX load {result['model_load_seconds']:.2f}s; "
        f"synthesis {result['synthesis_seconds']:.2f}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
