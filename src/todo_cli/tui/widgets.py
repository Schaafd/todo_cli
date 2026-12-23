"""Small interactive surfaces for the task workspace."""

from time import monotonic
from typing import TYPE_CHECKING, cast

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.geometry import Size
from textual.screen import ModalScreen
from textual.scroll_view import ScrollView
from textual.strip import Strip
from textual.timer import Timer
from textual.widgets import Button, Static

if TYPE_CHECKING:
    from .app import TodoDashboardApp

from ..application.writing import BODY, TITLE, formatted
from ..domain import Todo
from ..presentation import MINT, MUTED, ROSE, SKY, task_line
from .effects import RowResponse

VIEWS = {
    "open": "All open",
    "today": "Today",
    "overdue": "Overdue",
    "pinned": "Pinned",
    "upcoming": "Next 7 days",
    "backlog": "No date",
    "in_progress": "In progress",
    "blocked": "Blocked",
    "done": "Completed",
}


class ViewLink(Static):
    def __init__(self, key: str, number: int):
        super().__init__(id=f"view-{key}", classes="view-link")
        self.key = key
        self.number = number

    def show_count(self, count: int, selected: bool):
        self.set_class(selected, "current")
        color = MINT if selected else MUTED
        self.update(
            Text.assemble(
                ("▌" if selected else " ", color),
                (f" {self.number} ", color),
                (VIEWS[self.key].ljust(12), "bold" if selected else ""),
                (str(count), ROSE if count and self.key == "overdue" else color),
            )
        )

    def on_click(self):
        cast("TodoDashboardApp", self.app).select_view(self.key)


class TaskList(ScrollView, can_focus=False, inherit_bindings=False):
    """Virtual list. Render only a screenful, regardless of the number of tasks."""

    def __init__(self):
        super().__init__(id="tasks")
        self.rows: list[Todo] = []
        self.cursor = 0
        self.id_width = 3
        self.drag_start: tuple[int, int, Todo] | None = None
        self.response: RowResponse | None = None
        self._response_timer: Timer | None = None

    @property
    def selected(self) -> Todo | None:
        return self.rows[self.cursor] if self.rows else None

    def replace_rows(self, rows: list[Todo], index: int = 0):
        self.clear_response()
        self.rows = rows
        self.id_width = max(3, len(str(max((row.id for row in rows), default=0))))
        self.virtual_size = Size(1, len(rows))
        self.select(index)
        self.refresh()

    def show_response(self, item: Todo, position: int, effect: str, speed: str = "Natural") -> None:
        if effect == "Off" or self.app.animation_level == "none":
            return
        key = (item.project, item.id)
        retained = next((i for i, row in enumerate(self.rows) if (row.project, row.id) == key), None)
        target = min(position, len(self.rows)) if retained is None else retained
        self.response = RowResponse(item, target, retained is None, effect, monotonic(), speed)
        self.virtual_size = Size(1, len(self.rows) + int(retained is None))
        self.display = True
        self._response_timer = self.set_interval(1 / 18, self._advance)
        self.refresh()

    def _advance(self) -> None:
        response = self.response
        if response is None:
            return
        if response.progress >= 1:
            self.clear_response()
        else:
            self.refresh_line(response.position)

    def clear_response(self) -> None:
        if self.response is None:
            return
        self.response = None
        if self._response_timer:
            self._response_timer.stop()
            self._response_timer = None
        self.virtual_size = Size(1, len(self.rows))
        self.reveal()
        self.refresh()
        if not self.rows:
            self.display = False
            if self.is_mounted:
                self.screen.query_one("#getting-started").display = True

    def on_resize(self):
        self.reveal()

    def select(self, index: int):
        self.clear_response()
        old = self.cursor
        self.cursor = max(0, min(len(self.rows) - 1, index))
        self.refresh_line(old)
        self.refresh_line(self.cursor)
        self.reveal()

    def reveal(self):
        top = self.scroll_offset.y
        height = max(1, self.scrollable_content_region.height)
        offset = min(self.cursor, max(top, self.cursor - height + 1))
        if offset != top:
            self.scroll_to(y=offset, animate=False, immediate=True)

    def render_line(self, y: int) -> Strip:
        index = y + self.scroll_offset.y
        width = self.scrollable_content_region.width
        if self.response:
            if index == self.response.position:
                row = self.response.render(width, self.id_width, self.response.progress)
                return Strip(row.render(self.app.console, end=""), width).apply_style(self.rich_style)
            if self.response.leaving and index > self.response.position:
                index -= 1
        if index >= len(self.rows):
            return Strip.blank(width, self.rich_style)
        selected = index == self.cursor
        row = task_line(self.rows[index], width, selected=selected, id_width=self.id_width)
        style = self.rich_style
        if selected:
            style += Style(bgcolor="#243955", bold=True)
        return Strip(row.render(self.app.console, end=""), width).apply_style(style)

    def on_mouse_down(self, event: events.MouseDown):
        dashboard = cast("TodoDashboardApp", self.app)
        if dashboard.mode:
            return
        index = self.scroll_offset.y + event.y
        if self.response:
            if index == self.response.position:
                event.stop()
                return
            if self.response.leaving and index > self.response.position:
                index -= 1
        if not 0 <= index < len(self.rows):
            return
        self.select(index)
        dashboard.update_selection()
        if event.button in (2, 3):
            dashboard.action_change("pin")
        elif event.button == 1:
            self.drag_start = event.screen_x, event.screen_y, self.rows[index]
            self.capture_mouse()
        event.stop()

    def on_mouse_up(self, event: events.MouseUp):
        if self.drag_start is None:
            return
        self.release_mouse()
        x, y, pressed = self.drag_start
        self.drag_start = None
        dashboard = cast("TodoDashboardApp", self.app)
        # A synchronized reload or keyboard navigation may have changed the
        # selection since mouse-down. Never redirect a drop to a new task.
        if self.selected != pressed or dashboard.mode or len(dashboard.screen_stack) != 1:
            event.stop()
            return
        if abs(x - event.screen_x) + abs(y - event.screen_y) < 3:
            dashboard.action_editor()
        else:
            for view in self.app.query(ViewLink):
                if view.region.contains(event.screen_x, event.screen_y):
                    dashboard.action_change(view.key)
                    break
        event.stop()


class ConfirmDelete(ModalScreen[bool]):
    BINDINGS = [("escape,n", "dismiss(False)", "Cancel"), ("y", "dismiss(True)", "Delete")]

    def __init__(self, task: Todo):
        super().__init__()
        self.item = task

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-dialog"):
            yield Static(Text(f"Delete task {self.item.id}?", f"bold {ROSE}"))
            yield Static(Text(self.item.text), id="confirm-task")
            yield Static("Y  Delete       N / Esc  Cancel")
            yield Button("Cancel", id="keep")
            yield Button("Delete", id="remove")

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss(event.button.id == "remove")


class KeyGuide(ModalScreen):
    BINDINGS = [("escape,question_mark,f1,q", "dismiss", "Back")]

    def compose(self) -> ComposeResult:
        with Vertical(id="guide"):
            yield Static(Text("Keyboard guide", f"bold {MINT}"))
            with VerticalScroll(id="guide-body"):
                for key, description in [
                    ("↑ ↓  /  k j", "Select a task"),
                    ("← →  /  h l", "Switch views"),
                    ("Home / End, g G", "First / last task"),
                    ("PgUp / PgDn", "Move one page"),
                    ("1 – 9", "Open a numbered view"),
                    ("/ / Ctrl+F", "Filter text, #project, @tag, +person or ID"),
                    ("Esc", "Clear filter or go back"),
                    ("s", "Cycle agenda, priority, ID, title and manual order"),
                    ("Shift+↑ / Shift+↓", "Move a task in manual order"),
                    ("F2", "Practice adding, completing and undoing a task"),
                    (": / Ctrl+K", "All actions and getting started"),
                    ("v", "Choose a project. Esc clears the scope"),
                    ("Shift+A", "Add several tasks and review before saving"),
                    ("b / w", "Board / Week ahead"),
                    ("f", "Focus or break. Space starts or pauses"),
                    ("y / Shift+Y", "Schedule this task / reschedule overdue"),
                    ("a", "Quick add with natural language"),
                    ("Shift+V", "Speak a task and review the draft"),
                    ("Shift+M", "Play or stop a local soundscape"),
                    ("Shift+L", "Switch the list to the other side"),
                    (",", "Display, Today, row effects and sounds"),
                    ("n", "New task in the editor"),
                    ("Enter / e", "Edit the selected task"),
                    ("i", "Read full details and notes"),
                    ("Space / x", "Complete or reopen"),
                    ("Shift+B", "Block or unblock the selected task"),
                    ("p", "Pin or unpin"),
                    ("d / Delete", "Delete with confirmation"),
                    ("u / Ctrl+Z", "Undo last saved change"),
                    ("r", "Reload from disk"),
                    ("q", "Quit the dashboard"),
                    ("Tab / Shift+Tab", "Move between editor fields"),
                    ("Ctrl+S", "Save and close the editor"),
                    ("Ctrl+N", "Add a subtask in the editor"),
                    ("Calendar", "Arrows move, PgUp / PgDn change month"),
                    ("Enter / T / C", "Pick day / today / clear date"),
                    ("P1 to P4", "Critical, high, medium, low"),
                    ("○  ◐  !  ✓  ◆", "Open, started, blocked, done, pinned"),
                ]:
                    yield Static(Text.assemble((key.ljust(18), f"bold {SKY}"), description))
            yield Button("Esc   Back", id="guide-close")

    def on_mount(self):
        self.query_one("#guide-body").focus()

    def on_button_pressed(self):
        self.dismiss()


class DetailScreen(ModalScreen[bool]):
    """A scrollable, literal reading view for long task content on any screen."""

    BINDINGS = [("escape,i,q", "dismiss(False)", "Back"), ("e,enter", "dismiss(True)", "Edit")]

    def __init__(self, task: Todo):
        super().__init__()
        self.item = task

    def compose(self) -> ComposeResult:
        task = self.item
        with Vertical(id="reader"):
            yield Static(Text(f"Task {task.id}   #{task.project}", f"bold {MINT}"))
            with VerticalScroll(id="task-details"):
                yield Static(formatted(task.text, task.custom_fields.get(TITLE)))
                if task.description:
                    yield Static(Text.assemble("\n", formatted(task.description, task.custom_fields.get(BODY))))
                for key, label in (
                    ("status", "Status"),
                    ("priority", "Priority"),
                    ("pinned", "Pinned"),
                    ("due_date", "Due"),
                    ("start_date", "Start"),
                    ("time_estimate", "Minutes"),
                    ("tags", "Tags"),
                    ("context", "Contexts"),
                    ("assignees", "Assignees"),
                    ("parent_id", "Parent"),
                    ("children", "Subtasks"),
                    ("depends_on", "Needs"),
                    ("blocks", "Blocks"),
                    ("url", "Link"),
                    ("location", "Location"),
                    ("files", "Files"),
                    ("created", "Created"),
                    ("modified", "Modified"),
                    ("completed_date", "Completed"),
                ):
                    value = getattr(task, key)
                    if not value:
                        continue
                    if isinstance(value, list):
                        value = ", ".join(map(str, value))
                    elif key in {"status", "priority"}:
                        value = value.value.replace("_", " ").title()
                    elif key in {"due_date", "start_date"}:
                        value = value.strftime("%a %d %b %Y")
                    elif key in {"created", "modified", "completed_date"}:
                        value = value.astimezone().strftime("%Y-%m-%d %H:%M")
                    yield Static(Text.assemble(("\n" + label.ljust(12), SKY), str(value)))
                if task.notes:
                    yield Static(Text.assemble(("\nNotes\n", SKY), "\n".join(task.notes)))
            yield Static("↑↓ Scroll    E Edit    Esc Back")

    def on_mount(self):
        self.query_one("#task-details").focus()
