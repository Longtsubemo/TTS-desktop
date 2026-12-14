"""Record the README demo: a screenshot, a short GIF and an MP4 with the generated voice.

Drives the real app window (types text, clicks Create audio, lets the live
stream play) and captures it with QWidget.grab(), so no screen recorder is
needed. Needs the model assets and ffmpeg on PATH. Dev-only.

    .venv-app\\Scripts\\python.exe scripts\\record_demo.py [output_dir]
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer, Qt  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.main import STYLE, MainWindow  # noqa: E402

TEXT = (
    "Hello! This is Lilt, an offline voice studio. "
    "On March 2nd, 2026 at 3:45 p.m., it read this paragraph aloud "
    "without sending a single word to the internet. Everything runs right here on this laptop."
)
FPS = 15
GIF_SECONDS = 9  # typing, the click and the start of playback


def record(frames_dir: Path) -> tuple[list[tuple[Path, float]], float, Path]:
    app = QApplication(sys.argv[:1])
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    window = MainWindow(frames_dir / "preview.wav")
    window.resize(1220, 800)
    window.show()

    frames: list[tuple[Path, float]] = []
    start = time.perf_counter()
    state = {"typed": 0, "clicked_at": None, "audio_at": None, "done_at": None}

    def capture() -> None:
        path = frames_dir / f"f{len(frames):05d}.png"
        window.grab().save(str(path), "PNG", 100)  # 100 = fastest PNG compression
        frames.append((path, time.perf_counter() - start))

    def type_more() -> None:
        state["typed"] = min(len(TEXT), state["typed"] + 6)
        window.editor.setPlainText(TEXT[: state["typed"]])
        if state["typed"] < len(TEXT):
            QTimer.singleShot(60, type_more)
        else:
            QTimer.singleShot(900, click)

    def click() -> None:
        QTest.mouseClick(window.generate_button, Qt.MouseButton.LeftButton)
        state["clicked_at"] = time.perf_counter() - start
        window.worker.chunk_ready.connect(first_audio)
        window.worker.succeeded.connect(lambda _result: state.update(done_at=time.perf_counter() - start))

    def first_audio(_pcm: bytes) -> None:
        if state["audio_at"] is None:
            state["audio_at"] = time.perf_counter() - start

    def check_end() -> None:
        if state["done_at"] is not None and window.stream is None:  # the live stream has finished playing
            QTimer.singleShot(1200, app.quit)
        else:
            QTimer.singleShot(100, check_end)

    clock = QTimer()
    clock.timeout.connect(capture)
    clock.start(1000 // FPS)
    QTimer.singleShot(700, type_more)
    QTimer.singleShot(1000, check_end)
    app.exec()
    clock.stop()
    window.close()
    assert frames and state["audio_at"] is not None, "the demo did not produce audio"
    return frames, state["audio_at"], frames_dir / "preview.wav"


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "demo"
    out.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg is needed on PATH (winget install Gyan.FFmpeg).")

    with tempfile.TemporaryDirectory(prefix="lilt-demo-") as temp:
        frames, audio_at, wav = record(Path(temp))
        # Concat list with each frame's real on-screen time, so the video keeps the app's timing.
        listing = Path(temp) / "frames.txt"
        lines = []
        for (path, at), (_next, next_at) in zip(frames, frames[1:] + [(None, frames[-1][1] + 1 / FPS)]):
            lines += [f"file '{path.as_posix()}'", f"duration {next_at - at:.4f}"]
        listing.write_text("\n".join(lines + [f"file '{frames[-1][0].as_posix()}'"]) + "\n", encoding="utf-8")

        run = lambda *args: subprocess.run([ffmpeg, "-y", "-loglevel", "error", *args], check=True)  # noqa: E731
        # The screenshot is a frame from the middle of playback, recompressed (frames are saved fast, not small).
        playing = [path for path, at in frames if at > audio_at + 3]
        run("-i", str(playing[0] if playing else frames[-1][0]), "-compression_level", "9", str(out / "screenshot.png"))

        delay_ms = int(audio_at * 1000)
        run("-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(wav),
            "-filter_complex", f"[1:a]adelay={delay_ms}|{delay_ms}[a]", "-map", "0:v", "-map", "[a]",
            "-vf", f"fps={FPS},scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out / "lilt-demo.mp4"))
        start = max(0.0, audio_at + 3 - GIF_SECONDS)
        run("-f", "concat", "-safe", "0", "-i", str(listing), "-ss", f"{start:.2f}", "-t", str(GIF_SECONDS),
            "-vf", "fps=10,scale=820:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer",
            str(out / "lilt-demo.gif"))

    for name in ("screenshot.png", "lilt-demo.gif", "lilt-demo.mp4"):
        print(f"{name}: {(out / name).stat().st_size:,} bytes")
    print(f"first audio {audio_at:.2f} s into the video")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
