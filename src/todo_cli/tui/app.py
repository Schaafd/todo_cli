"""Productivity Ninja's full-screen task workspace."""

from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Input, Static

from .. import __version__, access
from ..application.task_commands import add_task_from_input
from ..application.task_focus import LocalFocus
from ..cli.companion import launch
from ..config import ConfigModel, get_config
from ..core.errors import TodoCliError
from ..domain import Todo, TodoStatus
from ..domain.order import manual_key
from ..domain.schedule import schedule_label
from ..presentation import (
    IRIS,
    MINT,
    MUTED,
    PEACH,
    PRIORITIES,
    ROSE,
    SKY,
    agenda_key,
    fit,
    priority_key,
    progress,
    summary,
    wordmark,
)
from ..services.operation_history import OperationHistory, OperationRecord
from ..storage import Storage
from .changes import change_one, reorder_tasks, save_edit
from .editor import EditResult, EditTodoScreen, SubtaskDraft, TaskEntry, _subtask_from_todo
from .effects import task_action
from .palette import configured_filter
from .preferences import DisplayOptions, DisplaySettings
from .sound import Audio, Soundscapes
from .speech import SpeakTask
from .studio import ACTIONS, NATIVE, PREMIUM, Batch, Board, FocusClock, Note, Picker, Practice, Reschedule, week_choices
from .widgets import VIEWS, ConfirmDelete, DetailScreen, KeyGuide, TaskList, ViewLink

__all__ = ["EditResult", "EditTodoScreen", "SubtaskDraft", "TaskEntry", "TodoDashboardApp"]

ALL_VIEWS = {**VIEWS, "archived": "Archived", "cancelled": "Cancelled", "all": "All tasks"}

SORTS = {
    "Agenda": agenda_key,
    "Priority": priority_key,
    "ID": lambda task: task.id,
    "Title": lambda task: task.text.casefold(),
    "Manual": manual_key,
}


def build_views(tasks: list[Todo], keep_today: bool = False):
    views: dict[str, list[Todo]] = {key: [] for key in ALL_VIEWS}
    today = date.today()
    end = today + timedelta(days=7)
    for task in tasks:
        views["all"].append(task)
        if task.archived:
            views["archived"].append(task)
            continue
        if task.status == TodoStatus.CANCELLED:
            views["cancelled"].append(task)
        if task.completed:
            views["done"].append(task)
            if keep_today and task.completed_date and task.completed_date.astimezone().date() == today:
                views["today"].append(task)
        if not task.is_open():
            continue
        views["open"].append(task)
        if task.pinned:
            views["pinned"].append(task)
        if task.status in (TodoStatus.BLOCKED, TodoStatus.IN_PROGRESS):
            views[task.status.value].append(task)
        if not task.due_date:
            views["backlog"].append(task)
        else:
            due = task.due_date.date()
            if due < today:
                views["overdue"].append(task)
            elif due == today:
                views["today"].append(task)
            elif due <= end:
                views["upcoming"].append(task)
    return views


def matches(task: Todo, query: str) -> bool:
    text = " ".join(
        [
            str(task.id),
            task.text,
            "#" + task.project,
            task.priority.value,
            task.status.value,
            *("@" + t for t in task.tags + task.context),
            *("+" + p for p in task.assignees),
        ]
    ).casefold()
    return all(word in text for word in query.casefold().split())


def key_bar(width: int, mode: str | None) -> Text:
    if mode:
        entries = [("Enter", "Save" if mode == "add" else "Apply"), ("Esc", "Cancel")]
    else:
        entries = [
            (":", "Actions"),
            ("↑↓", "Move"),
            ("a", "Add"),
            ("/", "Find"),
            ("Enter", "Edit"),
            ("Space", "Done"),
            ("V", "Speak"),
            ("M", "Music"),
            ("p", "Pin"),
            ("u", "Undo"),
            ("s", "Sort"),
            ("B", "Block"),
            ("d", "Delete"),
            (",", "Settings"),
            ("i", "Details"),
            ("r", "Reload"),
        ]
    bar = Text()
    for key, command in entries:
        if bar.cell_len + len(key) + len(command) + 5 > width - (0 if mode else 18):
            break
        bar.append(f" {key} ", f"bold {MINT} on #28415c")
        bar.append(f" {command}  ")
    if not mode:
        bar.append(" ? ", f"bold {MINT} on #28415c")
        bar.append(" Help  ")
        bar.append(" q ", f"bold {MINT} on #28415c")
        bar.append(" Quit")
    return fit(bar, width)


class WorkspaceScreen(Screen):
    def on_screen_resume(self):
        # Resize events delivered to an editor or help overlay must also
        # be reflected by the task list when it becomes visible again.
        if isinstance(self.app, TodoDashboardApp) and self.app._loaded:
            self.app.call_after_refresh(self.app.resume_workspace)


class TodoDashboardApp(App[None]):
    """The list keeps its selection while filtering, sorting and resizing."""

    TITLE = "Productivity Ninja CLI"
    CSS_PATH = ["workspace.tcss", "editor.tcss"]
    ENABLE_COMMAND_PALETTE = False
    AUTO_FOCUS = ""
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("colon,ctrl+k", "actions", "All actions"),
        ("v", "pick('projects')", "Projects"),
        ("y", "pick('plan')", "Reschedule"),
        ("Y", "pick('overdue')", "Plan overdue"),
        ("b", "pick('board')", "Board"),
        ("w", "pick('week')", "Week ahead"),
        ("A", "pick('batch')", "Multiple"),
        ("f", "pick('focus')", "Focus"),
        ("r", "reload", "Reload"),
        ("question_mark,f1", "guide", "Help"),
        ("f2", "pick('start')", "Practice"),
        ("down,j", "move(1)", "Next"),
        ("shift+up", "reorder(-1)", "Move task up"),
        ("shift+down", "reorder(1)", "Move task down"),
        ("up,k", "move(-1)", "Previous"),
        ("left,h", "cycle(-1)", "Previous view"),
        ("right,l", "cycle(1)", "Next view"),
        ("home,g", "first", "First"),
        ("end,G", "last", "Last"),
        ("pageup", "page(-1)", "Page up"),
        ("pagedown", "page(1)", "Page down"),
        ("i", "details", "Details"),
        ("enter,e", "editor", "Edit"),
        ("n", "editor(True)", "Full editor"),
        ("space,x", "change('toggle')", "Complete or reopen"),
        ("p", "change('pin')", "Pin"),
        ("B", "change('toggle_block')", "Block or unblock"),
        ("L", "side", "Swap task side"),
        ("comma", "preferences", "Display & effects"),
        ("V", "speak", "Speak a task"),
        ("M", "music", "Soundscapes"),
        ("d,delete", "delete", "Delete"),
        ("u,ctrl+z", "undo", "Undo"),
        ("slash,ctrl+f", "prompt('search')", "Find"),
        ("a", "prompt('add')", "Add"),
        ("escape", "back", "Back"),
        ("s", "sort", "Sort"),
        *((str(i), f"view('{key}')", label) for i, (key, label) in enumerate(VIEWS.items(), 1)),
    ]

    def __init__(self, config: ConfigModel | None = None, storage: Storage | None = None, *, zen: bool = False):
        self.zen = zen
        self.audio = Audio()
        self._audio_timer: Timer | None = None
        self.config = config or get_config()
        if zen:
            self.config.task_zen = True
        self.storage = storage or Storage(self.config)
        self.options = DisplayOptions.read(self.config)
        self._day = date.today()
        self._sync_paused = False
        self.history = OperationHistory(self.config)
        self.clock = LocalFocus(self.config)
        self._timer_label = ""
        self.project: str | None = None
        self.filter_day: date | None = None
        self.task_index: dict[tuple[str, int], Todo] = {}
        self.views = build_views([])
        self.view = "open"
        self.sort_name = "Agenda"
        self.filter_text = ""
        self.mode = None
        self.listing = TaskList()
        self._loaded = False
        self._expected: list[Todo] | None = None
        self.palette_filter = configured_filter(self.config)
        super().__init__()

    def get_default_screen(self):
        return WorkspaceScreen(id="_default")

    def resume_workspace(self):
        if len(self.screen_stack) == 1 and self.is_running:
            self.layout_workspace()

    def get_line_filters(self):
        filters = super().get_line_filters()
        return [self.palette_filter, *filters] if self.palette_filter else filters

    def compose(self) -> ComposeResult:
        with Horizontal(id="masthead"):
            yield Static(wordmark(self.zen), id="brand-art")
            yield Static(id="counters")
            yield Static(id="calendar")
        with Horizontal(id="workspace"):
            with Vertical(id="panels"):
                yield Static("VIEWS", classes="eyebrow")
                for index, key in enumerate(VIEWS, 1):
                    yield ViewLink(key, index)
            with Vertical(id="content"):
                yield Static(id="toolbar")
                yield Input(id="search", select_on_focus=False)
                yield Static(id="columns")
                yield self.listing
                welcome = Static(id="getting-started")
                welcome.border_title = "Getting Started"
                yield welcome
                yield Static(id="detail")
            yield Static(id="inspector")
        yield Static(id="summary")
        yield Static(id="keys")

    def on_mount(self):
        self._loaded = True
        if self.zen:
            self.title = "Task Zen"
        self.arrange_panes()
        self.layout_workspace()
        self.action_reload()
        self.set_interval(30, self.check_day)
        self.set_interval(1, self.update_clock)
        if self.config.dashboard_auto_refresh:
            self.set_interval(max(10, int(self.config.dashboard_refresh_interval)), self.auto_reload)

    def on_unmount(self):
        self._loaded = False
        self.audio.close()
        if self.clock.handle:
            self.clock.handle.cancel()

    def check_day(self):
        if self._day != date.today() and len(self.screen_stack) == 1 and not self.mode:
            self.action_reload()

    def arrange_panes(self):
        shell = self.query_one("#workspace")
        nav, tasks, details = (self.query_one("#" + key) for key in ("panels", "content", "inspector"))
        side = self.options.side
        if side == "Left":
            shell.move_child(tasks, before=nav)
            shell.move_child(details, after=tasks)
        elif side == "Right":
            shell.move_child(nav, before=tasks)
            shell.move_child(details, after=nav)
        else:
            shell.move_child(nav, before=tasks)
            shell.move_child(details, after=tasks)
        self.screen.set_class(side == "Left", "tasks-left")
        self.screen.set_class(side == "Right", "tasks-right")

    def apply_preferences(self, updated: DisplayOptions | None):
        if updated is None:
            return
        try:
            updated.save(self.config)
        except OSError:
            self.notify("Display choices apply to this session only. Check your profile folder.", severity="warning")
        self.options = updated
        self.arrange_panes()
        self.layout_workspace()
        self.action_reload()

    def action_side(self):
        left = self.options.side == "Left"
        automatic = self.options.side == "Automatic"
        if automatic:
            left = self.query_one("#inspector").display
        self.apply_preferences(replace(self.options, side="Right" if left else "Left"))
        label = self.options.side.lower()
        self.notify(f"Tasks on the {label} in wide layouts", timeout=1.5)

    def action_preferences(self):
        self.push_screen(DisplaySettings(self.options), self.apply_preferences)

    def auto_reload(self):
        # Every local edit just reloaded the workspace. An idle timer tick
        # in that same second should not cut off its feedback.
        if len(self.screen_stack) == 1 and not self.mode and self.listing.response is None:
            self.action_reload()

    def on_resize(self, event: events.Resize):
        # Textual publishes App.size in its base handler after this method.
        # Use this event's measurements, including on the very first resize.
        if self._loaded and len(self.screen_stack) == 1:
            self.layout_workspace(event.size)

    def layout_workspace(self, current_size=None):
        width, height = current_size or self.size
        small = height < 21 or width < 65 or self.config.theme_compact
        self.screen.set_class(small, "small")
        self.screen.set_class(height < 30, "dense")
        self.query_one("#brand-art").display = not small
        self.query_one("#panels").display = width >= 76 and height >= 17
        self.query_one("#calendar").display = width >= 95 and not small
        self.query_one("#inspector").display = width >= 126 and height >= 26
        self.query_one("#detail").display = height >= 14 and not self.query_one("#inspector").display
        self.query_one("#summary").display = height >= 12 and width >= 54
        self.query_one("#columns").display = height >= 13
        self.update_header(width)
        self.call_after_refresh(self.update_selection)

    def update_header(self, width=None):
        width = self.size.width if width is None else width
        opened, late, due, done = summary(list(self.task_index.values()))
        stamp = date.today()
        if self.screen.has_class("small"):
            title = Text.assemble(
                ("TASK ZEN  " if self.zen else "NINJA  ", f"bold {MINT}"),
                (f"{opened} open   ", SKY),
                (f"{late} late   ", ROSE),
                (f"{due} today", PEACH),
            )
        else:
            title = Text.assemble(
                ("TASK ZEN" if self.zen else "PRODUCTIVITY NINJA", "bold"),
                (f"   v{__version__}\n", MUTED),
                (f"{opened}", f"bold {SKY}"),
                " open   ",
                (str(late), f"bold {ROSE}"),
                " late   ",
                (str(due), f"bold {PEACH}"),
                " today\n",
                progress(done, opened + done, 10),
            )
        if self._timer_label:
            title.append("  " + self._timer_label, f"bold {MINT}")
        self.query_one("#counters", Static).update(title)
        self.query_one("#calendar", Static).update(
            Text.assemble(
                (stamp.strftime("%A").upper(), f"bold {SKY}"),
                ("\n" + stamp.strftime("%d %B %Y"), MUTED),
                ("\n♪ " + self.audio.track if self.audio.track else "\nMarkdown", MINT),
            )
        )
        projects = len({name for name, _ in self.task_index})
        estimate = sum(item.time_estimate or 0 for item in self.views["open"])
        stats = f"Total: {len(self.task_index)}   Projects: {projects}   Blocked: {len(self.views['blocked'])}"
        if self.audio.track:
            stats = f"♪ {self.audio.track}   " + stats
        if estimate and width >= 74:
            stats += f"   Estimated: {estimate // 60}h {estimate % 60:02d}m"
        self.query_one("#summary", Static).update(fit(Text(stats, MUTED), width - 4))
        self.query_one("#keys", Static).update(key_bar(width - 2, self.mode))
        for link in self.query(ViewLink):
            shown = self.views[link.key]
            count = sum(t.project == self.project for t in shown) if self.project else len(shown)
            link.show_count(count, link.key == self.view)

    def action_reload(self, preferred=None):
        try:
            access.require_cloud(Path(self.config.data_dir))
        except TodoCliError as exc:
            if not self._sync_paused:
                self.notify(str(exc), title="Sync paused", severity="warning")
            self._sync_paused = True
            return
        self._sync_paused = False
        try:
            tasks = self.storage.get_all_todos()
        except (TodoCliError, OSError) as exc:
            self.notify(str(exc), severity="error")
            return
        index = {(task.project, task.id): task for task in tasks}
        if len(index) != len(tasks):
            self.notify("Duplicate IDs in a project. Repair them before editing.", severity="error")
            return
        self.task_index = index
        self._day = date.today()
        self.views = build_views(tasks, self.options.keep_today)
        self.update_header()
        self.filter_rows(preferred=preferred)

    def filter_rows(self, reset=False, preferred=None):
        old = self.listing.selected
        if preferred is None and old and not reset:
            preferred = old.project, old.id
        rows = self.views[self.view]
        if self.project:
            rows = [row for row in rows if row.project == self.project]
        if self.filter_day:
            rows = [row for row in rows if row.due_date and row.due_date.date() == self.filter_day]
        if self.filter_text:
            rows = [row for row in rows if matches(row, self.filter_text)]
        rows = sorted(rows, key=SORTS[self.sort_name])
        fallback = 0 if reset else self.listing.cursor
        index = next((i for i, row in enumerate(rows) if (row.project, row.id) == preferred), fallback)
        self.listing.replace_rows(rows, index)
        empty = self.query_one("#getting-started", Static)
        self.listing.display = bool(rows)
        empty.display = not rows
        if not rows:
            if self.filter_text or self.filter_day or self.project:
                empty.update("No matches. Esc clears your search.")
            elif self.view == "open":
                empty.update(
                    Text.assemble(
                        ("All clear\n\n", f"bold {MINT}"),
                        ("a  ", f"bold {MINT}"), "Add your first task\n" if not self.task_index else "Add another task\n",
                        ("Try  Buy tea #home due today\n\n", MUTED),
                        "F2  Practice    :  Actions    ?  Keys",
                    )
                )
            else:
                empty.update("No tasks here. Press 1 for all open tasks.")
        self.update_selection()

    def update_selection(self):
        if not self._loaded or len(self.screen_stack) != 1:
            return
        task = self.listing.selected
        count = len(self.listing.rows)
        width = self.query_one("#content").content_size.width
        bar = Text.assemble(
            (ALL_VIEWS[self.view], f"bold {MINT}"), (f"   {self.listing.cursor + 1 if count else 0}/{count}", MUTED)
        )
        if self.project:
            bar.append("   #" + self.project, SKY)
        if self.filter_day:
            bar.append("   " + str(self.filter_day), PEACH)
        if self.filter_text:
            bar.append("   / " + self.filter_text, IRIS)
        sort = f"s  {self.sort_name}"
        if width >= bar.cell_len + len(sort) + 4:
            bar.append(" " * (width - bar.cell_len - len(sort) - 2) + sort, MUTED)
        self.query_one("#toolbar", Static).update(fit(bar, width - 2))
        width = self.listing.scrollable_content_region.width or width
        labels = Text(" " * self.listing.id_width + "ID   " + ("PRI " if width >= 31 else "") + "TASK", style=MUTED)
        if width >= 66:
            labels.append(" " * max(0, width - 11 - min(18, width // 5) - labels.cell_len) + "PROJECT")
        if width >= 40:
            labels.append(" " * max(0, width - 4 - labels.cell_len) + "DUE")
        self.query_one("#columns", Static).update(fit(labels, width))
        detail, inspector = Text(), Text()
        if task:
            status = task.status.value.replace("_", " ").title()
            _, color = PRIORITIES[task.priority]
            due = task.due_date.strftime("%a %d %b %Y") + schedule_label(task) if task.due_date else "No due date"
            tags = "  ".join(["@" + t for t in task.tags + task.context] + ["+" + a for a in task.assignees])
            detail = Text.assemble(
                (f"#{task.project}   ", SKY),
                (task.priority.value.title(), color),
                f"   {status}   {due}\n",
                (task.text, "bold"),
                ("\n" + tags, IRIS),
            )
            inspector = Text.assemble(
                ("TASK  ", MUTED),
                (str(task.id), SKY),
                ("    PINNED" if task.pinned else "", PEACH),
                ("\n\n" + task.text + "\n\n", "bold"),
                ("#" + task.project + "\n", SKY),
                (tags, IRIS),
            )
            for label, value in (
                ("Status", status),
                ("Priority", task.priority.value.title()),
                ("Due", due),
                ("Start", task.start_date and task.start_date.date()),
                ("Estimate", task.time_estimate and f"{task.time_estimate} min"),
                ("Subtasks", len(task.children)),
                ("Notes", task.description or "\n".join(task.notes)),
            ):
                if value:
                    inspector.append("\n\n" + label.upper() + "\n", MUTED)
                    inspector.append(str(value), color if label == "Priority" else "")
        self.query_one("#detail", Static).update(detail)
        self.query_one("#inspector", Static).update(inspector)

    def action_move(self, delta: int):
        self.listing.select(self.listing.cursor + delta)
        self.update_selection()

    def action_reorder(self, delta: int):
        if self.sort_name != "Manual":
            self.notify("Press s to choose Manual order, then Shift+↑ or Shift+↓.")
            return
        task = self.listing.selected
        if task is None:
            return
        try:
            reorder_tasks(self.storage, self.listing.rows, self.listing.cursor, delta)
            self.action_reload(preferred=(task.project, task.id))
        except (TodoCliError, ValueError, OSError) as exc:
            self.notify(str(exc), severity="error")

    def action_first(self):
        self.action_move(-len(self.listing.rows))

    def action_last(self):
        self.action_move(len(self.listing.rows))

    def action_page(self, direction):
        self.action_move(direction * max(1, self.listing.size.height - 1))

    def action_cycle(self, direction):
        keys = list(VIEWS if self.view in VIEWS else ALL_VIEWS)
        self.select_view(keys[(keys.index(self.view) + direction) % len(keys)])

    def select_view(self, key):
        if self.mode:
            return
        self.view = key
        self.filter_day = None
        self.update_header()
        self.filter_rows(reset=True)

    action_view = select_view

    def action_sort(self):
        keys = list(SORTS)
        self.sort_name = keys[(keys.index(self.sort_name) + 1) % len(keys)]
        self.filter_rows()

    def check_action(self, action, parameters):
        # Never interpret text typed in a prompt as a task command after Tab or a click.
        if self.mode and action != "back":
            return False
        return super().check_action(action, parameters)

    def action_details(self):
        if task := self.listing.selected:
            self.push_screen(DetailScreen(task), lambda edit: self.action_editor() if edit else None)

    def update_clock(self):
        info = self.clock.status()
        seconds = info.get("remaining_seconds", 0)
        prefix = "Paused" if info["state"] == "paused" else "Break" if "break" in info["state"] else "Focus"
        label = f"{prefix} {seconds // 60:02d}:{seconds % 60:02d}" if self.clock.timer else ""
        if self._timer_label and not label and len(self.screen_stack) == 1:
            self.notify("Session ended. Press f to start another.", title="Focus")
        if label != self._timer_label and len(self.screen_stack) == 1 and self._loaded:
            self._timer_label = label
            self.update_header()

    def action_actions(self):
        locked = access.required(self.config) and not access.plus()
        choices = tuple((key, label, "Plus" if locked and key in PREMIUM else shortcut)
                        for key, label, shortcut in ACTIONS)
        self.push_screen(Picker("Actions", choices), self.action_pick)

    def action_pick(self, key):
        if not key:
            return
        try:
            if key in PREMIUM:
                access.require(self.config, PREMIUM[key])
            if key in {"plan", "overdue", "focus", "board", "week", "projects", "batch", "steps"}:
                access.require_cloud(Path(self.config.data_dir))
        except TodoCliError as error:
            self.push_screen(Note("Task Zen Plus", str(error) + "\n\n" + access.RETRY +
                                  "\n\nExisting tasks stay available. Use the free list or export a copy.", plus=True))
            return
        selected = self.listing.selected
        if key == "native":
            self.push_screen(Picker("Task Zen for Apple devices", NATIVE), self.action_pick)
        elif key.startswith("apple:"):
            try:
                launch(key[6:])
            except TodoCliError as error:
                self.push_screen(Note("Open on an Apple device", str(error)))
        elif key == "media":
            from ..application.media import items
            if not selected:
                self.notify("Choose a task first.")
                return
            attachments = items(selected)
            actions = [(str(index), f"{index+1}   {row.kind} · {row.caption}", "") for index, row in enumerate(attachments)]
            actions.extend([("link", "Add an HTTPS link", ""), ("file", "Attach a photo or video", "Here")])
            self.push_screen(Picker(f"Media   ·   Task {selected.id}", tuple(actions)),
                             lambda result: self.media_choice(selected, attachments, result))
        elif key in {"event", "export", "import"}:
            from .exchange import Exchange
            if key == "event" and not selected:
                self.notify("Choose a task first.")
                return
            self.push_screen(Exchange(self.storage, key, selected, self.project), self.file_result)
        elif key == "repeat":
            from ..application.repetition import RULES
            if not selected:
                self.notify("Choose a task first.")
                return
            choices = tuple((rule, rule.capitalize(), "Current" if rule == (selected.recurrence or "off") else "")
                            for rule in (*RULES, "off"))
            self.push_screen(Picker("Repeat on completion", choices), lambda rule: self.write_repeat(selected, rule))
        elif key == "format":
            from ..application.writing import STYLES
            if not selected:
                self.notify("Choose a task first.")
                return
            choices = tuple((field + ":" + kind, f"{field}  ·  {kind.capitalize()}", "")
                            for field in ("Title", "Description") for kind in (*STYLES, "clear"))
            self.push_screen(Picker("Format selected task", choices), lambda style: self.write_style(selected, style))
        elif key == "projects":
            try:
                names = sorted(self.storage.list_projects())
            except (TodoCliError, OSError) as exc:
                self.notify(str(exc), severity="error")
                return
            options = [("project:", "All projects", "Esc")]
            options.extend(("project:" + name, name, "") for name in names)
            self.push_screen(Picker("Projects", tuple(options)), self.action_pick)
        elif key == "lists":
            self.push_screen(Picker("Lists", tuple(("list:" + k, v, str(i) if i < 10 else "") for i, (k, v)
                                                    in enumerate(ALL_VIEWS.items(), 1))), self.action_pick)
        elif key.startswith("project:"):
            self.project = key[8:] or None
            self.filter_text = ""
            self.select_view("open")
        elif key.startswith("list:"):
            self.select_view(key[5:])
        elif key == "week":
            rows = [t for t in self.task_index.values() if not self.project or t.project == self.project]
            self.push_screen(Picker("Week ahead   ·   choose a day", week_choices(rows),
                                    guard=lambda: access.require(self.config, "Week ahead")), self.action_pick)
        elif key.startswith("day:"):
            self.view = "open"
            self.filter_text = ""
            self.filter_day = date.fromisoformat(key[4:])
            self.filter_rows(reset=True)
        elif key == "fits":
            from .studio import WhatFits
            self.push_screen(WhatFits(list(self.task_index.values()), self.project), self.show_suggestion)
        elif key == "activity":
            rows = [t for t in self.task_index.values() if not self.project or t.project == self.project]
            opened, overdue, due, done = summary(rows)
            blocked = sum(t.is_open() and t.status == TodoStatus.BLOCKED for t in rows)
            mins = sum(max(0, (t.time_estimate or 0) - t.time_spent) for t in rows if t.is_open())
            self.push_screen(Note("Activity", f"{opened} open     {done} completed\n\n{due} today     "
                                  f"{overdue} overdue     {blocked} blocked\n\n{mins} estimated minutes left"))
        elif key in {"plan", "overdue"}:
            if key == "plan" and (not selected or not selected.is_open()):
                self.notify("Select an open task first.")
                return
            self.push_screen(Reschedule(self.storage, selected if key == "plan" else None, self.project), self.plan_saved)
        elif key in {"steps", "batch"}:
            self.push_screen(Batch(self.storage, key == "steps", self.project), self.batch_saved)
        elif key == "focus":
            self.push_screen(FocusClock(self.clock, selected))
        elif key == "board":
            self.push_screen(Board(self.storage, self.project, selected), self.board_closed)
        elif key == "plus":
            from ..cli.membership import describe
            try:
                status = describe(access.status())
            except (TodoCliError, OSError) as error:
                status = str(error)
            self.push_screen(Note("Task Zen Plus", status + "\n\n" + access.RETRY +
                                  "\n\nPlans, trials and restores are managed by Apple.", plus=True))
        elif key == "start":
            self.push_screen(Practice(), lambda add: self.action_prompt("add") if add else None)
        elif key in {"add", "search"}:
            self.action_prompt(key)
        elif key == "editor":
            self.action_editor(True)
        else:
            commands = {"voice": self.action_speak, "music": self.action_music, "settings": self.action_preferences,
                        "side": self.action_side, "help": self.action_guide, "undo": self.action_undo}
            if key in commands:
                commands[key]()

    def show_suggestion(self, preferred):
        if preferred:
            self.view, self.filter_text, self.filter_day = "open", "", None
            self.action_reload(preferred)
            if preferred not in self.task_index or not self.task_index[preferred].is_open():
                self.notify("The suggested task has changed. Try What fits again.")

    def media_choice(self, selected, rows, result):
        if not result:
            return
        from .exchange import MediaEntry
        from .studio import Picker
        if result in ("link", "file"):
            self.push_screen(MediaEntry(self.storage, selected, result == "link"), self.file_result)
            return
        item = rows[int(result)]
        actions = [("cancel", "Go back", "Esc"),
                   ("open", "Open in Quick Look" if item.local else f"Open {item.caption} in your browser", "")]
        if item.local:
            actions.append(("detach", "Detach and keep original file", ""))
        self.push_screen(Picker(f"{item.kind}   ·   {item.caption}", tuple(actions)),
                         lambda choice: self.media_action(selected, item, choice))

    def media_action(self, selected, item, choice):
        from ..application import media
        try:
            if choice == "open":
                media.open_item(self.storage, selected, item)
            elif choice == "detach":
                media.detach(self.storage, selected, item)
                self.action_reload((selected.project, selected.id))
                self.notify("Detached. The original file is unchanged.")
        except (TodoCliError, OSError, ValueError) as error:
            self.notify(str(error), severity="error")

    def file_result(self, message):
        if message:
            self.action_reload()
            self.notify(message)

    def write_repeat(self, task, rule):
        if not rule:
            return
        from ..application.repetition import set_rule
        try:
            set_rule(self.storage, task.id, task.project, rule, expected=task)
        except (TodoCliError, ValueError, OSError) as error:
            self.notify(str(error), severity="error")
            return
        self.action_reload((task.project, task.id))
        self.notify(f"Repeat set to {rule}.")

    def write_style(self, task, style):
        if not style:
            return
        from ..application.writing import style_task
        field, kind = style.split(":")
        try:
            style_task(self.storage, task.id, task.project, kind, description=field == "Description", expected=task)
        except (TodoCliError, ValueError, OSError) as error:
            self.notify(str(error), severity="error")
            return
        self.action_reload((task.project, task.id))
        self.notify(f"{field} updated. Press u to undo.")

    def plan_saved(self, count):
        if count:
            self.action_reload()
            self.notify(f"Rescheduled {count}. Press u to undo.")

    def batch_saved(self, item):
        if item:
            self.view, self.filter_text, self.filter_day = "open", "", None
            self.action_reload(item)
            self.notify("Saved. Press u to undo the batch.")

    def board_closed(self, item):
        if item:
            self.filter_text, self.filter_day = "", None
        self.action_reload(item)
        if item and (task := self.task_index.get(item)):
            self.view = "cancelled" if task.status == TodoStatus.CANCELLED else "done" if task.completed else "open"
            self.filter_rows(preferred=item)
            self.action_editor()

    def action_guide(self):
        self.push_screen(KeyGuide())

    def action_music(self):
        self.push_screen(Soundscapes(self.audio.track), self.play_track)

    def play_track(self, name: str | None):
        if name is None:
            return
        try:
            if name == "Off":
                self.audio.stop()
            else:
                self.audio.select(name)
                self.watch_audio()
        except OSError:
            self.audio_problem()
        self.update_header()

    def watch_audio(self):
        if not self._audio_timer:
            self._audio_timer = self.set_interval(1, self.poll_audio)

    def poll_audio(self):
        try:
            self.audio.poll()
        except OSError:
            self.audio_problem()
            if len(self.screen_stack) == 1:
                self.update_header()
        if not self.audio.music and not self.audio.tone and self._audio_timer:
            self._audio_timer.stop()
            self._audio_timer = None

    def audio_problem(self):
        self.notify("Check audio output. Use afplay on macOS or install ffplay elsewhere.", severity="warning")

    def action_speak(self):
        self.audio.close()
        self.update_header()
        self.push_screen(SpeakTask(self.config), self.review_voice)

    def review_voice(self, draft: str | None):
        if draft is None:
            return
        self.action_prompt("add")
        field = self.query_one("#search", Input)
        field.value = draft
        field.cursor_position = len(draft)

    def action_prompt(self, mode):
        self.mode = mode
        field = self.query_one("#search", Input)
        field.placeholder = "Add a task · #project @tag due tomorrow" if mode == "add" else "Find in this view"
        field.value = self.filter_text if mode == "search" else ""
        field.display = True
        field.focus()
        self.query_one("#toolbar").display = False
        self.update_header()

    def on_input_changed(self, event: Input.Changed):
        if event.input.id == "search" and self.mode == "search":
            self.filter_text = event.value
            self.filter_rows(reset=True)

    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id != "search":
            return
        preferred = None
        if self.mode == "add":
            try:
                with self.storage.transaction():
                    task = add_task_from_input(storage=self.storage, config=self.config, input_text=event.value, project=self.project).todo
                    self.history.append(OperationRecord.create("add", todo_id=task.id, after=task))
                preferred = task.project, task.id
                if self.project and self.project != task.project:
                    self.project = task.project
                self.filter_day = None
                self.view = "open"
                self.filter_text = ""
            except (TodoCliError, ValueError, OSError) as exc:
                self.notify(str(exc), severity="error")
                return
        self.close_prompt()
        if preferred:
            self.action_reload(preferred)

    def close_prompt(self):
        self.mode = None
        self.query_one("#search").display = False
        self.query_one("#toolbar").display = True
        self.screen.set_focus(None)
        self.update_header()
        self.update_selection()

    def action_back(self):
        if not self.mode and not self.filter_text:
            if self.filter_day:
                self.filter_day = None
            else:
                self.project = None
        if self.mode == "search" or self.mode is None:
            self.filter_text = ""
            self.filter_rows()
        self.close_prompt()

    def show_response(self, old: Todo, position: int):
        new = self.task_index.get((old.project, old.id))
        action = task_action(old, new)
        if action is None:
            return
        if getattr(self.options, "bell_" + action):
            self.bell()
        effect = getattr(self.options, action)
        try:
            self.audio.hit(action, effect, getattr(self.options, "sound_" + action))
            if self.audio.tone:
                self.watch_audio()
        except OSError:
            self.audio_problem()
        self.listing.show_response(new or old, position, effect, getattr(self.options, "speed_" + action))
        if self.listing.response is not None:
            self.query_one("#getting-started").display = False

    def action_change(self, key, task=None):
        task = task or self.listing.selected
        if not task:
            return
        try:
            position = self.listing.cursor
            change_one(self.storage, task.project, task.id, key, task)
            self.action_reload()
            self.show_response(task, position)
        except (TodoCliError, ValueError, OSError) as exc:
            self.notify(str(exc), severity="error")

    def action_delete(self):
        task = self.listing.selected
        if task:
            self.push_screen(
                ConfirmDelete(task), lambda confirmed: self.action_change("delete", task) if confirmed else None
            )

    def action_undo(self):
        try:
            record = self.history.undo_last(self.storage)
            self.action_reload((record.before_project, record.todo_id))
            self.notify("Change undone")
        except (TodoCliError, OSError) as exc:
            self.notify(str(exc), severity="warning")

    def action_editor(self, new=False):
        task = (
            Todo(0, "", project=self.project or self.config.default_project, priority=self.config.default_priority)
            if new
            else self.listing.selected
        )
        if not task:
            return
        children = [
            t
            for t in self.task_index.values()
            if t.project == task.project and t.parent_id == task.id and not t.archived
        ]
        self._creating = new
        self._expected = None if new else [task, *children]
        copy = Todo.from_dict(task.to_dict())
        self.push_screen(
            EditTodoScreen(
                TaskEntry(task.project, copy),
                self.config,
                [_subtask_from_todo(t) for t in children],
                save_handler=self._save_editor_result,
            ),
            self.editor_closed,
        )

    def editor_closed(self, result):
        if result and self._creating:
            self.view = "done" if result.status == TodoStatus.COMPLETED else "open"
            self.filter_text = ""
        previous, index = self.listing.selected, self.listing.cursor
        self._expected = None
        self.layout_workspace()
        self.action_reload((result.project, result.todo_id) if result else None)
        if previous and result and not self._creating and result.project == previous.project:
            self.show_response(previous, index)

    def _save_editor_result(self, result: EditResult) -> EditResult:
        saved = self._save_edit_result(result)
        self._expected = [
            t
            for t in self.storage.load_project(saved.project)[1]
            if t.id == saved.todo_id or t.parent_id == saved.todo_id and not t.archived
        ]
        return saved

    def _save_edit_result(self, result: EditResult) -> EditResult:
        return save_edit(self.storage, result, self._expected)

    def _move_task_to_panel(self, project_name: str, todo_id: int, panel_key: str) -> None:
        change_one(self.storage, project_name, todo_id, panel_key)

    def _toggle_pin(self, project_name: str, todo_id: int) -> None:
        change_one(self.storage, project_name, todo_id, "pin")
