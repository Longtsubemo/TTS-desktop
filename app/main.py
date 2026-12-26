"""Lilt desktop application: local text-to-speech with Kokoro ONNX."""

from __future__ import annotations

import shutil
import sys
import tempfile
import threading
import time
import traceback
import zipfile
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QCloseEvent, QDesktopServices, QFont
from PySide6.QtMultimedia import (
    QtAudio,
    QAudioFormat,
    QAudioOutput,
    QAudioSink,
    QMediaDevices,
    QMediaPlayer,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
MODEL_PATH = ROOT / "assets" / "models" / "kokoro-v1.0.onnx"
VOICES_PATH = ROOT / "assets" / "models" / "voices-v1.0.bin"
SAMPLE_RATE = 24_000  # Kokoro output rate; matches engine.generate_misaki.SAMPLE_RATE.
PRONUNCIATIONS_HEADER = """\
# Lilt pronunciation dictionary. One entry per line:
#   word = how to say it        (a respelling, e.g.  Priya = pree yah)
#   word = /phonemes/           (Misaki phonemes, e.g.  Lilt = /lˈɪlt/)
# Matching ignores case and only replaces whole words. Lines starting with # are ignored.
"""
STYLE = """
QWidget {
    color: #222735;
    font-family: "Segoe UI";
    font-size: 13px;
}
QMainWindow, QWidget#page { background: #f4f3f0; }
QFrame#sidebar { background: #171c29; border: none; }
QFrame#card { background: #ffffff; border: 1px solid #e7e7e5; border-radius: 14px; }
QFrame#editorCard { background: #ffffff; border: 1px solid #e7e7e5; border-radius: 14px; }
QLabel#brand { color: #ffffff; font-size: 19px; font-weight: 800; letter-spacing: 2px; }
QLabel#railEyebrow { color: #858da1; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; }
QLabel#railCopy { color: #c5cad4; font-size: 12px; }
QLabel#eyebrow { color: #9a674b; font-size: 10px; font-weight: 800; letter-spacing: 1.6px; }
QLabel#title { color: #1f2430; font-size: 27px; font-weight: 700; }
QLabel#subtitle { color: #737887; font-size: 13px; }
QLabel#sectionTitle { color: #252a36; font-size: 14px; font-weight: 700; }
QLabel#muted { color: #7a7f8b; font-size: 11px; }
QLabel#status { color: #687080; font-size: 12px; }
QLabel#status[error="true"] { color: #b24043; }
QTextEdit {
    color: #242936;
    background: #ffffff;
    border: none;
    selection-background-color: #eed7c9;
    font-size: 15px;
    padding: 2px 0;
}
QComboBox {
    color: #303544; background: #fafaf9; border: 1px solid #e6e6e3;
    border-radius: 8px; padding: 10px 12px; min-height: 20px;
}
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: #ffffff; border: 1px solid #dedfdf; selection-background-color: #f5e7dd; }
QPushButton {
    color: #343947; background: #f1f1ef; border: 1px solid #e3e3e0;
    border-radius: 9px; padding: 10px 14px; font-weight: 600;
}
QPushButton:hover { background: #e9e9e6; }
QPushButton:disabled { color: #a4a7ad; background: #f3f3f2; border-color: #ececea; }
QPushButton#primary { color: #ffffff; background: #bf7450; border: none; padding: 13px 18px; font-weight: 700; }
QPushButton#primary:hover { background: #a96343; }
QPushButton#play { color: #ffffff; background: #252a36; border: none; border-radius: 18px; min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px; padding: 0; font-size: 15px; }
QPushButton#play:hover { background: #414757; }
QSlider::groove:horizontal { height: 4px; background: #e7e7e5; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #bf7450; border-radius: 2px; }
QSlider::handle:horizontal { background: #bf7450; border: 2px solid #ffffff; width: 13px; height: 13px; margin: -6px 0; border-radius: 7px; }
QSlider#volumeSlider::handle:horizontal { width: 10px; height: 10px; margin: -5px 0; }
"""


def voice_names(path: Path) -> list[str]:
    """Read English voice IDs from the local NPZ-format voice pack."""
    if not path.is_file():
        return []
    try:
        with zipfile.ZipFile(path) as archive:
            return sorted(
                name[:-4]
                for name in archive.namelist()
                if name.endswith(".npy")
                and name[:-4][:2] in {"af", "am", "bf", "bm"}
            )
    except (OSError, zipfile.BadZipFile):
        return []


def voice_label(voice_id: str) -> str:
    family = {
        "af": "US English · feminine",
        "am": "US English · masculine",
        "bf": "UK English · feminine",
        "bm": "UK English · masculine",
    }.get(voice_id[:2], "English")
    name = voice_id.split("_", 1)[-1].replace("_", " ").title()
    return f"{name}  ·  {family}"


EXPORT_FORMATS = {".wav": "WAV audio (*.wav)", ".mp3": "MP3 audio (*.mp3)", ".flac": "FLAC audio (*.flac)"}


def export_audio(preview: Path, destination: Path) -> None:
    """Copy the WAV preview, or encode it as MP3/FLAC by the destination's suffix."""
    if destination.suffix.lower() == ".wav":
        shutil.copy2(preview, destination)
        return
    import soundfile  # libsndfile encodes MP3 (LAME) and FLAC offline

    audio, rate = soundfile.read(preview, dtype="int16")
    soundfile.write(destination, audio, rate)


def format_time(milliseconds: int) -> str:
    seconds = max(0, milliseconds // 1000)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _warm_up_engine() -> None:
    try:
        from engine.generate_misaki import warm_up

        warm_up(MODEL_PATH)
    except Exception:  # noqa: BLE001 - the first render reports the real error
        pass


class LiveStream(QObject):
    """Plays PCM16 chunks as they arrive while later chunks are still generating.

    The QAudioSink lives on its own thread: starting a WASAPI stream blocks for
    100-400 ms, which froze the UI when it ran on the UI thread. The public
    methods are called from the UI thread and only queue work to the audio thread.
    """

    finished = Signal()  # all audio played (natural end) or stop() was called
    _feed = Signal(bytes)
    _control = Signal(str)
    _volume = Signal(float)

    def __init__(self, volume: float):
        super().__init__()
        self.paused = False
        self.played_usecs = 0
        self.error: str | None = None
        self._initial_volume = volume
        self._ended = False
        self._closed = False
        self._thread = QThread()
        self.moveToThread(self._thread)
        self._thread.started.connect(self._open)
        self._feed.connect(self._on_feed)
        self._control.connect(self._on_control)
        self._volume.connect(self._on_volume)
        self._thread.start()

    # UI-thread API
    def feed(self, pcm: bytes) -> None:
        self._feed.emit(pcm)

    def end_input(self) -> None:
        self._control.emit("end")

    def set_volume(self, volume: float) -> None:
        self._volume.emit(volume)

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self._control.emit("pause" if self.paused else "resume")

    def stop(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._control.emit("stop")
        self._thread.quit()
        self._thread.wait(5000)
        if not self._ended:
            self._ended = True
            self.finished.emit()

    # Audio-thread side
    @Slot()
    def _open(self) -> None:
        audio_format = QAudioFormat()
        audio_format.setSampleRate(SAMPLE_RATE)
        audio_format.setChannelCount(1)
        audio_format.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), audio_format)
        self.sink.setVolume(self._initial_volume)
        self.pending = bytearray()
        self.input_done = False
        self.device = self.sink.start()
        if self.sink.error() != QtAudio.Error.NoError:
            self.error = self.sink.error().name
        self.timer = QTimer()
        self.timer.setInterval(20)
        self.timer.timeout.connect(self._pump)
        self.timer.start()

    @Slot(bytes)
    def _on_feed(self, pcm: bytes) -> None:
        self.pending += pcm
        self._pump()

    @Slot(float)
    def _on_volume(self, volume: float) -> None:
        self.sink.setVolume(volume)

    @Slot(str)
    def _on_control(self, command: str) -> None:
        if command == "end":
            self.input_done = True
        elif command == "pause":
            self.sink.suspend()
        elif command == "resume":
            self.sink.resume()
        elif command == "stop":
            self._close_sink()

    def _close_sink(self) -> None:
        if self.timer.isActive():
            self.timer.stop()
            self.sink.stop()

    def _pump(self) -> None:
        if not self.timer.isActive() or self.paused:
            return
        self.played_usecs = self.sink.processedUSecs()
        if self.pending:
            size = min(len(self.pending), self.sink.bytesFree())
            if size > 0:
                written = self.device.write(bytes(self.pending[:size]))
                del self.pending[: max(0, written)]
        elif self.input_done and self.sink.state() == QtAudio.State.IdleState:
            self._close_sink()
            self._ended = True
            self.finished.emit()


class GenerationWorker(QThread):
    progress = Signal(str)
    chunk_ready = Signal(bytes)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, text: str, voice: str, speed: float, output: Path, pronunciations: Path):
        super().__init__()
        self.text = text
        self.voice = voice
        self.speed = speed
        self.output = output
        self.pronunciations = pronunciations

    def run(self) -> None:
        try:
            from engine.generate_misaki import generate_to_wav, load_pronunciations, to_pcm16

            result = generate_to_wav(
                text=self.text,
                voice=self.voice,
                speed=self.speed,
                output=self.output,
                model_path=MODEL_PATH,
                voices_path=VOICES_PATH,
                progress=self.progress.emit,
                on_chunk=lambda audio: self.chunk_ready.emit(to_pcm16(audio).tobytes()),
                pronunciations=load_pronunciations(self.pronunciations),
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(result)


class MainWindow(QMainWindow):
    def __init__(self, preview_path: Path):
        super().__init__()
        self.preview_path = preview_path
        self.pronunciations_path = preview_path.parent / "pronunciations.txt"
        self.worker: GenerationWorker | None = None
        self.stream: LiveStream | None = None
        self.scrubbing = False
        self.warm_up_started = False
        self.streamed_ms = 0  # audio handed to the live stream so far
        self.stream_clock = QTimer(self)
        self.stream_clock.setInterval(100)
        self.stream_clock.timeout.connect(self._show_stream_time)
        self.voice_ids = voice_names(VOICES_PATH)
        self.assets_ready = MODEL_PATH.is_file() and VOICES_PATH.is_file() and bool(self.voice_ids)

        self.setWindowTitle("Lilt — Local Voice Studio")
        self.setMinimumSize(1040, 700)
        self.resize(1220, 800)

        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.82)
        self.player.playbackStateChanged.connect(self._playback_state_changed)
        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.errorOccurred.connect(self._playback_error)

        self._build_ui()
        self._refresh_generate_state()
        if not self.assets_ready:
            self._set_status(
                "Local model or voice files are missing from assets/models.",
                error=True,
            )

    def _build_ui(self) -> None:
        page = QWidget()
        page.setObjectName("page")
        outer = QHBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        rail = QFrame()
        rail.setObjectName("sidebar")
        rail.setFixedWidth(218)
        rail_layout = QVBoxLayout(rail)
        rail_layout.setContentsMargins(24, 28, 22, 24)
        rail_layout.setSpacing(0)

        logo_row = QHBoxLayout()
        mark = QLabel("L")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(32, 32)
        mark.setStyleSheet(
            "background:#bf7450;color:white;border-radius:9px;font-size:18px;font-weight:800;"
        )
        brand = QLabel("LILT")
        brand.setObjectName("brand")
        logo_row.addWidget(mark)
        logo_row.addSpacing(10)
        logo_row.addWidget(brand)
        logo_row.addStretch()
        rail_layout.addLayout(logo_row)
        rail_layout.addSpacing(54)

        nav_label = QLabel("WORKSPACE")
        nav_label.setObjectName("railEyebrow")
        rail_layout.addWidget(nav_label)
        rail_layout.addSpacing(12)
        active = QLabel("  ◉    Create audio")
        active.setFixedHeight(42)
        active.setStyleSheet(
            "color:#fff5ef;background:#292d3b;border-radius:9px;font-weight:700;"
        )
        rail_layout.addWidget(active)
        rail_layout.addStretch()

        offline = QFrame()
        offline.setStyleSheet("background:#222735;border:1px solid #353a48;border-radius:12px;")
        offline_layout = QVBoxLayout(offline)
        offline_layout.setContentsMargins(13, 13, 13, 13)
        offline_layout.setSpacing(7)
        offline_title = QLabel("●  ON-DEVICE")
        offline_title.setStyleSheet("color:#a6d5b6;font-size:10px;font-weight:800;letter-spacing:1px;")
        offline_copy = QLabel("Your words stay on this computer.")
        offline_copy.setObjectName("railCopy")
        offline_copy.setWordWrap(True)
        offline_layout.addWidget(offline_title)
        offline_layout.addWidget(offline_copy)
        rail_layout.addWidget(offline)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(34, 28, 34, 26)
        content_layout.setSpacing(18)

        header = QVBoxLayout()
        header.setSpacing(5)
        eyebrow = QLabel("LOCAL VOICE STUDIO")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Make words sound natural.")
        title.setObjectName("title")
        subtitle = QLabel("Write a passage, choose a voice, and create audio right here on your PC.")
        subtitle.setObjectName("subtitle")
        header.addWidget(eyebrow)
        header.addWidget(title)
        header.addWidget(subtitle)
        content_layout.addLayout(header)

        work_row = QHBoxLayout()
        work_row.setSpacing(16)
        work_row.addWidget(self._build_editor_card(), 7)
        work_row.addWidget(self._build_settings_card(), 4)
        content_layout.addLayout(work_row, 1)
        content_layout.addWidget(self._build_player_card())

        status_row = QHBoxLayout()
        self.status = QLabel("Ready when you are.")
        self.status.setObjectName("status")
        status_row.addWidget(self.status)
        status_row.addStretch()
        pronunciations_button = QPushButton("Pronunciations…")
        pronunciations_button.setToolTip("Tell Lilt how to say names and other unknown words.")
        pronunciations_button.clicked.connect(self._open_pronunciations)
        status_row.addWidget(pronunciations_button)
        self.generate_button = QPushButton("Create audio  →")
        self.generate_button.setObjectName("primary")
        self.generate_button.setMinimumWidth(160)
        self.generate_button.clicked.connect(self._start_generation)
        status_row.addWidget(self.generate_button)
        content_layout.addLayout(status_row)

        outer.addWidget(rail)
        outer.addWidget(content, 1)
        self.setCentralWidget(page)

    def _build_editor_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("editorCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        label = QLabel("Your script")
        label.setObjectName("sectionTitle")
        self.word_count = QLabel("0 words")
        self.word_count.setObjectName("muted")
        top.addWidget(label)
        top.addStretch()
        top.addWidget(self.word_count)
        layout.addLayout(top)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText(
            "Paste or write something here…\n\nA short passage works best while we’re tuning the local voice engine."
        )
        self.editor.textChanged.connect(self._text_changed)
        layout.addWidget(self.editor, 1)

        hint = QLabel("English text  ·  Processed locally")
        hint.setObjectName("muted")
        layout.addWidget(hint)
        return card

    def _build_settings_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        voice_title = QLabel("Voice")
        voice_title.setObjectName("sectionTitle")
        layout.addWidget(voice_title)
        self.voice_combo = QComboBox()
        for voice_id in self.voice_ids:
            self.voice_combo.addItem(voice_label(voice_id), voice_id)
        selected = self.voice_combo.findData("af_heart")
        if selected >= 0:
            self.voice_combo.setCurrentIndex(selected)
        self.voice_combo.setEnabled(bool(self.voice_ids))
        layout.addWidget(self.voice_combo)

        voice_hint = QLabel("English voices included in the local pack")
        voice_hint.setObjectName("muted")
        voice_hint.setWordWrap(True)
        layout.addWidget(voice_hint)
        layout.addSpacing(13)

        speed_row = QHBoxLayout()
        speed_title = QLabel("Speaking speed")
        speed_title.setObjectName("sectionTitle")
        self.speed_value = QLabel("1.00×")
        self.speed_value.setStyleSheet("color:#9a674b;font-weight:700;")
        speed_row.addWidget(speed_title)
        speed_row.addStretch()
        speed_row.addWidget(self.speed_value)
        layout.addLayout(speed_row)

        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(60, 140)
        self.speed_slider.setSingleStep(5)
        self.speed_slider.setPageStep(10)
        self.speed_slider.setValue(100)
        self.speed_slider.valueChanged.connect(self._speed_changed)
        layout.addWidget(self.speed_slider)

        speed_labels = QHBoxLayout()
        left = QLabel("Slower")
        left.setObjectName("muted")
        right = QLabel("Faster")
        right.setObjectName("muted")
        speed_labels.addWidget(left)
        speed_labels.addStretch()
        speed_labels.addWidget(right)
        layout.addLayout(speed_labels)
        layout.addStretch()

        note = QLabel("Model: Kokoro · CPU inference")
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        return card

    def _build_player_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        top = QHBoxLayout()
        title = QLabel("Audio preview")
        title.setObjectName("sectionTitle")
        self.duration_label = QLabel("00:00 / 00:00")
        self.duration_label.setObjectName("muted")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.duration_label)
        layout.addLayout(top)

        controls = QHBoxLayout()
        self.play_button = QPushButton("▶")
        self.play_button.setObjectName("play")
        self.play_button.setEnabled(False)
        self.play_button.clicked.connect(self._toggle_playback)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._stop_playback)
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 0)
        self.seek_slider.setEnabled(False)
        self.seek_slider.sliderPressed.connect(self._begin_scrubbing)
        self.seek_slider.sliderReleased.connect(self._finish_scrubbing)
        volume_label = QLabel("Vol")
        volume_label.setObjectName("muted")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setObjectName("volumeSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(82)
        self.volume_slider.setFixedWidth(76)
        self.volume_slider.valueChanged.connect(self._volume_changed)
        self.save_button = QPushButton("Save audio")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._save_audio)
        controls.addWidget(self.play_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.seek_slider, 1)
        controls.addWidget(volume_label)
        controls.addWidget(self.volume_slider)
        controls.addWidget(self.save_button)
        layout.addLayout(controls)
        return card

    def _text_changed(self) -> None:
        words = self.editor.toPlainText().split()
        count = len(words)
        self.word_count.setText(f"{count} word" + ("" if count == 1 else "s"))
        if count and self.assets_ready and not self.warm_up_started:
            # Load the model once the user starts typing, not at launch, so an idle
            # window stays small. Daemon thread: it must not block exit.
            self.warm_up_started = True
            threading.Thread(target=_warm_up_engine, name="lilt-warm-up", daemon=True).start()
        self._refresh_generate_state()

    def _speed_changed(self, value: int) -> None:
        self.speed_value.setText(f"{value / 100:.2f}×")

    def _refresh_generate_state(self) -> None:
        busy = self.worker is not None and self.worker.isRunning()
        self.generate_button.setEnabled(self.assets_ready and bool(self.editor.toPlainText().strip()) and not busy)
        self.generate_button.setText("Creating…" if busy else "Create audio  →")

    def _set_status(self, message: str, error: bool = False) -> None:
        self.status.setText(message)
        self.status.setProperty("error", "true" if error else "false")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _start_generation(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text or self.worker is not None and self.worker.isRunning():
            return
        if not self.assets_ready:
            self._set_status("Add the local model and voice files under assets/models first.", error=True)
            return

        self._stop_stream()
        self.player.stop()
        self.player.setSource(QUrl())
        self.play_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.seek_slider.setEnabled(False)
        self.save_button.setEnabled(False)
        self._set_status("Preparing local generation…")

        self.worker = GenerationWorker(
            text=text,
            voice=str(self.voice_combo.currentData()),
            speed=self.speed_slider.value() / 100.0,
            output=self.preview_path,
            pronunciations=self.pronunciations_path,
        )
        self.worker.progress.connect(self._set_status)
        self.worker.chunk_ready.connect(self._play_chunk)
        self.worker.succeeded.connect(self._generation_succeeded)
        self.worker.failed.connect(self._generation_failed)
        self.worker.finished.connect(self._worker_finished)
        self.worker.start()
        # Open the audio device while the first chunk is synthesized (~0.6 s saved).
        self._open_stream()
        self._refresh_generate_state()

    def _open_stream(self) -> None:
        if self.stream is not None or QMediaDevices.defaultAudioOutput().isNull():
            return
        self.stream = LiveStream(self.volume_slider.value() / 100.0)
        self.stream.finished.connect(self._stream_finished)
        self.streamed_ms = 0
        self.stream_clock.start()
        self.play_button.setEnabled(True)
        self.stop_button.setEnabled(True)
        self._refresh_play_button()

    def _play_chunk(self, pcm: bytes) -> None:
        self._open_stream()
        if self.stream is not None:
            self.stream.feed(pcm)
            self.streamed_ms += len(pcm) * 1000 // (2 * SAMPLE_RATE)  # mono PCM16

    def _show_stream_time(self) -> None:
        if self.stream is None:
            self.stream_clock.stop()
            return
        self._update_duration_label(self.stream.played_usecs // 1000, self.streamed_ms)

    def _stop_stream(self) -> None:
        if self.stream is not None:
            self.stream.stop()

    def _stream_finished(self) -> None:
        stream = self.sender()
        if stream is None or stream is not self.stream:
            return  # a queued signal from a stream that was already replaced
        self.stream = None
        stream.stop()  # joins the audio thread; no-op if stop() sent this signal
        has_preview = self.player.source().isLocalFile()
        self.play_button.setEnabled(has_preview)
        self.stop_button.setEnabled(has_preview)
        self._refresh_play_button()

    def _stop_playback(self) -> None:
        self._stop_stream()
        self.player.stop()

    def _volume_changed(self, value: int) -> None:
        self.audio_output.setVolume(value / 100.0)
        if self.stream is not None:
            self.stream.set_volume(value / 100.0)

    def _generation_succeeded(self, result: dict[str, object]) -> None:
        if self.stream is not None:
            self.stream.end_input()
        self.player.setSource(QUrl.fromLocalFile(str(result["path"])))
        self.play_button.setEnabled(True)
        self.stop_button.setEnabled(True)
        self.seek_slider.setEnabled(True)
        self.save_button.setEnabled(True)
        message = f"Ready · {format_time(int(float(result['duration']) * 1000))} of audio created locally."
        spelled = result.get("spelled_out") or []
        if spelled:
            message += f" Spelled out: {', '.join(spelled)} (fix in Pronunciations…)."
        self._set_status(message)

    def _open_pronunciations(self) -> None:
        if not self.pronunciations_path.exists():
            self.pronunciations_path.write_text(PRONUNCIATIONS_HEADER, encoding="utf-8")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.pronunciations_path)))

    def _generation_failed(self, message: str) -> None:
        self._stop_stream()
        self._set_status(message, error=True)
        QMessageBox.warning(self, "Could not create audio", message)

    def _worker_finished(self) -> None:
        self.worker = None
        self._refresh_generate_state()

    def _toggle_playback(self) -> None:
        if self.stream is not None:
            self.stream.toggle_pause()
            self._refresh_play_button()
            return
        state = self.player.playbackState()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _playback_state_changed(self, _state: QMediaPlayer.PlaybackState) -> None:
        self._refresh_play_button()

    def _refresh_play_button(self) -> None:
        if self.stream is not None:
            playing = not self.stream.paused
        else:
            playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("Ⅱ" if playing else "▶")

    def _position_changed(self, position: int) -> None:
        if not self.scrubbing:
            self.seek_slider.setValue(position)
        self._update_duration_label(position, self.player.duration())

    def _duration_changed(self, duration: int) -> None:
        self.seek_slider.setRange(0, max(0, duration))
        self._update_duration_label(self.player.position(), duration)

    def _update_duration_label(self, position: int, duration: int) -> None:
        self.duration_label.setText(f"{format_time(position)} / {format_time(duration)}")

    def _begin_scrubbing(self) -> None:
        self.scrubbing = True

    def _finish_scrubbing(self) -> None:
        streaming = self.stream is not None
        if streaming:
            # Seeking hands the rest of the preview over to the full-WAV player.
            self._stop_stream()
        self.player.setPosition(self.seek_slider.value())
        if streaming:
            self.player.play()
        self.scrubbing = False

    def _save_audio(self) -> None:
        if not self.preview_path.is_file():
            return
        destination, chosen_filter = QFileDialog.getSaveFileName(
            self,
            "Save generated audio",
            str(Path.home() / "speech.wav"),
            ";;".join(EXPORT_FORMATS.values()),
        )
        if not destination:
            return
        destination_path = Path(destination)
        if destination_path.suffix.lower() not in EXPORT_FORMATS:
            suffix = next((key for key, label in EXPORT_FORMATS.items() if label == chosen_filter), ".wav")
            destination_path = destination_path.with_name(destination_path.name + suffix)
        try:
            export_audio(self.preview_path, destination_path)
        except Exception as exc:  # OSError or a libsndfile encoding error
            QMessageBox.critical(self, "Could not save audio", str(exc))
            return
        self._set_status(f"Saved {destination_path.suffix[1:].upper()} · {destination_path.name}")

    def _playback_error(self, _error, message: str) -> None:
        if message:
            self._set_status(f"Playback error: {message}", error=True)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker is not None and self.worker.isRunning():
            self._set_status("Please wait for the current render to finish before closing.")
            event.ignore()
            return
        self._stop_stream()
        self.player.stop()
        self.player.setSource(QUrl())
        event.accept()


def verify_bundle() -> None:
    """Render, play back and encode once: the checks build_windows.ps1 runs on the bundle."""
    from engine.generate_misaki import generate_to_wav

    with tempfile.TemporaryDirectory(prefix="lilt-verify-") as temp_dir:
        result = generate_to_wav(
            text="Hello from the offline Lilt bundle.",
            voice="af_heart",
            speed=1.0,
            output=Path(temp_dir) / "verification.wav",
            model_path=MODEL_PATH,
            voices_path=VOICES_PATH,
        )
        if result["providers"] != ["CPUExecutionProvider"] or result["frames"] <= 0:
            raise RuntimeError("Packaged inference did not produce a CPU WAV preview.")
        if len(voice_names(VOICES_PATH)) != 28:
            raise RuntimeError("The packaged voice pack does not hold the 28 English voices.")

        # The bundle leaves out unused Qt plugins: check that the
        # preview player's media backend can still open the WAV.
        app = QApplication(sys.argv[:1])
        player = QMediaPlayer()
        player.setSource(QUrl.fromLocalFile(str(result["path"])))
        deadline = time.monotonic() + 10
        while player.duration() <= 0 and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        if player.duration() <= 0:
            raise RuntimeError(f"The media backend could not open the WAV: {player.errorString()}")
        player.setSource(QUrl())
        for suffix in (".mp3", ".flac"):
            encoded = Path(temp_dir) / f"verification{suffix}"
            export_audio(Path(result["path"]), encoded)
            if encoded.stat().st_size <= 0:
                raise RuntimeError(f"Could not encode {suffix} audio in the bundle.")
        if not QMediaDevices.defaultAudioOutput().isNull():
            stream = LiveStream(0.0)
            stream.feed(bytes(4800))
            stream.stop()  # waits for the audio thread, so error is set by now
            if stream.error is not None:
                raise RuntimeError(f"Live streaming audio failed: {stream.error}")


def main() -> int:
    if "--verify-bundle" in sys.argv[1:]:
        try:
            verify_bundle()
        except Exception:
            # The windowed build has no console; an uncaught error would open a blocking dialog.
            (Path(tempfile.gettempdir()) / "lilt-verify-bundle.log").write_text(traceback.format_exc(), encoding="utf-8")
            return 1
        return 0

    app = QApplication(sys.argv)
    app.setOrganizationName("Lilt Studio")
    app.setApplicationName("Lilt")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)

    data_dir = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    data_dir.mkdir(parents=True, exist_ok=True)
    window = MainWindow(data_dir / "preview.wav")
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
