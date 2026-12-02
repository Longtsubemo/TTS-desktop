"""Offline English G2P + direct Kokoro ONNX inference proof."""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
import unicodedata
import wave
from pathlib import Path
from typing import Callable

import numpy as np
import onnxruntime as ort
import spacy


ROOT = Path(__file__).resolve().parents[1]
VENDOR = Path(__file__).resolve().parent / "vendor"
MODEL = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
VOICES = ROOT / "assets" / "models" / "voices-v1.0.bin"
SAMPLE_RATE = 24_000
MAX_PHONEMES = 510  # Kokoro v1.0 voice packs hold one style vector per token count up to 510.
PAUSE_SECONDS = 0.15
VOCAB_METADATA_KEY = "kokoro_config"
ORT_DTYPES = {
    "tensor(float)": np.float32,
    "tensor(float16)": np.float16,
    "tensor(double)": np.float64,
    "tensor(int32)": np.int32,
    "tensor(int64)": np.int64,
}
# Misaki keeps sentence punctuation in its phoneme output but drops the periods of
# abbreviations such as "Dr." or "e.g.", so sentence breaks can be found in phonemes.
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|(?<=[.!?…][”\"’)])\s+")
_CLAUSE_END = re.compile(r"(?<=[,;:—–])\s+")
_WHITESPACE = re.compile(r"\s+")
ProgressCallback = Callable[[str], None]
ChunkCallback = Callable[[np.ndarray], None]


class SpellOutFallback:
    """Read words missing from the offline lexicon letter by letter.

    There is no online or eSpeak fallback. The words spelled out during the
    current render are collected in ``spelled`` so the app can report them.
    """

    def __init__(self) -> None:
        self.lexicon = None
        self.spelled: list[str] = []

    def __call__(self, token):
        # Spell accented Latin letters as their base letter (Zoë -> Z O E).
        plain = unicodedata.normalize("NFKD", token.text).encode("ascii", "ignore").decode()
        phonemes, rating = self.lexicon.get_NNP(plain) if plain else (None, None)
        if phonemes is None:  # a letter the lexicon cannot spell, e.g. a non-Latin one
            raise ValueError(
                f"No offline pronunciation is available for {token.text!r}. "
                "Add it to your pronunciation dictionary."
            )
        self.spelled.append(token.text)
        return phonemes, rating


def load_pronunciations(path: Path) -> dict[str, str]:
    """Read ``word = respelling`` or ``word = /phonemes/`` lines; ``#`` starts a comment."""
    if not path.is_file():
        return {}
    entries = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        word, separator, said = (part.strip() for part in line.partition("="))
        if not separator or not word or not said:
            raise ValueError(f"{path.name} line {number}: expected 'word = how to say it'.")
        entries[word] = said
    return entries


def apply_pronunciations(text: str, pronunciations: dict[str, str]) -> str:
    """Replace dictionary words (whole words, any case) with their respelling.

    ``/phonemes/`` entries become Misaki's inline ``[word](/phonemes/)`` markup.
    """
    for word, said in pronunciations.items():
        replacement = f"[{word}]({said})" if said.startswith("/") and said.endswith("/") else said
        text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", lambda _m: replacement, text, flags=re.IGNORECASE)
    return text


def chunk_phonemes(phonemes: str, limit: int = MAX_PHONEMES) -> list[str]:
    """Split a phoneme string into chunks of whole sentences, each at most ``limit`` symbols.

    The first sentence is a chunk of its own so audio starts quickly. Later
    sentences are packed together, which sounds more natural than rendering
    each sentence alone. Each chunk is at most twice as long as the one before
    it: synthesis runs several times faster than real time, so the next chunk
    is ready before the current one finishes playing. Sentences that are too
    long are split at clause punctuation, then between words. Joining the
    chunks with single spaces gives back the input.
    """
    chunks: list[str] = []
    for sentence in _SENTENCE_END.split(" ".join(phonemes.split())):
        for piece in _fit(sentence, limit) if sentence else []:
            merged = f"{chunks[-1]} {piece}" if len(chunks) > 1 else ""
            if merged and len(merged) <= min(limit, 2 * len(chunks[-2]) + 1):  # +1: the joining space
                chunks[-1] = merged
            else:
                chunks.append(piece)
    return chunks


def _fit(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]
    for pattern in (_CLAUSE_END, _WHITESPACE):
        parts = pattern.split(text)
        if len(parts) > 1:
            break
    else:
        raise ValueError(
            f"A single word needs more than {limit} speech sounds and cannot be spoken."
        )
    pieces: list[str] = []
    current = ""
    for part in parts:
        candidate = f"{current} {part}" if current else part
        if len(candidate) <= limit or not current:
            current = candidate
        else:
            pieces.append(current)
            current = part
    pieces.append(current)
    return [chunk for piece in pieces for chunk in _fit(piece, limit)]


_cache_lock = threading.Lock()
_sessions: dict[Path, tuple[ort.InferenceSession, dict[str, int]]] = {}
_g2p = None


def _get_g2p():
    """Return the shared English G2P, building it (and loading spaCy) once."""
    global _g2p
    with _cache_lock:
        if _g2p is None:
            if str(VENDOR) not in sys.path:
                sys.path.insert(0, str(VENDOR))
            from misaki import en  # noqa: PLC0415 - use the bundled English-only subset

            fallback = SpellOutFallback()
            _g2p = en.G2P(trf=False, british=False, fallback=fallback)
            fallback.lexicon = _g2p.lexicon
        return _g2p


def load_session(model_path: Path = MODEL) -> tuple[ort.InferenceSession, dict[str, int]]:
    """Return the cached CPU session and phoneme vocabulary for a model file."""
    key = Path(model_path).resolve()
    with _cache_lock:
        if key not in _sessions:
            session = ort.InferenceSession(str(key), providers=["CPUExecutionProvider"])
            embedded_config = session.get_modelmeta().custom_metadata_map.get(VOCAB_METADATA_KEY)
            if not embedded_config:
                raise RuntimeError(f"Model has no {VOCAB_METADATA_KEY!r} vocabulary metadata.")
            _sessions[key] = (session, json.loads(embedded_config)["vocab"])
        return _sessions[key]


def warm_up(model_path: Path = MODEL) -> None:
    """Load the pronunciation pipeline and speech model ahead of the first render."""
    _get_g2p()
    load_session(model_path)


def available_voices(voices_path: Path = VOICES) -> list[str]:
    """Return the supported English Kokoro voice IDs in the local voice pack."""
    if not voices_path.is_file():
        raise FileNotFoundError(f"Voice file not found: {voices_path}")
    with np.load(voices_path) as voices:
        return sorted(
            name for name in voices.files if name[:2] in {"af", "am", "bf", "bm"}
        )


def to_pcm16(audio: np.ndarray) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float32).reshape(-1)
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2", copy=False)


def write_wav(path: Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(to_pcm16(audio).tobytes())


def generate_to_wav(
    text: str,
    voice: str,
    speed: float,
    output: Path,
    model_path: Path = MODEL,
    voices_path: Path = VOICES,
    progress: ProgressCallback | None = None,
    on_chunk: ChunkCallback | None = None,
    pronunciations: dict[str, str] | None = None,
) -> dict[str, object]:
    """Generate mono PCM16 speech locally and return basic render metadata.

    Long text is rendered sentence by sentence; ``on_chunk`` receives each
    chunk's float32 audio (including the pause after it) as soon as it exists.
    """
    started = time.perf_counter()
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

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from engine.text_normalizer import normalize_english_text

    report("Preparing pronunciation")
    g2p_started = time.perf_counter()
    g2p = _get_g2p()
    g2p.fallback.spelled = []
    normalized_text = normalize_english_text(apply_pronunciations(text, pronunciations or {}))
    phonemes, _ = g2p(normalized_text)
    spelled_out = sorted(set(g2p.fallback.spelled), key=normalized_text.find)  # in reading order
    if g2p.unk in phonemes:
        raise ValueError(
            "This text contains a word or expression the offline English engine "
            "cannot pronounce yet. Try simpler English text."
        )
    phonemes = " ".join(phonemes.split())
    chunks = chunk_phonemes(phonemes)
    if not chunks:
        raise ValueError("The text did not produce any speech sounds.")
    g2p_elapsed = time.perf_counter() - g2p_started

    report("Loading the local speech model")
    model_started = time.perf_counter()
    session, vocab = load_session(model_path)
    model_loaded = time.perf_counter()
    missing = sorted(set(phonemes) - vocab.keys())
    if missing:
        raise ValueError(f"English phonemes missing from the model vocabulary: {missing!r}")

    with np.load(voices_path) as voices:
        if voice not in voices:
            raise ValueError(f"Voice {voice!r} was not found in the local voice pack.")
        voice_style = voices[voice]

    inputs_info = {item.name: item.type for item in session.get_inputs()}
    token_input = "input_ids" if "input_ids" in inputs_info else "tokens"
    dtype = {name: ORT_DTYPES.get(kind, np.float32) for name, kind in inputs_info.items()}
    pause = np.zeros(int(PAUSE_SECONDS * SAMPLE_RATE), dtype=np.float32)
    pieces: list[np.ndarray] = []
    first_chunk_seconds = None

    for index, chunk in enumerate(chunks, start=1):
        report(f"Generating speech on this PC ({index}/{len(chunks)})")
        tokens = [vocab[char] for char in chunk]
        inputs = {
            token_input: np.asarray([[0, *tokens, 0]], dtype=dtype[token_input]),
            "style": np.asarray(voice_style[len(tokens) - 1], dtype=dtype["style"]),
            "speed": np.asarray([speed], dtype=dtype["speed"]),
        }
        audio = np.asarray(session.run(None, inputs)[0], dtype=np.float32).ravel()
        if index < len(chunks):
            audio = np.concatenate([audio, pause])
        pieces.append(audio)
        if first_chunk_seconds is None:
            first_chunk_seconds = time.perf_counter() - started
        if on_chunk:
            on_chunk(audio)
    generated = time.perf_counter()

    report("Saving WAV preview")
    write_wav(output, np.concatenate(pieces), SAMPLE_RATE)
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
        "chunks": len(chunks),
        "spelled_out": spelled_out,
        "g2p_seconds": g2p_elapsed,
        "model_load_seconds": model_loaded - model_started,
        "synthesis_seconds": generated - model_loaded,
        "first_chunk_seconds": first_chunk_seconds,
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
    print(f"Misaki phonemes: {result['phonemes']} in {result['chunks']} chunk(s); vocabulary misses: 0")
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
