"""A keyboard-only review step for portable copies, new tasks and calendar blocks."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, Static
from textual.widgets.option_list import Option

from ..application import handoff, transfer
from ..application.task_tools import workspace
from ..core.errors import ValidationError
from ..domain import Todo
from ..storage import Storage
from .studio import ERRORS, heading

TITLES = {"import": "Import tasks", "export": "Export a copy", "event": "Calendar event"}


class Exchange(ModalScreen[str]):
    BINDINGS = [
        ("escape", "dismiss", "Back"),
        Binding("ctrl+s", "save", "Save", priority=True),
        Binding("ctrl+f", "flatten", "Separate tasks", priority=True),
    ]

    def __init__(self, store: Storage, mode: str, selected: Todo | None, project: str | None):
        super().__init__()
        self.store, self.mode, self.item, self.project = store, mode, selected, project
        self.flat = False
        self.review_path: Path | None = None
        self.source: list[Todo] = []
        self.plan: transfer.ImportReview | None = None
        self.output: str | None = None

    def compose(self) -> ComposeResult:
        filename = ""
        target = self.project or ("Original projects" if self.mode == "import" else "All projects")
        if self.mode != "import":
            prefix = "event" if self.mode == "event" else "task-zen"
            extension = ".ics" if self.mode == "event" else ".json"
            filename = f"~/{prefix}-{datetime.now():%Y%m%d-%H%M%S}{extension}"
        if self.mode == "event":
            target = ".ics"
        with Vertical(classes="zen-card"):
            yield Static(heading(f"{TITLES[self.mode]}   ·   {target}"), classes="zen-title")
            yield Input(filename, placeholder="Path to your task file…", id="file-path", select_on_focus=False)
            yield Static("", id="file-info", classes="zen-meta", markup=False)
            yield OptionList(id="file-review", markup=False)
            yield Static(self.instructions, classes="zen-foot", markup=False)

    @property
    def instructions(self):
        return "Enter  Review    Ctrl+S  Save    Esc  Back" + (
            "\nCtrl+F  " + ("Keep subtasks" if self.flat else "Separate subtasks") if self.mode == "import" else "")

    def on_mount(self):
        self.query_one(Input).focus()
        self.reset()

    def reset(self, message=None):
        self.plan = self.output = self.review_path = None
        self.source = []
        self.query_one(OptionList).clear_options()
        hint = "Title and time only · review in Calendar" if self.mode == "event" else "JSON · CSV · TSV · MD · TXT · ICS"
        self.query_one("#file-info", Static).update(message or hint)
        self.query_one(".zen-foot", Static).update(self.instructions)

    def on_input_changed(self):
        self.reset()

    def action_flatten(self):
        if self.mode == "import":
            self.flat = not self.flat
            self.reset()
            if self.query_one(Input).value.strip():
                self.on_input_submitted()

    def on_input_submitted(self):
        self.reset()
        value = self.query_one(Input).value.strip()
        if not value:
            self.reset("Enter a path such as ~/tasks.json")
            return
        try:
            path = Path(value).expanduser().absolute()
            if self.mode == "import":
                self.source = transfer.read(path)
                with workspace(self.store.config) as data:
                    self.plan = transfer.review(self.source, data, project=self.project, flatten=self.flat)
                rows = self.plan.additions
                status = f"{len(rows)} new · {self.plan.duplicates} skipped · {self.plan.detached} missing links"
            else:
                if path.exists() or path.is_symlink():
                    raise ValidationError("File exists. Choose a new name.")
                if self.mode == "event":
                    from icalendar import Calendar
                    if not self.item or path.suffix.lower() != ".ics":
                        raise ValidationError("Choose a filename ending in .ics")
                    rows = [self.item]
                    self.output = handoff.event(self.item)
                    event, = Calendar.from_ical(self.output).walk("VEVENT")
                    status = event.decoded("dtstart").astimezone().strftime("%a %d %b at %H:%M")
                    status += event.decoded("dtend").astimezone().strftime(" → %H:%M")
                else:
                    rows = self.store.load_project(self.project)[1] if self.project else self.store.get_all_todos()
                    self.output = handoff.copy(rows, path.suffix.lower())
                    status = f"{len(rows)} tasks · includes completed · new file"
            if len(rows) > 250:
                status += " · first 250 shown"
            self.query_one("#file-info", Static).update(status)
            self.query_one(OptionList).set_options(
                Option(Text(f"{'↳ ' if t.parent_id else ''}{t.text}  #{t.project}")) for t in rows[:250])
            self.review_path = path
        except (*ERRORS, RuntimeError) as error:
            self.reset(str(error))
            self.notify(str(error), severity="error")

    def action_save(self):
        if self.review_path is None:
            self.on_input_submitted()
            return
        try:
            if self.plan is not None:
                if not self.plan.additions:
                    self.dismiss("No new tasks to add.")
                    return
                with workspace(self.store.config) as data:
                    current = transfer.review(self.source, data, project=self.project, flatten=self.flat)
                    if current != self.plan:
                        raise ValidationError("Tasks changed. Press Enter to review.")
                    current.save(data)
                self.dismiss(f"Added {len(current.additions)} tasks. Press u to undo.")
            elif self.output is not None:
                handoff.create_copy(self.review_path, self.output)
                hint = "Open in Calendar to save" if self.mode == "event" else "Saved a copy"
                self.dismiss(f"{hint} · {self.review_path}")
        except ERRORS as error:
            self.reset(str(error))
            self.notify(str(error), severity="error")


class MediaEntry(ModalScreen[str]):
    """Attaching a file never opens it or uploads the original."""

    BINDINGS = [("escape", "dismiss", "Back")]

    def __init__(self, store, task, remote):
        super().__init__()
        self.store, self.subject, self.remote = store, task, remote

    def compose(self):
        label = "Add a link" if self.remote else "Attach a photo or video"
        note = ("The link becomes part of the description. It opens only when you choose it."
                if self.remote else "JPEG up to 24 MB or MP4, MOV or M4V up to 100 MB. "
                "Keep the original here. Only a file ID syncs.")
        with Vertical(classes="zen-card media-entry"):
            yield Static(heading(label), classes="zen-title")
            yield Input(placeholder="https://…" if self.remote else "~/Pictures/…", id="media-input")
            yield Static(note, classes="media-help", markup=False)
            yield Static("Enter  Add    Esc  Cancel", classes="zen-foot")

    def on_mount(self):
        self.query_one(Input).focus()

    def on_input_submitted(self):
        from ..application import media
        value = self.query_one(Input).value.strip()
        try:
            if not value:
                raise ValueError("Paste a link." if self.remote else "Enter a path to a photo or video.")
            media.attach(self.store, self.subject, value, remote=self.remote)
        except ERRORS as error:
            self.query_one(".media-help", Static).update(str(error))
            return
        self.dismiss("Link added." if self.remote else "Reference added. Keep the original here.")
