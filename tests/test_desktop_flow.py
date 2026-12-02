"""End-to-end local desktop smoke test using the installed model assets."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "windows")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEventLoop, QTimer, Qt, QUrl
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.main import MainWindow, format_time
from engine.generate_misaki import generate_to_wav


MODEL_ASSETS = (ROOT / "assets/models/kokoro-v1.0.onnx").is_file() and (
    ROOT / "assets/models/voices-v1.0.bin"
).is_file()
needs_model = unittest.skipUnless(MODEL_ASSETS, "needs the local Kokoro model and voice pack")


class DesktopFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.qt_app = QApplication.instance() or QApplication([])
        cls.qt_app.setOrganizationName("Lilt Test")
        cls.qt_app.setApplicationName("Lilt Test")

    @needs_model
    def test_generate_preview_and_export_wav_without_blocking_ui(self) -> None:
        self.assertTrue((ROOT / "assets/models/kokoro-v1.0.onnx").is_file())
        self.assertTrue((ROOT / "assets/models/voices-v1.0.bin").is_file())

        with tempfile.TemporaryDirectory(prefix="lilt-ui-") as temp_dir:
            temp_path = Path(temp_dir)
            preview_path = temp_path / "preview.wav"
            export_path = temp_path / "exported.wav"
            window = MainWindow(preview_path)
            warning_patch = patch("app.main.QMessageBox.warning")
            warning_patch.start()
            try:
                window.show()
                window.editor.setPlainText(
                    "Hello from a local Windows text to speech proof of concept."
                )
                self.assertIn("11 words", window.word_count.text())
                self.assertEqual(window.voice_combo.currentData(), "af_heart")

                window.speed_slider.setValue(110)
                self.assertEqual(window.speed_value.text(), "1.10×")
                window.speed_slider.setValue(100)

                heartbeat = {"ticks": 0}
                timer = QTimer(window)
                timer.setInterval(20)
                timer.timeout.connect(
                    lambda: heartbeat.__setitem__("ticks", heartbeat["ticks"] + 1)
                )
                timer.start()

                QTest.mouseClick(window.generate_button, Qt.MouseButton.LeftButton)
                worker = window.worker
                self.assertIsNotNone(worker)

                loop = QEventLoop()
                outcome: dict[str, object] = {}
                worker.succeeded.connect(
                    lambda result: (outcome.update(result=result), loop.quit())
                )
                worker.failed.connect(
                    lambda message: (outcome.update(error=message), loop.quit())
                )
                QTimer.singleShot(120_000, loop.quit)
                started = time.perf_counter()
                loop.exec()
                elapsed = time.perf_counter() - started
                timer.stop()

                if "error" in outcome:
                    self.fail(f"Local generation failed: {outcome['error']}")
                self.assertIn("result", outcome, "generation did not finish within 120 seconds")
                worker.wait(10_000)
                self.qt_app.processEvents()

                result = outcome["result"]
                self.assertGreater(
                    heartbeat["ticks"], 0, "the Qt event loop stalled during generation"
                )
                self.assertGreater(elapsed, 0)
                self.assertEqual(result["providers"], ["CPUExecutionProvider"])
                self.assertEqual(result["gpl_modules"], [])
                self.assertTrue(preview_path.is_file())
                self.assertTrue(window.play_button.isEnabled())
                self.assertTrue(window.save_button.isEnabled())
                self.assertTrue(window.player.source().isLocalFile())

                self.assertTrue(
                    self._wait_until(lambda: window.player.duration() > 0, 5.0),
                    "the preview player did not read the generated WAV duration",
                )
                window.volume_slider.setValue(55)
                self.assertAlmostEqual(window.audio_output.volume(), 0.55, places=2)
                window.volume_slider.setValue(82)

                # The live stream may still be playing; Stop ends it and the
                # controls switch to the full-WAV player.
                window.stop_button.click()
                self.assertIsNone(window.stream)
                window.play_button.click()
                self.assertTrue(
                    self._wait_until(
                        lambda: window.player.playbackState().name == "PlayingState", 3.0
                    ),
                    "the preview player did not enter the playing state",
                )
                window.play_button.click()
                self.assertTrue(
                    self._wait_until(
                        lambda: window.player.playbackState().name == "PausedState", 3.0
                    ),
                    "the preview player did not enter the paused state",
                )
                window._begin_scrubbing()
                window.seek_slider.setValue(1000)
                window._finish_scrubbing()
                self.assertTrue(
                    self._wait_until(lambda: window.player.position() == 1000, 2.0),
                    "the preview player did not seek to the requested position",
                )
                window.stop_button.click()

                with wave.open(str(preview_path), "rb") as wav_file:
                    params = wav_file.getparams()
                self.assertEqual(params.nchannels, 1)
                self.assertEqual(params.sampwidth, 2)
                self.assertEqual(params.framerate, 24_000)
                self.assertGreater(params.nframes, 0)

                with patch(
                    "app.main.QFileDialog.getSaveFileName",
                    return_value=(str(export_path), "WAV audio (*.wav)"),
                ):
                    QTest.mouseClick(window.save_button, Qt.MouseButton.LeftButton)
                self.assertTrue(export_path.is_file())
                self.assertEqual(export_path.stat().st_size, preview_path.stat().st_size)

                # MP3 and FLAC are encoded from the preview; a bare name gets the chosen filter's suffix.
                import soundfile

                for name, chosen, suffix in (
                    ("exported", "MP3 audio (*.mp3)", ".mp3"),
                    ("exported.flac", "FLAC audio (*.flac)", ".flac"),
                ):
                    with patch(
                        "app.main.QFileDialog.getSaveFileName",
                        return_value=(str(temp_path / name), chosen),
                    ):
                        QTest.mouseClick(window.save_button, Qt.MouseButton.LeftButton)
                    encoded = soundfile.info(temp_path / f"exported{suffix}")
                    self.assertEqual(encoded.samplerate, 24_000)
                    self.assertAlmostEqual(encoded.frames, params.nframes, delta=2400)  # MP3 frame padding
                    self.assertIn(suffix[1:].upper(), window.status.text())
            finally:
                if window.worker is not None and window.worker.isRunning():
                    window.worker.wait(10_000)
                    self.qt_app.processEvents()
                window.player.stop()
                window.player.setSource(QUrl())
                QTest.qWait(200)
                window.close()
                warning_patch.stop()

    @needs_model
    @unittest.skipIf(
        QMediaDevices.defaultAudioOutput().isNull(), "needs an audio output device"
    )
    def test_first_chunk_plays_while_later_chunks_generate(self) -> None:
        paragraph = (ROOT / "tests" / "data" / "paragraph_100_words.txt").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="lilt-stream-") as temp_dir:
            temp_path = Path(temp_dir)
            preview_path = temp_path / "preview.wav"
            window = MainWindow(preview_path)
            warning_patch = patch("app.main.QMessageBox.warning")
            warning_patch.start()
            try:
                window.show()
                window.editor.setPlainText(paragraph)
                window.generate_button.click()
                worker = window.worker
                chunks: list[int] = []
                played_before_done: list[int] = []
                worker.chunk_ready.connect(lambda pcm: chunks.append(len(pcm)))
                loop = QEventLoop()
                outcome: dict[str, object] = {}

                def done(result) -> None:
                    # Audio the sink has already consumed while generation ran.
                    played_before_done.append(window.stream.played_usecs)
                    outcome.update(result=result)
                    loop.quit()

                worker.succeeded.connect(done)
                worker.failed.connect(lambda message: (outcome.update(error=message), loop.quit()))
                QTimer.singleShot(120_000, loop.quit)
                loop.exec()

                self.assertNotIn("error", outcome)
                self.assertEqual(outcome["result"]["chunks"], 6)
                self.assertEqual(len(chunks), 6)
                self.assertGreater(played_before_done[0], 0, "nothing played before the render finished")
                # The time label follows the live stream: total so far = every chunk fed.
                QTest.qWait(250)
                total = format_time(sum(chunks) * 1000 // (2 * 24_000))
                self.assertTrue(window.duration_label.text().endswith(f"/ {total}"), window.duration_label.text())
                self.assertFalse(window.duration_label.text().startswith("00:00"))
                self.assertTrue(window.play_button.isEnabled())
                window.play_button.click()
                self.assertTrue(window.stream.paused)
                window.play_button.click()
                self.assertFalse(window.stream.paused)

                # The exported preview is still one complete WAV of every chunk.
                with wave.open(str(preview_path), "rb") as wav_file:
                    self.assertEqual(wav_file.getnframes() * 2, sum(chunks))

                window.stop_button.click()
                self.assertIsNone(window.stream)
                self.assertEqual(window.play_button.text(), "▶")
            finally:
                if window.worker is not None and window.worker.isRunning():
                    window.worker.wait(30_000)
                    self.qt_app.processEvents()
                window._stop_playback()
                window.player.setSource(QUrl())
                QTest.qWait(100)
                window.close()
                warning_patch.stop()

    @needs_model
    @unittest.skipIf(
        QMediaDevices.defaultAudioOutput().isNull(), "needs an audio output device"
    )
    def test_live_stream_ends_by_itself_and_hands_controls_to_the_player(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-stream-end-") as temp_dir:
            window = MainWindow(Path(temp_dir) / "preview.wav")
            try:
                window.show()
                window.editor.setPlainText("Short check. Two sentences.")
                window.generate_button.click()
                self.assertTrue(
                    self._wait_until(lambda: window.stream is not None, 60.0),
                    "no live stream started",
                )
                self.assertTrue(
                    self._wait_until(lambda: window.stream is None and window.worker is None, 30.0),
                    "the live stream did not finish after its last chunk played",
                )
                self.assertEqual(window.play_button.text(), "▶")
                self.assertTrue(window.play_button.isEnabled())
                window.play_button.click()
                self.assertTrue(
                    self._wait_until(
                        lambda: window.player.playbackState().name == "PlayingState", 3.0
                    )
                )
            finally:
                window._stop_playback()
                window.player.setSource(QUrl())
                QTest.qWait(100)
                window.close()

    def test_missing_model_is_reported_by_engine_and_disables_desktop_generation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-missing-model-") as temp_dir:
            temp_path = Path(temp_dir)
            missing_model = temp_path / "missing.onnx"
            with self.assertRaisesRegex(FileNotFoundError, "Kokoro model file not found"):
                generate_to_wav(
                    text="Hello.",
                    voice="af_heart",
                    speed=1.0,
                    output=temp_path / "preview.wav",
                    model_path=missing_model,
                    voices_path=ROOT / "assets/models/voices-v1.0.bin",
                )

            with patch("app.main.MODEL_PATH", missing_model):
                window = MainWindow(temp_path / "ui-preview.wav")
                try:
                    window.editor.setPlainText("Hello.")
                    self.assertFalse(window.assets_ready)
                    self.assertFalse(window.generate_button.isEnabled())
                    self.assertIn("model or voice files are missing", window.status.text())
                finally:
                    window.close()

    @needs_model
    def test_unsupported_pronunciation_is_shown_as_a_desktop_error(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-unknown-word-") as temp_dir:
            preview_path = Path(temp_dir) / "preview.wav"
            window = MainWindow(preview_path)
            warning_patch = patch("app.main.QMessageBox.warning")
            warning_mock = warning_patch.start()
            try:
                window.editor.setPlainText("Привет")
                self.assertTrue(window.generate_button.isEnabled())
                window.generate_button.click()
                worker = window.worker
                self.assertIsNotNone(worker)

                self.assertTrue(
                    self._wait_until(
                        lambda: window.worker is None and window.status.property("error") == "true",
                        20.0,
                    ),
                    "the desktop did not surface the unsupported-pronunciation error",
                )
                self.assertIn("No offline pronunciation is available", window.status.text())
                self.assertIn("Add it to your pronunciation dictionary", window.status.text())
                self.assertFalse(window.play_button.isEnabled())
                self.assertFalse(window.save_button.isEnabled())
                self.assertFalse(preview_path.exists())
                warning_mock.assert_called_once()
            finally:
                if window.worker is not None and window.worker.isRunning():
                    window.worker.wait(10_000)
                    self.qt_app.processEvents()
                window.player.stop()
                window.player.setSource(QUrl())
                QTest.qWait(100)
                window.close()
                warning_patch.stop()

    @needs_model
    def test_model_loads_on_first_keystroke_not_at_launch(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-lazy-") as temp_dir, patch("app.main._warm_up_engine") as warm_up:
            window = MainWindow(Path(temp_dir) / "preview.wav")
            try:
                QTest.qWait(50)
                warm_up.assert_not_called()
                window.editor.setPlainText("Hello")
                window.editor.setPlainText("Hello there")
                self.assertTrue(self._wait_until(lambda: warm_up.called, 2.0))
                QTest.qWait(50)
                warm_up.assert_called_once()
            finally:
                window.close()

    @needs_model
    def test_unknown_words_are_spelled_out_unless_in_the_dictionary(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lilt-dictionary-") as temp_dir:
            window = MainWindow(Path(temp_dir) / "preview.wav")
            window.pronunciations_path.write_text("zzzznotaword = /zˈIz/  # a test word\n", encoding="utf-8")
            try:
                window.editor.setPlainText("Zoë said zzzznotaword.")
                window.generate_button.click()
                self.assertTrue(self._wait_until(lambda: window.worker is None, 30.0))
                self.assertEqual(window.status.property("error"), "false", window.status.text())
                self.assertIn("Spelled out: Zoë", window.status.text())
                self.assertNotIn("zzzznotaword", window.status.text())
                self.assertTrue(window.save_button.isEnabled())
            finally:
                window._stop_playback()
                window.player.setSource(QUrl())
                QTest.qWait(100)
                window.close()

    def _wait_until(self, condition, timeout_seconds: float) -> bool:
        deadline = time.perf_counter() + timeout_seconds
        while time.perf_counter() < deadline:
            self.qt_app.processEvents()
            if condition():
                return True
            QTest.qWait(20)
        return condition()


if __name__ == "__main__":
    unittest.main()
