"""Explicit local playback for the packaged soundscapes and short task tones."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from time import monotonic

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

SOUNDS = Path(__file__).resolve().parents[1] / "macos" / "Sounds"
TRACKS = {"Brook": "Forest stream", "Rain": "Rain & distant thunder", "Satie": "Satie · Gymnopédie No. 1"}
TONES = ("Check", "Bloom", "Drop", "Bowl", "Embers", "Blink", "Frost")
CHOICES = ("Silent", "Match", *TONES)
MATCH = {"Fade": "Check", "Ash wash": "Embers", "TV blink": "Blink", "Freeze": "Frost"}
DEFAULTS = {"done": "Check", "delete": "Blink", "blocked": "Frost"}


def player_command(name: str) -> list[str]:
    # Audio comes exclusively from a closed set of installed assets. Nothing
    # from task text, metadata or a shared path can become a player argument.
    if name not in TRACKS and name not in TONES:
        raise ValueError("Unknown sound")
    path = SOUNDS / f"{name}.m4a"
    if not path.is_file() or path.is_symlink():
        raise OSError("Missing installed sound.")
    if sys.platform == "darwin":
        return ["/usr/bin/afplay", "-v", "0.40", str(path)]
    binary = shutil.which("ffplay")
    if not binary or not os.path.isabs(binary):
        raise OSError("Install ffplay to use local audio.")
    return [
        binary,
        "-nodisp",
        "-autoexit",
        "-loglevel",
        "quiet",
        "-volume",
        "40",
        "-protocol_whitelist",
        "file",
        str(path),
    ]


def play(name: str) -> subprocess.Popen:
    return subprocess.Popen(
        player_command(name),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=SOUNDS,
    )


def finish(process: subprocess.Popen | None) -> None:
    if process and process.poll() is None:
        try:
            process.terminate()
            process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class Audio:
    def __init__(self) -> None:
        self.track: str | None = None
        self.music: subprocess.Popen | None = None
        self.tone: subprocess.Popen | None = None
        self.started = 0.0

    def select(self, name: str) -> None:
        self.stop()
        self.music = play(name)
        self.track = name
        self.started = monotonic()

    def hit(self, action: str, effect: str, choice: str) -> None:
        if choice != "Silent":
            finish(self.tone)
            self.tone = play(MATCH.get(effect, DEFAULTS[action]) if choice == "Match" else choice)

    def poll(self) -> None:
        """Reap children and repeat a track only after a successful play."""
        if self.tone and self.tone.poll() is not None:
            result = self.tone.returncode
            self.tone = None
            if result:
                raise OSError("Check the audio output.")
        if self.music and self.track and self.music.poll() is not None:
            if self.music.returncode != 0 or monotonic() - self.started < 2:
                self.stop()
                raise OSError("Check the audio output.")
            self.select(self.track)

    def stop(self) -> None:
        finish(self.music)
        self.music = None
        self.track = None

    def close(self) -> None:
        self.stop()
        finish(self.tone)
        self.tone = None


class Soundscapes(ModalScreen[str | None]):
    BINDINGS = [("escape", "dismiss", "Back"), ("0", "stop", "Stop")]
    BINDINGS += [(str(i), f"play('{name}')", label) for i, (name, label) in enumerate(TRACKS.items(), 1)]

    def __init__(self, current: str | None):
        super().__init__()
        self.current = current

    def compose(self) -> ComposeResult:
        with Vertical(id="sound-dialog"):
            yield Static("♪   Soundscapes   /   Local playback", classes="eyebrow")
            with VerticalScroll():
                for i, (name, label) in enumerate(TRACKS.items(), 1):
                    yield Button(f"{i}   {label}", id=name, variant="primary" if self.current == name else "default")
                yield Button("0   Stop music", id="stop-music", disabled=self.current is None)
                yield Static("Loops until you stop, use dictation or quit. Esc keeps the current sound.")

    def action_stop(self):
        self.dismiss("Off")

    def action_play(self, name: str):
        self.dismiss(name)

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "stop-music":
            self.action_stop()
        elif event.button.id in TRACKS:
            self.dismiss(event.button.id)
