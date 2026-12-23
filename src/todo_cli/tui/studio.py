"""Small, keyboard-first task tools. No shell or command evaluation."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, OptionList, Static, TextArea
from textual.widgets.option_list import Option

from .. import access
from ..application import capture, planner, task_reports
from ..application.task_focus import LocalFocus
from ..application.task_tools import workspace
from ..cli.companion import LISTS, SCREENS
from ..core.errors import TodoCliError, ValidationError
from ..domain import Todo, TodoStatus
from ..domain.schedule import schedule_label
from ..domain.order import manual_key
from ..presentation import IRIS, MINT, MUTED, PEACH, ROSE, SKY
from ..services.operation_history import OperationHistory
from ..storage import Storage
from .changes import change_one, reorder_tasks

ERRORS = (TodoCliError, ValueError, OSError)
ACTIONS = (
    ("add", "Add a task", "a"),
    ("editor", "Full editor", "n"),
    ("batch", "Add multiple tasks", "Shift+A"),
    ("repeat", "Repeat selected task", ""),
    ("format", "Format title or description", ""),
    ("media", "Media  ·  Photos, video and links", ""),
    ("event", "Create a calendar event", ""),
    ("import", "Import tasks from a file", ""),
    ("export", "Export tasks to a file", ""),
    ("steps", "Turn a note into subtasks", ""),
    ("projects", "Projects", "v"),
    ("lists", "Lists, archive and cancelled tasks", ""),
    ("search", "Find a task", "/"),
    ("plan", "Reschedule selected task", "y"),
    ("overdue", "Reschedule all overdue", "Shift+Y"),
    ("focus", "Focus or take a break", "f"),
    ("board", "Board", "b"),
    ("week", "Week ahead", "w"),
    ("activity", "Activity and workload", ""),
    ("fits", "What fits?  ·  Time and energy", ""),
    ("voice", "Voice · speak a task", "Shift+V"),
    ("music", "Soundscapes", "Shift+M"),
    ("side", "Move the task list", "Shift+L"),
    ("settings", "Display, effects and sounds", ","),
    ("undo", "Undo last change", "u"),
    ("help", "Keyboard guide", "?"),
    ("start", "Getting started · practice a task", "F2"),
    ("plus", "Task Zen Plus", ""),
    ("native", "Open in the Apple app", ""),
)
PREMIUM = {"steps": "Subtasks", "board": "Boards", "week": "Week ahead"}
NATIVE = tuple((f"apple:{s}", "Apple app · " + s.replace("-", " ").capitalize(), "") for s in (*SCREENS, *LISTS))


def heading(text: str) -> Text:
    return Text(text, f"bold {MINT}")


class Picker(ModalScreen[str]):
    BINDINGS = [
        ("escape", "dismiss", "Back"),
        Binding("up", "choose(-1)", "Previous", priority=True),
        Binding("down", "choose(1)", "Next", priority=True),
    ]

    def __init__(self, title: str, entries: tuple[tuple[str, str, str], ...], *, guard=None):
        super().__init__()
        self.guard = guard
        self.title_text = title
        self.entries = entries

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card"):
            yield Static(heading(self.title_text), classes="zen-title")
            yield Input(placeholder="Type to filter…", id="action-search", select_on_focus=False)
            yield OptionList(id="action-match", markup=False)
            yield Static("↑ ↓  Choose    Enter  Open    Esc  Back", classes="zen-foot")

    def on_mount(self):
        self.filter_choices("")
        self.query_one(Input).focus()
        if self.guard:
            self.set_interval(10, self.allowed)

    def allowed(self):
        if self.guard:
            try:
                self.guard()
            except TodoCliError as error:
                self.notify(str(error), severity="warning")
                self.dismiss()
                return False
        return True

    def filter_choices(self, query):
        choices = self.query_one(OptionList)
        words = query.casefold().split()
        options = []
        for key, label, keycap in self.entries:
            if all(word in (label + " " + key).casefold() for word in words):
                text = Text(label)
                if keycap:
                    text.append("  ·  " + keycap, f"bold {SKY}")
                options.append(Option(text, id=key))
        choices.set_options(options or [Option("No matches. Try fewer words.", disabled=True)])
        choices.highlighted = 0 if options else None

    def on_input_changed(self, event: Input.Changed):
        self.filter_choices(event.value)

    def action_choose(self, delta):
        choices = self.query_one(OptionList)
        if choices.highlighted is not None:
            choices.highlighted = (choices.highlighted + delta) % choices.option_count

    def on_input_submitted(self):
        selected = self.query_one(OptionList).highlighted_option
        if selected and selected.id and self.allowed():
            self.dismiss(selected.id)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if self.allowed():
            self.dismiss(event.option.id)


class Practice(ModalScreen[bool]):
    """Learn the real keys with one disposable example. No disk or account access."""

    BINDINGS = [
        Binding("escape,q", "leave", "Close", priority=True),
        Binding("enter", "advance", "Continue", priority=True),
    ]
    STEPS = (
        ("Add a task", "Try a natural-language entry.", "a", "Add the example"),
        ("Complete it", "The date, time and project are ready.", "space", "Check it off"),
        ("Undo", "Finished by mistake? Put it back.", "u", "Undo completion"),
        ("Ready to go", "Undo restored the task. Try your own.", "enter", "Write my own task"),
    )

    def __init__(self):
        super().__init__()
        self.step = 0

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card practice"):
            yield Static(heading("Practice   ·   Nothing is saved"), classes="zen-title")
            with VerticalScroll():
                yield Static(id="practice-card")
            yield Button(id="practice-action")
            yield Static("Enter  Continue    Esc  Close", id="practice-keys", classes="zen-foot")

    def on_mount(self):
        self.render_step()

    def render_step(self):
        title, help_text, key, action = self.STEPS[self.step]
        content = Text()
        content.append(f"{self.step + 1} of 4   ", f"bold {SKY}")
        content.append(title + "\n", f"bold {MINT}")
        content.append(help_text + "\n\n")
        if self.step == 0:
            content.append("  ›  ", f"bold {MINT}")
            content.append("Buy tea tomorrow at 4 pm #home", f"bold {PEACH}")
        else:
            done = self.step == 2
            content.append("  ✓  " if done else "  ○  ", f"bold {MINT}")
            content.append("Buy tea", f"strike {MUTED}" if done else "bold")
            content.append("  ·  Done" if done else "  ·  #home", f"bold {MINT}")
            content.append("\n     Tomorrow at 4 pm", MUTED)
        if self.step == 3:
            content.append("\n\n:  All actions     ?  Keyboard guide", SKY)
            self.query_one("#practice-keys", Static).update("Esc  Finish without adding")
        self.query_one("#practice-card", Static).update(content)
        self.query_one(VerticalScroll).scroll_home(animate=False)
        cap = key.capitalize() if key in ("space", "enter") else key
        self.query_one(Button).label = f"{cap}   {action}"
        self.query_one(Button).focus()

    def on_key(self, event: events.Key):
        if event.key in ("a", "space", "u"):
            event.stop()
            event.prevent_default()
            if event.key == self.STEPS[self.step][2]:
                self.action_advance()

    def action_leave(self):
        self.dismiss(False)

    def action_advance(self):
        if self.step == len(self.STEPS) - 1:
            self.dismiss(True)
            return
        self.step += 1
        self.render_step()

    def on_button_pressed(self, event: Button.Pressed):
        event.stop()
        self.action_advance()


class Note(ModalScreen):
    BINDINGS = [("escape,enter,q", "dismiss", "Back")]

    def __init__(self, title, text, *, plus=False):
        super().__init__()
        self.title_copy, self.text, self.plus = title, text, plus

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card note"):
            yield Static(heading(self.title_copy), classes="zen-title")
            with VerticalScroll():
                yield Static(self.text, id="plus-explain" if self.plus else "learn", markup=False)
            yield Static("↑ ↓  Scroll    Enter or Esc  Back", classes="zen-foot")

    def on_mount(self):
        self.query_one(VerticalScroll).focus()


class Batch(ModalScreen):
    BINDINGS = [("escape", "back", "Back"), Binding("ctrl+s", "advance", "Review or save", priority=True)]

    def __init__(self, store: Storage, steps: bool, project: str | None):
        super().__init__()
        self.store, self.steps, self.project = store, steps, project
        self.review: list[dict[str, object]] | None = None
        self.lines: list[str] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card"):
            yield Static(heading("Break down a task" if self.steps else "Add multiple tasks"), classes="zen-title")
            tip = "Plan dinner: buy bread, set the table" if self.steps else "Buy bread tomorrow at 4 pm; call Ana #home"
            yield Static("Try  " + tip, id="passage-tip", markup=False)
            yield TextArea(id="passage", tab_behavior="focus")
            yield OptionList(id="batch-rows", markup=False)
            yield Static("Ctrl+S  Review    Esc  Cancel", id="batch-feedback", classes="zen-foot", markup=False)

    def on_mount(self):
        self.query_one(OptionList).display = False
        self.query_one(TextArea).focus()

    def action_back(self):
        if self.review is None:
            self.dismiss()
            return
        self.review = None
        self.query_one(OptionList).display = False
        self.query_one(TextArea).display = True
        self.query_one(TextArea).focus()
        self.query_one("#batch-feedback", Static).update("Ctrl+S  Review    Esc  Cancel")

    def action_advance(self):
        try:
            saving = self.review is not None
            if not saving:
                self.lines = capture.split(self.query_one(TextArea).text, steps=self.steps)
            with workspace(self.store.config) as data:
                rows = capture.prepare(data, self.lines, steps=self.steps, project=self.project)
                parsed = capture.preview(rows)
                if saving:
                    if self.review != parsed:
                        self.action_back()
                        raise ValidationError("Dates or tasks changed. Review the batch again.")
                    data.save()
            if saving:
                self.dismiss((rows[0].project, rows[0].id))
                return
            self.review = parsed
            preview = self.query_one(OptionList)
            preview.set_options([
                Option(Text.assemble(("  ↳ " if task.parent_id else "• ", MINT), task.text,
                    (f"   #{task.project}  ", SKY),
                    ((str(task.due_date.date()) if task.due_date else "") + " " + schedule_label(task), PEACH)))
                for task in rows
            ])
            self.query_one(TextArea).display = False
            preview.display = True
            preview.focus()
            self.query_one("#batch-feedback", Static).update(f"Ctrl+S  Save {len(rows)}    Esc  Edit")
        except ERRORS as error:
            self.query_one("#batch-feedback", Static).update(Text(str(error), ROSE))


class Reschedule(ModalScreen):
    BINDINGS = [
        ("escape", "dismiss", "Back"), Binding("ctrl+s", "save", "Save", priority=True),
        Binding("ctrl+w", "weekdays", "Weekdays", priority=True),
        Binding("ctrl+t", "fixed", "Exact day", priority=True),
    ]

    def __init__(self, store: Storage, task: Todo | None, project: str | None):
        super().__init__()
        self.store, self.item, self.project = store, task, project
        self.fixed = self.weekdays = False
        self.report: planner.Plan | None = None
        self.rows: list[Todo] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card"):
            title = f"Reschedule  #{self.item.id}" if self.item else "Reschedule all overdue"
            yield Static(heading(title + (f"   ·   {self.project}" if self.project else "")), classes="zen-title")
            yield Static("Start date       Tasks/day   Minutes/day", classes="zen-meta")
            with Horizontal(classes="zen-inputs"):
                yield Input(str(date.today()), id="earliest", max_length=10)
                yield Input("5", id="capacity", type="integer", max_length=2)
                yield Input("240", id="minutes", type="integer", max_length=4)
            yield Static(id="plan-mode", classes="zen-meta")
            yield OptionList(id="plan-rows", markup=False)
            yield Static(id="plan-feedback", classes="zen-foot", markup=False)

    def on_mount(self):
        try:
            self.rows = self.store.get_all_todos()
            if self.item and self.item not in self.rows:
                raise ValidationError("The task changed. Press Esc and reload with r.")
        except ERRORS as error:
            self.rows = []
            self.query_one("#plan-feedback", Static).update(Text(str(error), ROSE))
            return
        self.preview()
        self.query_one(OptionList).focus()

    def action_weekdays(self):
        self.weekdays = not self.weekdays
        self.preview()

    def action_fixed(self):
        self.fixed = not self.fixed
        self.preview()

    def on_input_changed(self):
        if self.rows:
            self.preview()

    def preview(self):
        self.report = None
        selector = self.query_one(OptionList)
        selector.clear_options()
        self.query_one("#plan-mode", Static).update(
            "Ctrl+W  " + ("Weekdays" if self.weekdays else "All days") +
            "    Ctrl+T  " + ("Exact date" if self.fixed else "Balance load")
        )
        feedback = self.query_one("#plan-feedback", Static)
        try:
            first = date.fromisoformat(self.query_one("#earliest", Input).value)
            count, minutes = (int(self.query_one(field, Input).value) for field in ("#capacity", "#minutes"))
            report = planner.plan(self.rows, task_id=self.item.id if self.item else None, overdue=not self.item,
                                  project=self.project, start=first, fixed=self.fixed,
                                  capacity=planner.Capacity(count, minutes, self.weekdays))
            options = []
            for move in report.moves:
                load = report.loads[move.target]
                when = str(move.task.due_date.date()) if move.task.due_date else "Undated"
                line = Text.assemble((f"#{move.task.id}  ", SKY), move.task.text,
                                     (f"\n{when} → {move.target}  ", MINT),
                                     (schedule_label(move.task), PEACH),
                                     (f"   {load.count} {'task' if load.count == 1 else 'tasks'} · {load.minutes} min", MUTED))
                if move.warnings:
                    line.append("\n" + " ".join(move.warnings), PEACH)
                options.append(Option(line))
            selector.set_options(options)
            self.report = report
            count = sum(move.changed for move in report.moves)
            feedback.update(f"Ctrl+S  Save {count}    Tab  Adjust    Esc  Cancel" if count else
                            "No changes needed. Esc to go back.")
        except ValueError:
            feedback.update("Use YYYY-MM-DD and whole numbers.")
        except ERRORS as error:
            feedback.update(Text(str(error), ROSE))

    def action_save(self):
        if self.report and any(move.changed for move in self.report.moves):
            try:
                self.dismiss(planner.apply(self.store, self.report))
            except ERRORS as error:
                self.report = None
                self.query_one("#plan-feedback", Static).update(Text(str(error), ROSE))


class WhatFits(ModalScreen[tuple[str, int]]):
    BINDINGS = [
        ("escape", "dismiss", "Back"), ("left", "budget(-5)", "Less time"),
        ("right", "budget(5)", "More time"), ("e", "energy", "Energy"),
    ]
    levels = ("any", "low", "medium", "high")

    def __init__(self, rows: list[Todo], project: str | None):
        super().__init__()
        self.rows, self.project = rows, project
        self.budget, self.energy = 30, "any"
        self.options: list[Todo] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card fits"):
            yield Static(heading("What fits?   ·   " + (self.project or "All projects")), classes="zen-title")
            yield Static("", id="fit-budget", markup=False)
            yield OptionList(id="fit-rows", markup=False)
            yield Static("", id="fit-status", markup=False)
            yield Static("← →  Time    e  Energy    ↑ ↓  Choose\nEnter  Show task    Esc  Back", classes="zen-foot")

    def on_mount(self):
        self.rebuild()
        self.query_one(OptionList).focus()
        self.call_after_refresh(self.rebuild)

    def on_resize(self):
        if self.is_mounted:
            self.call_after_refresh(self.rebuild)

    def rebuild(self):
        menu = self.query_one(OptionList)
        previous = menu.highlighted
        self.options = task_reports.what_fits(self.rows, self.budget, self.energy, project=self.project)
        self.query_one("#fit-budget", Static).update(Text.assemble(
            (f"  {self.budget} min", "bold " + MINT), ("    Energy  ", MUTED), (self.energy.title(), SKY)))
        menu.clear_options()
        for item in self.options:
            left = task_reports.remaining(item)
            label = "No estimate" if left is None else f"{left} min left"
            # Keep the menu to four single lines on a short display.
            row = Text.assemble((f"{label:>12}   ", SKY), item.text.replace("\n", " "), ("  #" + item.project, MUTED))
            row.truncate(max(20, menu.size.width - 5), overflow="ellipsis")
            menu.add_option(Option(row))
        if self.options:
            menu.highlighted = min(previous or 0, len(self.options) - 1)
        self.query_one("#fit-status", Static).update(
            "  Estimates subtract time logged." if self.options else "  No matches. Try more time or Any energy.")

    def action_budget(self, step):
        self.budget = min(180, max(5, self.budget + step))
        self.rebuild()

    def action_energy(self):
        self.energy = self.levels[(self.levels.index(self.energy) + 1) % len(self.levels)]
        self.rebuild()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if 0 <= event.option_index < len(self.options):
            item = self.options[event.option_index]
            self.dismiss((item.project, item.id))


class FocusClock(ModalScreen):
    BINDINGS = [
        ("escape", "dismiss", "Back"), ("space", "toggle_clock", "Start/pause"),
        ("x", "stop", "Stop"), ("a", "attach", "Attach"),
        ("left", "duration(-5)", "Shorter"), ("right", "duration(5)", "Longer"),
        ("b", "kind", "Focus/break"),
    ]

    def __init__(self, clock: LocalFocus, task: Todo | None):
        super().__init__()
        self.clock = clock
        self.item = task if task and task.is_open() else None
        self.attached = False
        self.kind: Literal["focus", "break"] = "focus"
        self.length = min(max(clock.config.pomodoro_focus_minutes, 1), 180)

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card timer-card"):
            yield Static(heading("Focus"), id="timer-task", classes="zen-title")
            yield Static("", id="timer-arc")
            with Horizontal(id="timer-center"):
                yield Button("Start", id="timer-toggle", variant="primary")
            yield Static("← →  Minutes    a  Attach    b  Break", id="timer-tips", classes="zen-meta")
            yield Static("Space  Start    Esc  Back", id="timer-hint", classes="zen-foot", markup=False)

    def on_mount(self):
        self.tick()
        self.set_interval(1, self.tick)
        self.query_one(Button).focus()

    def tick(self):
        result = self.clock.status()
        active = result["state"] != "idle"
        paused = result["state"] == "paused"
        kind = result.get("kind", self.kind)
        title = "Focus" if kind == "focus" else "Break"
        if result.get("task_id"):
            title += "  ·  #" + str(result["task_id"])
        elif not active and self.attached and self.item:
            title += f"  ·  #{self.item.id}  {self.item.text}"
        self.query_one("#timer-task", Static).update(heading(title))
        total = result.get("planned_minutes", self.length) * 60
        remain = max(0, result.get("remaining_seconds", total))
        progress = min(24, max(0, int((total - remain) * 24 / max(1, total))))
        self.query_one("#timer-arc", Static).update(Text.assemble(
            ("●" * progress, MINT), ("·" * (24 - progress), MUTED),
        ))
        label = "Retry save" if result.get("save_pending") else "Resume" if paused else "Pause" if active else "Start"
        self.query_one(Button).label = f"{remain // 60:02d}:{remain % 60:02d}    {label}"
        self.query_one("#timer-tips", Static).update(
            "Timer continues in the dashboard." if active else
            "← →  Minutes    a  Attach    b  " + ("Break" if kind == "focus" else "Focus")
        )
        self.query_one("#timer-hint", Static).update("Space  " + label + ("    x  Stop" if active else "") + "    Esc  Back")

    def action_attach(self):
        if not self.clock.timer and self.item and self.kind == "focus":
            self.attached = not self.attached
            self.tick()

    def action_duration(self, delta):
        if not self.clock.timer:
            self.length = min(180, max(1, self.length + delta))
            self.tick()

    def action_kind(self):
        if not self.clock.timer:
            self.kind = "break" if self.kind == "focus" else "focus"
            self.attached = False
            minutes = self.clock.config.pomodoro_short_break_minutes if self.kind == "break" else self.clock.config.pomodoro_focus_minutes
            self.length = max(1, min(180, minutes))
            self.tick()

    def on_button_pressed(self):
        self.action_toggle_clock()

    def action_toggle_clock(self):
        action = "finish" if self.clock.unsaved else "resume" if self.clock.status()["state"] == "paused" else "pause"
        self.control(action)

    def action_stop(self):
        if self.clock.timer:
            self.control("interrupt")

    def control(self, action):
        try:
            if self.clock.session_id:
                self.clock.control(self.clock.session_id, action)
            else:
                self.clock.start(self.item if self.attached else None, self.length, self.kind)
            self.tick()
        except ERRORS as error:
            self.notify(str(error), severity="error")


class Board(ModalScreen):
    """All five statuses. Keep the selected lane visible on smaller screens."""
    BINDINGS = [
        ("escape,q,b", "dismiss", "Back"),
        ("left,h", "turn(-1)", "Previous"), ("right,l", "turn(1)", "Next"),
        ("j", "step(1)", "Down"), ("k", "step(-1)", "Up"),
        ("1", "place(0)", "Open"), ("2", "place(1)", "Start"),
        ("3", "place(2)", "Block"), ("4", "place(3)", "Complete"), ("5", "place(4)", "Cancel task"),
        Binding("shift+up", "reorder(-1)", "Move up", priority=True),
        Binding("shift+down", "reorder(1)", "Move down", priority=True),
        ("u,ctrl+z", "undo", "Undo"),
    ]
    KEYS = ("open", "in_progress", "blocked", "done", "cancelled")
    TITLES = ("Open", "Doing", "Blocked", "Done", "Cancelled")
    COLORS = (SKY, PEACH, ROSE, MINT, IRIS)
    STATES = (TodoStatus.PENDING, TodoStatus.IN_PROGRESS, TodoStatus.BLOCKED, TodoStatus.COMPLETED, TodoStatus.CANCELLED)

    def __init__(self, storage: Storage, project: str | None, current: Todo | None):
        super().__init__()
        self.store, self.project, self.current = storage, project, current
        self.columns: list[OptionList] = []
        self.rows: list[list[Todo]] = []
        self.position = 0

    def compose(self) -> ComposeResult:
        with Vertical(classes="zen-card board-card"):
            yield Static(heading("Board"), id="board-heading", classes="zen-title")
            with Horizontal(id="board-columns"):
                for index in range(len(self.STATES)):
                    yield OptionList(id=f"column{index}", classes="board-col", markup=False)
            yield Static("← →  Column   ↑ ↓  Card   1–5  Move   Enter  Open   u  Undo   Esc  Back",
                         id="board-keys", classes="zen-foot")

    def on_mount(self):
        self.columns = list(self.query(OptionList))
        self.refresh_rows(self.current)
        self.set_interval(10, self.allowed)

    def allowed(self):
        try:
            access.require_cloud(Path(self.store.config.data_dir))
            access.require(self.store.config, "Boards")
            return True
        except TodoCliError as error:
            self.notify(str(error), severity="warning")
            self.dismiss()
            return False

    def refresh_rows(self, current=None):
        if not self.allowed():
            return
        try:
            tasks = self.store.get_all_todos()
        except ERRORS as error:
            self.notify(str(error), severity="error")
            self.dismiss()
            return
        self.rows = [[] for _ in self.STATES]
        for task in sorted(tasks, key=manual_key):
            if task.archived or (self.project is not None and task.project != self.project):
                continue
            state = TodoStatus.COMPLETED if task.completed else task.status
            if state in self.STATES:
                self.rows[self.STATES.index(state)].append(task)
        selected = None
        for index, (column, rows) in enumerate(zip(self.columns, self.rows)):
            options = []
            for task in rows:
                tag = "" if self.project else " #" + task.project
                due = " · " + task.due_date.strftime("%d%b") if task.due_date else ""
                options.append(Option(Text.assemble(
                    (task.text, "strike" if task.completed else "bold"),
                    (f"\n#{task.id}{tag}", MUTED), (due, PEACH))))
                if current and (task.project, task.id) == (current.project, current.id):
                    selected = (index, len(options) - 1)
            column.set_options(options)
            column.border_title = f"{index + 1} {self.TITLES[index]} · {len(rows)}"
            column.styles.border_title_color = self.COLORS[index]
            if rows:
                column.highlighted = 0
        self.position = selected[0] if selected else next((i for i, rs in enumerate(self.rows) if rs), 0)
        if selected:
            self.columns[self.position].highlighted = selected[1]
        self.adapt()
        self.columns[self.position].focus()

    def current_column(self):
        return next((i for i, column in enumerate(self.columns) if column is self.focused), self.position)

    def on_resize(self, event: events.Resize):
        self.adapt(event.size.width)

    def adapt(self, width=None):
        if not self.columns:
            return
        available = width or self.size.width
        count = min(len(self.columns), max(1, (available - 6) // 25))
        first = max(0, min(self.position - count // 2, len(self.columns) - count))
        visible = f"{first + 1}–{first + count}" if count > 1 else str(first + 1)
        marker = f"   ·   {visible} of {len(self.columns)}" if count < len(self.columns) else ""
        title = "Board" + marker + "   ·   " + (self.project or "All projects")
        self.query_one("#board-heading", Static).update(heading(title))
        for index, column in enumerate(self.columns):
            column.display = first <= index < first + count
        self.query_one("#board-keys", Static).update(
            "1 Open  2 Doing  3 Block  4 Done  5 Cancel\n← → Column  ⇧↑↓ Rank  u Undo  Esc Back" if available < 89 else
            "← → Column   1–5 Move   ⇧↑↓ Reorder   Enter Edit   u Undo   Esc Back"
        )

    def action_reorder(self, delta):
        if not self.allowed() or not (task := self.selected()):
            return
        index = self.current_column()
        row = self.columns[index].highlighted
        if row is None:
            return
        try:
            reorder_tasks(self.store, self.rows[index], row, delta)
            self.refresh_rows(task)
        except ERRORS as error:
            self.notify(str(error), severity="error")

    def action_turn(self, delta):
        self.position = (self.current_column() + delta) % len(self.columns)
        self.adapt()
        self.columns[self.position].focus()

    def action_step(self, delta):
        col = self.columns[self.current_column()]
        if col.highlighted is not None:
            col.highlighted = min(col.option_count - 1, max(0, col.highlighted + delta))

    def selected(self):
        at = self.current_column()
        row = self.columns[at].highlighted
        return self.rows[at][row] if row is not None and 0 <= row < len(self.rows[at]) else None

    def action_place(self, target):
        if not self.allowed():
            return
        task = self.selected()
        if not task or target == self.current_column():
            return
        try:
            change_one(self.store, task.project, task.id, self.KEYS[target], task)
            self.refresh_rows(task)
        except ERRORS as error:
            self.notify(str(error), severity="error")

    def action_undo(self):
        if self.allowed():
            try:
                previous = self.selected()
                OperationHistory(self.store.config).undo_last(self.store)
                self.refresh_rows(previous)
            except ERRORS as error:
                self.notify(str(error), severity="error")

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if self.allowed():
            row = self.rows[self.columns.index(event.option_list)][event.option_index]
            self.dismiss((row.project, row.id))


def week_choices(rows: list[Todo], project: str | None = None) -> tuple[tuple[str, str, str], ...]:
    scope = [t for t in rows if not project or t.project == project]
    return tuple(
        ("day:" + day["day"],
         f"{date.fromisoformat(day['day']):%a %d %b}   {day['open']} open   {day['minutes']}m"
         + (f"   {day['blocked']} blocked" if day["blocked"] else "")
         + (f"   {day['unestimated']} unestimated" if day["unestimated"] else ""), "")
        for day in task_reports.week_ahead(scope, date.today(), workspace=rows)
    )
