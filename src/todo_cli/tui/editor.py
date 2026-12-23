"""Keyboard and pointer task editor, calendar and subtask drafts."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static, TextArea

from .. import access
from ..config import ConfigModel
from ..core.errors import TodoCliError
from ..domain import Priority, Todo, TodoStatus
from ..domain.schedule import PRESETS, parse_clock, read_schedule, set_schedule
from ..utils.datetime import ensure_aware
from ..validation import validate_name_tokens, validate_project_name, validate_task_text


@dataclass(frozen=True)
class TaskEntry:
    """A task plus the project that owns it."""

    project: str
    todo: Todo


@dataclass(frozen=True)
class TaskDetails:
    tags: list[str]
    context: list[str]
    minutes: int | None
    notes: list[str]
    time: str | None = None
    alert: int | None = None

    @classmethod
    def read(cls, task: Todo):
        return cls(list(task.tags), list(task.context), task.time_estimate, list(task.notes), *read_schedule(task))

    def apply(self, task: Todo) -> None:
        task.tags = list(self.tags)
        task.context = list(self.context)
        task.time_estimate = self.minutes
        task.notes = list(self.notes)
        set_schedule(task, self.time, self.alert)


@dataclass(frozen=True)
class SubtaskDraft:
    """Editable child task state carried by the parent task editor."""

    id: Optional[int]
    text: str
    priority: Priority
    status: TodoStatus
    due_date: Optional[datetime]
    start_date: Optional[datetime]
    assignees: list[str]
    pinned: bool
    details: TaskDetails | None = None


@dataclass(frozen=True)
class EditResult:
    """Validated task edits from the modal screen."""

    project: str
    todo_id: int
    text: str
    priority: Priority
    status: TodoStatus
    due_date: Optional[datetime]
    start_date: Optional[datetime]
    assignees: list[str]
    pinned: bool
    subtasks: list[SubtaskDraft]
    details: TaskDetails | None = None
    destination: str | None = None


@dataclass(frozen=True)
class DatePickerResult:
    """Selected date from the date picker, or None when cleared."""

    target: str
    value: Optional[datetime]


PRIORITY_OPTIONS = tuple((priority.value.title(), priority.value) for priority in Priority)
STATUS_OPTIONS = tuple((status.value.replace("_", " ").title(), status.value) for status in TodoStatus)
PINNED_OPTIONS = (("No", "no"), ("Yes", "yes"))


def _date_label(value: Optional[datetime], placeholder: str) -> str:
    return value.strftime("%Y-%m-%d") if value else placeholder


def _midnight(value: date) -> datetime:
    return ensure_aware(datetime.combine(value, datetime.min.time()))


def _split_people(value: str) -> list[str]:
    return [token.lstrip("+") for token in value.replace(",", " ").split() if token.strip()]


def _subtask_from_todo(todo: Todo) -> SubtaskDraft:
    return SubtaskDraft(
        id=todo.id,
        text=todo.text,
        priority=todo.priority,
        status=todo.status,
        due_date=todo.due_date,
        start_date=todo.start_date,
        assignees=list(todo.assignees),
        pinned=todo.pinned,
        details=TaskDetails.read(todo),
    )


def _subtask_from_result(result: EditResult) -> SubtaskDraft:
    return SubtaskDraft(
        id=result.todo_id if result.todo_id > 0 else None,
        text=result.text,
        priority=result.priority,
        status=result.status,
        due_date=result.due_date,
        start_date=result.start_date,
        assignees=result.assignees,
        pinned=result.pinned,
        details=result.details,
    )


def _todo_from_subtask_draft(project: str, parent_id: int, draft: SubtaskDraft) -> Todo:
    todo = Todo(
        id=draft.id or 0,
        text=draft.text,
        project=project,
        priority=draft.priority,
        due_date=draft.due_date,
        start_date=draft.start_date,
        assignees=list(draft.assignees),
        pinned=draft.pinned,
        parent_id=parent_id,
    )
    if draft.details:
        draft.details.apply(todo)
    todo.status = draft.status
    todo.completed = draft.status == TodoStatus.COMPLETED
    return todo


class DateAction(Static):
    """Clickable date-picker command cell."""

    class Selected(Message):
        """Posted when a date-picker command is clicked."""

        def __init__(self, action_id: str) -> None:
            super().__init__()
            self.action_id = action_id

    def __init__(self, label: str, action_id: str, classes: str = "date-action") -> None:
        super().__init__(label, id=action_id, classes=classes)
        self.action_id = action_id

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(self.Selected(self.action_id))


class DateDay(Static):
    """Clickable day cell in the date picker calendar."""

    class Selected(Message):
        """Posted when a day cell is clicked."""

        def __init__(self, day: int) -> None:
            super().__init__()
            self.day = day

    def __init__(self, day: int, classes: str) -> None:
        super().__init__(str(day), id=f"date-day-{day}", classes=classes)
        self.day = day

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(self.Selected(self.day))


class DatePickerOverlay(Vertical, can_focus=True):
    """Inline calendar popover for optional task dates."""

    class Picked(Message):
        """Posted when the user picks or clears a date."""

        def __init__(self, sender: "DatePickerOverlay", result: DatePickerResult) -> None:
            super().__init__()
            self.result = result

    def __init__(self, target: str, value: Optional[datetime]) -> None:
        super().__init__(classes="date-picker-overlay")
        selected = value.date() if value else date.today()
        self.selected = selected
        self.target = target
        self.year = selected.year
        self.month = selected.month
        self.mode = "days"

    def compose(self) -> ComposeResult:
        with Horizontal(id="date-picker-title"):
            yield DateAction("", "date-title-month", classes="date-title-action")
            yield DateAction("", "date-title-year", classes="date-title-action")
        with Horizontal(id="date-picker-nav"):
            yield DateAction("<", "date-prev")
            yield DateAction("Today", "date-today")
            yield DateAction("Clear", "date-clear")
            yield DateAction(">", "date-next")
        yield Container(id="date-grid")

    async def on_mount(self) -> None:
        await self._render_picker()

    async def on_key(self, event: events.Key) -> None:
        steps = {"left": -1, "right": 1, "up": -7, "down": 7}
        if event.key in steps:
            try:
                self.selected += timedelta(days=steps[event.key])
            except OverflowError:
                return
        elif event.key in {"pageup", "pagedown"}:
            index = self.year * 12 + self.month - 1 + (1 if event.key == "pagedown" else -1)
            year, month = divmod(index, 12)
            if not 1 <= year <= 9999:
                return
            self.selected = date(year, month + 1, min(self.selected.day, calendar.monthrange(year, month + 1)[1]))
        elif event.key in {"enter", "space", "t", "c", "delete", "backspace"}:
            value = (
                None
                if event.key in {"c", "delete", "backspace"}
                else _midnight(date.today() if event.key == "t" else self.selected)
            )
            self.post_message(self.Picked(self, DatePickerResult(self.target, value)))
            event.prevent_default()
            event.stop()
            return
        else:
            return
        event.prevent_default()
        event.stop()
        self.year, self.month, self.mode = self.selected.year, self.selected.month, "days"
        await self._render_picker()

    async def on_date_action_selected(self, message: DateAction.Selected) -> None:
        message.stop()
        if message.action_id == "date-prev":
            self._move_backward()
            await self._render_picker()
            return

        if message.action_id == "date-next":
            self._move_forward()
            await self._render_picker()
            return

        if message.action_id == "date-today":
            self.post_message(self.Picked(self, DatePickerResult(self.target, _midnight(date.today()))))
            return

        if message.action_id == "date-clear":
            self.post_message(self.Picked(self, DatePickerResult(self.target, None)))
            return

        if message.action_id == "date-title-month":
            self.mode = "months"
            await self._render_picker()
            return

        if message.action_id == "date-title-year":
            self.mode = "years"
            await self._render_picker()
            return

        if message.action_id.startswith("date-select-month-"):
            self.month = int(message.action_id.rsplit("-", 1)[1])
            self.mode = "days"
            await self._render_picker()
            return

        if message.action_id.startswith("date-select-year-"):
            self.year = int(message.action_id.rsplit("-", 1)[1])
            self.mode = "days"
            await self._render_picker()
            return

    def on_date_day_selected(self, message: DateDay.Selected) -> None:
        message.stop()
        picked = _midnight(date(self.year, self.month, message.day))
        self.post_message(self.Picked(self, DatePickerResult(self.target, picked)))

    def _move_backward(self) -> None:
        if self.mode == "months":
            self.year -= 1
            return
        if self.mode == "years":
            self.year -= 12
            return
        self.month -= 1
        if self.month == 0:
            self.month = 12
            self.year -= 1

    def _move_forward(self) -> None:
        if self.mode == "months":
            self.year += 1
            return
        if self.mode == "years":
            self.year += 12
            return
        self.month += 1
        if self.month == 13:
            self.month = 1
            self.year += 1

    async def _render_picker(self) -> None:
        self.year = min(9999, max(1, self.year))
        if self.selected.month != self.month or self.selected.year != self.year:
            self.selected = date(
                self.year, self.month, min(self.selected.day, calendar.monthrange(self.year, self.month)[1])
            )
        self.query_one("#date-title-month", DateAction).update(calendar.month_name[self.month])
        self.query_one("#date-title-year", DateAction).update(str(self.year))
        grid = self.query_one("#date-grid", Container)
        await grid.remove_children()

        if self.mode == "months":
            await self._render_month_choices(grid)
            return

        if self.mode == "years":
            await self._render_year_choices(grid)
            return

        await self._render_days(grid)

    async def _render_days(self, grid: Container) -> None:
        await grid.mount(
            Horizontal(
                *(
                    Static(weekday, classes="date-weekday")
                    for weekday in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
                ),
                classes="date-weekdays",
            )
        )
        month_days = calendar.Calendar(firstweekday=0).monthdayscalendar(self.year, self.month)
        for week in month_days:
            row_widgets = []
            for day in week:
                if day == 0:
                    row_widgets.append(Static("", classes="date-empty"))
                else:
                    classes = "date-day"
                    is_selected = (
                        self.selected.year == self.year
                        and self.selected.month == self.month
                        and self.selected.day == day
                    )
                    if is_selected:
                        classes = "date-day selected-day"
                    row_widgets.append(DateDay(day, classes=classes))
            row = Horizontal(*row_widgets, classes="date-week")
            await grid.mount(row)

    async def _render_month_choices(self, grid: Container) -> None:
        month_names = list(calendar.month_abbr)[1:]
        for start in range(0, 12, 4):
            row = Horizontal(
                *(
                    DateAction(
                        month_names[index],
                        f"date-select-month-{index + 1}",
                        classes="date-choice selected-day" if index + 1 == self.month else "date-choice",
                    )
                    for index in range(start, start + 4)
                ),
                classes="date-choice-row",
            )
            await grid.mount(row)

    async def _render_year_choices(self, grid: Container) -> None:
        start_year = max(1, min(9988, self.year - 5))
        years = list(range(start_year, start_year + 12))
        for start in range(0, 12, 4):
            row = Horizontal(
                *(
                    DateAction(
                        str(year),
                        f"date-select-year-{year}",
                        classes="date-choice selected-day" if year == self.year else "date-choice",
                    )
                    for year in years[start : start + 4]
                ),
                classes="date-choice-row",
            )
            await grid.mount(row)


class SubtaskRow(Static, can_focus=True):
    """Clickable child task row in the parent editor."""

    class Selected(Message):
        """Posted when the subtask row is clicked."""

        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    class Removed(Message):
        """Posted when the subtask row is removed."""

        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    def __init__(self, index: int, draft: SubtaskDraft) -> None:
        checkbox = "x" if draft.status == TodoStatus.COMPLETED else " "
        identifier = str(draft.id) if draft.id is not None else "new"
        super().__init__(
            f"[{checkbox}] {identifier:>3} {draft.priority.value.upper():<8} {draft.text}",
            id=f"subtask-{index}",
            classes="subtask-row",
            markup=False,
        )
        self.index = index

    def on_key(self, event: events.Key):
        if event.key in {"enter", "delete"}:
            event.stop()
            self.post_message(self.Selected(self.index) if event.key == "enter" else self.Removed(self.index))

    def on_click(self, event: events.Click) -> None:
        if event.button == 1:
            event.stop()
            self.post_message(self.Selected(self.index))

    def on_mouse_down(self, event: events.MouseDown) -> None:
        if event.button == 2:
            event.stop()
            self.post_message(self.Removed(self.index))


class EditTodoScreen(ModalScreen[EditResult]):
    """Editable task overlay."""

    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "save_close", "Save and close", priority=True),
        Binding("ctrl+n", "child", "New subtask", priority=True),
    ]

    async def action_save_close(self):
        if not self.query_one("#date-picker-slot").children:
            await self._save(close_after_save=True)

    async def action_child(self):
        if self.allow_subtasks and not self.query_one("#date-picker-slot").children:
            await self._add_subtask()

    def on_resize(self, event: events.Resize):
        self.set_class(event.size.width < 62, "narrow")
        self.set_class(62 <= event.size.width < 104, "medium")
        self.set_class(event.size.height < 30, "short")

    def __init__(
        self,
        entry: TaskEntry,
        config: ConfigModel,
        subtasks: Optional[list[SubtaskDraft]] = None,
        *,
        allow_subtasks: bool = True,
        save_handler: Optional[Callable[[EditResult], Optional[EditResult]]] = None,
    ) -> None:
        super().__init__()
        self.entry = entry
        self.config = config
        self.due_date = entry.todo.due_date
        self.start_date = entry.todo.start_date
        self.subtasks = subtasks or []
        self.allow_subtasks = allow_subtasks
        self.save_handler = save_handler

    def compose(self) -> ComposeResult:
        todo = self.entry.todo
        assignees = " ".join(todo.assignees) if todo.assignees else ""

        with Container(id="edit-dialog"):
            title = ("New task" if self.allow_subtasks else "New subtask") if todo.id <= 0 else f"Edit task {todo.id}"
            yield Label(title, id="edit-title")
            yield Container(id="date-picker-slot")
            with VerticalScroll(id="edit-body"):
                yield Label("Task")
                yield Input(todo.text, id="edit-text", select_on_focus=False)
                with Horizontal(classes="edit-row settings"):
                    with Vertical(classes="edit-field"):
                        yield Label("Priority")
                        yield Select(
                            PRIORITY_OPTIONS,
                            value=todo.priority.value,
                            allow_blank=False,
                            id="edit-priority",
                        )
                    with Vertical(classes="edit-field"):
                        yield Label("Status")
                        yield Select(
                            STATUS_OPTIONS,
                            value=todo.status.value,
                            allow_blank=False,
                            id="edit-status",
                        )
                    with Vertical(classes="edit-field"):
                        yield Label("Due")
                        yield Button(_date_label(self.due_date, "No due date"), id="edit-due")
                    with Vertical(classes="edit-field"):
                        yield Label("Start")
                        yield Button(_date_label(self.start_date, "No start date"), id="edit-start")
                    with Vertical(classes="edit-field"):
                        yield Label("Pinned")
                        yield Select(
                            PINNED_OPTIONS,
                            value="yes" if todo.pinned else "no",
                            allow_blank=False,
                            id="edit-pinned",
                        )
                clock, minutes = read_schedule(todo)
                with Horizontal(classes="edit-row settings"):
                    with Vertical(classes="edit-field"):
                        yield Label("Due time")
                        yield Input(clock or "", placeholder="16:00", id="edit-clock")
                    with Vertical(classes="edit-field"):
                        yield Label("Reminder")
                        options = [("Off", "none"), ("On time", "on-time")]
                        options.extend((f"{name} before", name) for name in PRESETS if name != "on-time")
                        alert = next((key for key, value in PRESETS.items() if value == minutes), "none")
                        yield Select(options, value=alert, allow_blank=False, id="edit-reminder")
                    with Vertical(classes="edit-field"):
                        yield Label("Assignees")
                        yield Input(assignees, placeholder="+name", id="edit-assignees")
                    if self.allow_subtasks:
                        with Vertical(classes="edit-field"):
                            yield Label("Project")
                            yield Input(self.entry.project, id="edit-project")
                    with Vertical(classes="edit-field"):
                        yield Label("Minutes")
                        yield Input(
                            "" if todo.time_estimate is None else str(todo.time_estimate),
                            placeholder="Estimate",
                            id="edit-estimate",
                        )
                if self.allow_subtasks:
                    yield Label("Subtasks")
                    yield Container(id="subtask-list")
                    with Horizontal(id="subtask-actions"):
                        locked = access.required(self.config) and not access.plus()
                        yield Button("Subtasks · Plus" if locked else "Add Subtask", id="subtask-add")
                with Horizontal(classes="edit-row"):
                    with Vertical(classes="edit-field"):
                        yield Label("Tags")
                        yield Input(" ".join(todo.tags), placeholder="@tag, @another", id="edit-tags")
                    with Vertical(classes="edit-field"):
                        yield Label("Contexts")
                        yield Input(" ".join(todo.context), placeholder="office, home", id="edit-contexts")
                yield Label("Notes   ·   one per line")
                yield TextArea("\n".join(todo.notes), id="edit-notes", tab_behavior="focus")
            yield Static("Ctrl+S save & close    Esc back    Tab next field", id="edit-error")
            with Horizontal(id="edit-actions"):
                yield Button("Save", id="edit-save")
                yield Button("Complete", id="edit-complete")
                yield Button("Cancel", id="edit-cancel")

    async def on_mount(self) -> None:
        # A late focus event must not select and replace the whole title.
        title = self.query_one("#edit-text", Input)
        title.cursor_position = len(title.value)
        title.focus()
        if self.allow_subtasks:
            await self._render_subtasks()

    async def action_cancel(self) -> None:
        if await self._hide_date_picker():
            return
        self.dismiss(None)

    async def on_mouse_down(self, event: events.MouseDown) -> None:
        if event.button == 1 and await self._should_hide_date_picker(event):
            await self._hide_date_picker()

    async def _should_hide_date_picker(self, event: events.MouseDown) -> bool:
        slot = self.query_one("#date-picker-slot", Container)
        if not slot.children:
            return False

        x = int(event.screen_x if event.screen_x is not None else event.x)
        y = int(event.screen_y if event.screen_y is not None else event.y)
        ignored_regions = [
            slot.region,
            self.query_one("#edit-due", Button).region,
            self.query_one("#edit-start", Button).region,
        ]
        return not any(region.x <= x < region.right and region.y <= y < region.bottom for region in ignored_regions)

    async def _hide_date_picker(self) -> bool:
        slot = self.query_one("#date-picker-slot", Container)
        if not slot.children:
            return False
        target = slot.query_one(DatePickerOverlay).target
        await slot.remove_children()
        slot.styles.height = 0
        self.query_one(f"#edit-{target}").focus()
        return True

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "edit-cancel":
            self.dismiss(None)
            return

        if event.button.id == "edit-due":
            await self._show_date_picker("due")
            return

        if event.button.id == "edit-start":
            await self._show_date_picker("start")
            return

        if event.button.id == "subtask-add":
            await self._add_subtask()
            return

        complete = event.button.id == "edit-complete"
        await self._save(close_after_save=complete, complete=complete)

    async def on_date_picker_overlay_picked(self, message: DatePickerOverlay.Picked) -> None:
        message.stop()
        self._handle_date_pick(message.result)
        await self._hide_date_picker()

    async def _show_date_picker(self, target: str) -> None:
        slot = self.query_one("#date-picker-slot", Container)
        button = self.query_one(f"#edit-{target}", Button)
        dialog = self.query_one("#edit-dialog", Container)
        await slot.remove_children()
        slot.styles.height = 12

        current_offset = slot.styles.offset
        origin_x = slot.region.x - int(current_offset.x.value)
        origin_y = slot.region.y - int(current_offset.y.value)
        picker_width = 30
        picker_height = 12
        left = button.region.x - origin_x
        top = button.region.y + button.region.height - origin_y
        max_left = max(0, dialog.region.right - origin_x - picker_width - 1)
        max_top = max(0, dialog.region.bottom - origin_y - picker_height - 1)
        if top > max_top:
            top = button.region.y - origin_y - picker_height
        slot.styles.offset = (max(0, min(left, max_left)), max(0, min(top, max_top)))

        current_value = self.due_date if target == "due" else self.start_date
        picker = DatePickerOverlay(target, current_value)
        await slot.mount(picker)
        picker.focus()
        slot.scroll_visible()

    def _handle_date_pick(self, result: Optional[DatePickerResult]) -> None:
        if result is None:
            return
        if result.target == "due":
            self.due_date = result.value
            if not result.value:
                self.query_one("#edit-clock", Input).value = ""
                self.query_one("#edit-reminder", Select).value = "none"
            self.query_one("#edit-due", Button).label = _date_label(self.due_date, "No due date")
        elif result.target == "start":
            self.start_date = result.value
            self.query_one("#edit-start", Button).label = _date_label(self.start_date, "No start date")

    async def on_subtask_row_selected(self, message: SubtaskRow.Selected) -> None:
        message.stop()
        self._open_subtask_editor(message.index)

    async def on_subtask_row_removed(self, message: SubtaskRow.Removed) -> None:
        message.stop()
        if 0 <= message.index < len(self.subtasks):
            self.subtasks.pop(message.index)
            await self._render_subtasks()

    async def _add_subtask(self) -> None:
        try:
            access.require(self.config, "Adding subtasks")
        except TodoCliError:
            self.query_one("#edit-error", Static).update("New subtasks need Plus. Run todo-zen plus for setup.")
            return
        draft = SubtaskDraft(
            id=None,
            text="New subtask",
            priority=Priority.MEDIUM,
            status=TodoStatus.PENDING,
            due_date=None,
            start_date=None,
            assignees=[],
            pinned=False,
        )
        self._open_subtask_editor_for_draft(draft, None)

    async def _render_subtasks(self) -> None:
        if not self.allow_subtasks:
            return
        list_widget = self.query_one("#subtask-list", Container)
        await list_widget.remove_children()
        if not self.subtasks:
            await list_widget.mount(Static("No subtasks", classes="empty-subtasks"))
            return
        for index, draft in enumerate(self.subtasks):
            await list_widget.mount(SubtaskRow(index, draft))

    def _open_subtask_editor(self, index: int) -> None:
        if not 0 <= index < len(self.subtasks):
            return
        self._open_subtask_editor_for_draft(self.subtasks[index], index)

    def _open_subtask_editor_for_draft(self, draft: SubtaskDraft, index: Optional[int]) -> None:
        state = {"index": index}

        def save_subtask(result: EditResult) -> EditResult:
            current_index = state["index"]
            if current_index is None:
                self.subtasks.append(_subtask_from_result(result))
                state["index"] = len(self.subtasks) - 1
            elif 0 <= current_index < len(self.subtasks):
                self.subtasks[current_index] = _subtask_from_result(result)
            self.run_worker(self._render_subtasks(), exclusive=True)
            return result

        child = _todo_from_subtask_draft(self.entry.project, self.entry.todo.id, draft)
        self.app.push_screen(
            EditTodoScreen(
                TaskEntry(project=self.entry.project, todo=child),
                self.config,
                [],
                allow_subtasks=False,
                save_handler=save_subtask,
            ),
        )

    async def _save(self, *, close_after_save: bool, complete: bool = False) -> None:
        result = self._result(force_complete=complete)
        if result is None:
            return

        error = self.query_one("#edit-error", Static)
        try:
            saved = self.save_handler(result) if self.save_handler is not None else result
        except Exception as exc:
            error.update(Text(str(exc), style="bold red"))
            return

        saved = saved or result
        self._apply_saved_result(saved)
        error.update("Saved. Esc to close." if self.allow_subtasks else "Staged. Save the parent task to keep changes.")
        if close_after_save:
            self.dismiss(saved)

    def _apply_saved_result(self, result: EditResult) -> None:
        self.subtasks = result.subtasks
        self.entry = TaskEntry(result.project, self.entry.todo)
        self.entry.todo.project = result.project
        self.entry.todo.id = result.todo_id
        self.entry.todo.text = result.text
        self.entry.todo.priority = result.priority
        self.entry.todo.due_date = result.due_date
        if result.details:
            result.details.apply(self.entry.todo)
        self.entry.todo.start_date = result.start_date
        self.entry.todo.assignees = list(result.assignees)
        self.entry.todo.pinned = result.pinned
        self.entry.todo.status = result.status
        self.entry.todo.completed = result.status == TodoStatus.COMPLETED
        self.query_one("#edit-title", Label).update(
            "New subtask" if result.todo_id <= 0 else f"Edit task {result.todo_id}"
        )

    def _result(self, force_complete: bool = False) -> Optional[EditResult]:
        error = self.query_one("#edit-error", Static)
        text = self.query_one("#edit-text", Input).value.strip()
        priority_value = str(self.query_one("#edit-priority", Select).value)
        status_value = str(self.query_one("#edit-status", Select).value)
        pinned = str(self.query_one("#edit-pinned", Select).value) == "yes"
        original = self.entry.todo
        people = self.query_one("#edit-assignees", Input).value
        assignees = list(original.assignees) if people == " ".join(original.assignees) else _split_people(people)
        subtasks = list(self.subtasks) if self.allow_subtasks else []

        try:
            validate_task_text(text)
            destination = self.entry.project
            if self.allow_subtasks:
                destination = validate_project_name(self.query_one("#edit-project", Input).value)
            raw = self.query_one("#edit-estimate", Input).value.strip()
            if raw and not raw.isdecimal():
                raise ValueError("Minutes must be a whole number, or leave blank.")
            minutes = int(raw) if raw else None

            def tokens(name, values):
                value = self.query_one("#edit-" + name, Input).value
                if value == " ".join(values):
                    return list(values)
                parts = [word.removeprefix("@") for word in value.replace(",", " ").split()]
                return list(dict.fromkeys(validate_name_tokens(parts, field_name=name)))

            notes = self.query_one("#edit-notes", TextArea).text
            clock = self.query_one("#edit-clock", Input).value.strip()
            lead = PRESETS.get(str(self.query_one("#edit-reminder", Select).value))
            if clock and not self.due_date:
                raise ValueError("Choose a due day for this time.")
            if not clock and lead is not None:
                raise ValueError("Set a due time or turn off the reminder.")
            details = TaskDetails(
                tokens("tags", original.tags),
                tokens("contexts", original.context),
                minutes,
                list(original.notes) if notes == "\n".join(original.notes) else notes.splitlines(),
                parse_clock(clock) if clock else None,
                lead,
            )
        except Exception as error_detail:
            error.update(Text(str(error_detail), "red"))
            return None

        try:
            priority = Priority(priority_value)
        except ValueError:
            choices = ", ".join(priority.value for priority in Priority)
            error.update(f"[red]Priority must be one of: {choices}[/red]")
            return None

        if force_complete:
            status = TodoStatus.COMPLETED
        else:
            try:
                status = TodoStatus(status_value)
            except ValueError:
                choices = ", ".join(status.value for status in TodoStatus)
                error.update(f"[red]Status must be one of: {choices}[/red]")
                return None

        return EditResult(
            project=self.entry.project,
            todo_id=self.entry.todo.id,
            text=text,
            priority=priority,
            status=status,
            due_date=self.due_date,
            start_date=self.start_date,
            assignees=assignees,
            pinned=pinned,
            subtasks=subtasks,
            details=details,
            destination=destination,
        )
