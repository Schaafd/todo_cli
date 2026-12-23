"""Explicit local-only dictation into the terminal's editable quick-add field."""

import asyncio
import os
from pathlib import Path
from threading import Event

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ..config import ConfigModel
from ..presentation import MINT
from ..services.voice_input import LocalTranscriber


def capture(path: Path, seconds: int, cancelled: Event) -> str:
    """Read in short chunks so Escape also stops the microphone."""
    import sounddevice as sd

    if cancelled.is_set():
        return ""
    # A specified local model avoids implicit downloads. Do not inspect
    # API keys, invoke a cloud fallback, write a file or log the transcript.
    transcriber = LocalTranscriber(model_path=str(path))
    audio = bytearray()
    with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16", blocksize=1600) as stream:
        for _ in range(seconds * 10):
            if cancelled.is_set():
                return ""
            block, lost = stream.read(1600)
            if lost:
                raise OSError("The microphone couldn't keep up.")
            audio.extend(block)
    if cancelled.is_set():
        return ""
    text = transcriber.transcribe(bytes(audio), sample_rate=16000).text
    return " ".join(text.split()) if not cancelled.is_set() else ""


class SpeakTask(ModalScreen[str | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, config: ConfigModel):
        super().__init__()
        self.cancelled = Event()
        try:
            self.seconds = max(2, min(15, round(float(config.voice_default_duration))))
        except (ValueError, TypeError, OverflowError):
            self.seconds = 5
        model = os.environ.get("TASK_ZEN_VOICE_MODEL", config.voice_model_path)
        self.path: Path | None = None
        self.ready = False
        if isinstance(model, str) and model.strip():
            try:
                path = Path(model).expanduser()
                if path.is_dir():
                    import sounddevice  # noqa: F401

                    self.path = path
                    self.ready = LocalTranscriber().is_available()
            except (OSError, ImportError, RuntimeError, ValueError):
                # A moved model, unsupported device or corrupt path should
                # leave the editable Quick add route available.
                pass

    def compose(self) -> ComposeResult:
        with Vertical(id="speech-dialog"):
            yield Static(Text("Speak a task", f"bold {MINT}"))
            message = (
                f"Record {self.seconds} seconds on this device. Review the words before adding anything."
                if self.ready
                else "Use keyboard dictation in Quick add. For offline recording, install with TODO_VOICE=1 "
                "and set TASK_ZEN_VOICE_MODEL to an unzipped Vosk model folder."
            )
            yield Static(message, id="speech-hint")
            if self.ready:
                yield Button("Record on device", id="record-local", variant="primary")
            yield Button("Open Quick add", id="type-instead")
            yield Button("Cancel   Esc", id="speech-cancel")

    def action_cancel(self):
        self.cancelled.set()
        self.dismiss(None)

    def on_unmount(self):
        self.cancelled.set()

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "record-local" and self.ready and self.path:
            self.query_one("#record-local", Button).disabled = True
            self.query_one("#speech-hint", Static).update(
                f"Listening for {self.seconds} seconds…   Esc stops recording"
            )
            self.listen(self.path)
        elif event.button.id == "type-instead":
            self.cancelled.set()
            self.dismiss("")
        elif event.button.id == "speech-cancel":
            self.action_cancel()

    @work(exclusive=True)
    async def listen(self, path: Path):
        try:
            draft = await asyncio.to_thread(capture, path, self.seconds, self.cancelled)
            hint = "No words detected. Try again or use Quick add."
        except Exception:
            # Backend errors can contain local file paths or device identifiers.
            draft = ""
            hint = "Check microphone access and your offline model. You can also use Quick add."
        if self.cancelled.is_set() or not self.is_mounted:
            return
        if draft:
            self.dismiss(draft)
        else:
            self.query_one("#speech-hint", Static).update(hint)
            self.query_one("#record-local", Button).disabled = False
