"""Local presentation choices. Never rewrite task files or service credentials."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Select, Static, Switch

from ..config import Config, ConfigModel
from .effects import SPEEDS
from .sound import CHOICES

EFFECTS = ("Fade", "Ash wash", "TV blink", "Freeze", "Off")
ACTIONS = ("done", "delete", "blocked")
SIDES = ("Automatic", "Left", "Right")


@dataclass(frozen=True)
class DisplayOptions:
    side: str = "Automatic"
    keep_today: bool = False
    done: str = "Fade"
    delete: str = "TV blink"
    blocked: str = "Freeze"
    speed_done: str = "Natural"
    speed_delete: str = "Natural"
    speed_blocked: str = "Natural"
    sound_done: str = "Silent"
    sound_delete: str = "Silent"
    sound_blocked: str = "Silent"
    bell_done: bool = False
    bell_delete: bool = False
    bell_blocked: bool = False

    @staticmethod
    def location(config: ConfigModel) -> Path:
        # todo-zen stores its profile outside iCloud. Keep these choices
        # beside that local profile and never in a shared project directory.
        path = Config._path if Config._instance is config else None
        return (path or config.get_config_path()).with_suffix(".display.json")

    @classmethod
    def read(cls, config: ConfigModel) -> "DisplayOptions":
        path = cls.location(config)
        if path.is_symlink() or not path.is_file():
            return cls()
        try:
            with path.open("rb") as stream:
                data = json.loads(stream.read(4097))
            if not isinstance(data, dict):
                return cls()
            checked = {}
            for field in fields(cls):
                name = field.name
                value = data.get(name)
                if name in ACTIONS:
                    if value in EFFECTS:
                        checked[name] = value
                elif name.startswith("speed_"):
                    if isinstance(value, str) and value in SPEEDS:
                        checked[name] = value
                elif name.startswith("sound_"):
                    if value in CHOICES:
                        checked[name] = value
                elif name == "side":
                    if value in SIDES:
                        checked[name] = value
                elif type(value) is bool:
                    checked[name] = value
            return cls(**checked)
        except (ValueError, OSError, RecursionError):
            return cls()

    def save(self, config: ConfigModel) -> None:
        path = self.location(config)
        if path.is_symlink():
            raise OSError("Choose a regular display settings file.")
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as stream:
            temp = Path(stream.name)
            try:
                json.dump(asdict(self), stream, indent=2)
                stream.write("\n")
                stream.close()
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)


class DisplaySettings(ModalScreen[DisplayOptions | None]):
    """Small, keyboard-friendly preference editor with explicit save and cancel."""

    BINDINGS = [("escape", "dismiss", "Cancel"), ("ctrl+s", "save", "Save")]

    def __init__(self, current: DisplayOptions):
        super().__init__()
        self.current = current

    def compose(self) -> ComposeResult:
        with Vertical(id="display-dialog"):
            yield Static("Workspace   /   Display & effects", classes="eyebrow")
            with VerticalScroll(id="display-choices"):
                yield Static("Task list side on wide screens")
                yield Select([(s, s) for s in SIDES], value=self.current.side, id="side", allow_blank=False)
                yield Static("Keep tasks completed today in Today until midnight")
                yield Switch(value=self.current.keep_today, id="keep-today")
                for action in ACTIONS:
                    yield Static(action.title() + "   /   Animation")
                    yield Select(
                        [(s, s) for s in EFFECTS], value=getattr(self.current, action), id=action, allow_blank=False
                    )
                    yield Static("Speed on " + action)
                    yield Select(
                        [(s, s) for s in SPEEDS],
                        value=getattr(self.current, "speed_" + action),
                        id="speed-" + action,
                        allow_blank=False,
                    )
                    yield Static("Task sound on " + action)
                    yield Select(
                        [(s, s) for s in CHOICES],
                        value=getattr(self.current, "sound_" + action),
                        id="sound-" + action,
                        allow_blank=False,
                    )
                    yield Static("Ring terminal bell on " + action)
                    yield Switch(value=getattr(self.current, "bell_" + action), id="bell-" + action)
            yield Button("Save   Ctrl+S", id="display-save", variant="primary")
            yield Button("Cancel   Esc", id="display-cancel")

    def action_save(self):
        self.dismiss(
            DisplayOptions(
                side=str(self.query_one("#side", Select).value),
                keep_today=self.query_one("#keep-today", Switch).value,
                done=str(self.query_one("#done", Select).value),
                delete=str(self.query_one("#delete", Select).value),
                blocked=str(self.query_one("#blocked", Select).value),
                speed_done=str(self.query_one("#speed-done", Select).value),
                speed_delete=str(self.query_one("#speed-delete", Select).value),
                speed_blocked=str(self.query_one("#speed-blocked", Select).value),
                sound_done=str(self.query_one("#sound-done", Select).value),
                sound_delete=str(self.query_one("#sound-delete", Select).value),
                sound_blocked=str(self.query_one("#sound-blocked", Select).value),
                bell_done=self.query_one("#bell-done", Switch).value,
                bell_delete=self.query_one("#bell-delete", Switch).value,
                bell_blocked=self.query_one("#bell-blocked", Switch).value,
            )
        )

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "display-save":
            self.action_save()
        elif event.button.id == "display-cancel":
            self.dismiss(None)
