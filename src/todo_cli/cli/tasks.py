"""Command registration, short aliases, and core task workflows."""

import json
import os
import sys
from datetime import date
from difflib import get_close_matches
from functools import wraps
from importlib import import_module
from itertools import zip_longest
from typing import Optional

import click
from click.shell_completion import CompletionItem
from rich.console import Console
from rich.markup import escape
from rich.text import Text

from ..access import check_workspace_path, device_state
from .. import __version__
from ..application.task_commands import prepare_task_from_input
from ..config import get_config, load_config
from ..core.errors import TaskNotFoundError, TodoCliError, ValidationError
from ..domain import (
    Priority,
    Todo,
    TodoStatus,
)
from ..domain.order import manual_key
from ..domain.parser import SmartDateParser
from ..domain.schedule import PRESETS, next_due, parse_clock, read_schedule, schedule_label, set_schedule
from ..presentation import (
    IRIS,
    MINT,
    MUTED,
    PEACH,
    ROSE,
    RULE,
    SKY,
    agenda_key,
    banner,
    due_key,
    fit,
    plain_task,
    section_for,
    summary,
    task_line,
)
from ..application.repetition import RULES, save_changes, set_rule
from ..services.operation_history import OperationHistory, OperationRecord
from ..storage import Storage
from ..theme import (
    get_priority_style,
    get_themed_console,
)
from ..utils.datetime import ensure_aware, max_utc, now_utc
from ..validation import (
    validate_name_tokens,
    validate_project_name,
    validate_removal,
    validate_task_text,
    validate_todo_id,
)
from .companion import LISTS, open_app
from .completion import create_completion_group
from .error_handling import exit_with_error
from .recurring import (
    _manager,
    delete_recurring,
    generate_recurring,
    list_recurring,
    pause_recurring,
    recurring,
    resume_recurring,
)


# Dynamic console - no longer created at module level
def get_console():
    """Get a themed console that reflects current configuration."""
    return get_themed_console()


def _get_query_engine():
    from ..services import QueryEngine

    return QueryEngine(str(device_state(get_config())))


def _get_recommend_engine():
    from ..services import TaskRecommendationEngine

    return TaskRecommendationEngine()


DASHBOARD_SECTION_TITLES = {
    "pinned": ("Pinned", PEACH),
    "overdue": ("Overdue", ROSE),
    "today": ("Due today", MINT),
    "upcoming": ("Next 7 days", SKY),
    "later": ("Later", IRIS),
    "backlog": ("No date", MUTED),
}
SORT_FIELDS = ["agenda", "manual", "priority", "due", "created", "project", "status", "text", "id"]


COMMON_COMMANDS = [
    ("todo", "Show your day"),
    ("todo tui", "Open the keyboard dashboard"),
    ('todo add "Review PR @work due tomorrow"', "Add a task"),
    ("todo list", "List active tasks"),
    ("todo done <id>", "Complete a task"),
    ("todo edit <id> --text ...", "Edit a task"),
    ("todo delete <id>", "Delete a task"),
    ("todo undo", "Undo last change"),
    ("todo search <query>", "Search tasks"),
    ("todo projects", "List projects"),
]


COMMAND_CATEGORIES = [
    (
        "Core",
        [
            "add",
            "quick",
            "list",
            "today",
            "brief",
            "show",
            "done",
            "reopen",
            "block",
            "unblock",
            "edit",
            "delete",
            "undo",
            "pin",
            "bulk",
            "projects",
            "search",
            "export",
            "import",
            "style",
            "media",
        ],
    ),
    ("Views and Planning", ["tui", "dashboard", "board", "week", "batch", "reschedule", "repeat", "fits", "recommend", "queries", "recurring"]),
    ("Organization", ["tag", "ctx", "dep"]),
    ("Focus and Notifications", ["focus", "notify"]),
    ("Integrations", ["mcp", "spotlight", "app-sync", "sync", "calendar", "ai", "voice", "web", "collab"]),
    ("Maintenance", ["info", "open", "backup", "doctor", "theme", "completion"]),
    ("Advanced", ["analytics", "dashboard-mgr", "demo"]),
]


# Root help and shell discovery should not start the web server, read credentials
# or initialize analytics. Import a service only when its command is selected.
LAZY_COMMANDS = {
    "mcp": ("mcp_server", "mcp_command", "Connect a local MCP client over stdio."),
    "spotlight": ("spotlight", "spotlight", "Install or manage the Mac search companion."),
    "analytics": ("analytics_commands", "get_analytics_commands", "Review trends and completion data."),
    "app-sync": ("app_sync", "app_sync_group", "Manage external task providers."),
    "doctor": ("doctor", "doctor", "Diagnose local data and setup."),
    "theme": ("theme_cmds", "get_theme_commands", "Browse and select color themes."),
    "dep": ("dependencies", "get_dependencies_commands", "Manage task dependencies."),
    "ctx": ("context", "get_context_commands", "Switch working contexts."),
    "tag": ("tags", "get_tags_commands", "Organize tags."),
    "backup": ("backup", "get_backup_commands", "Back up and restore projects."),
    "web": ("web", "web", "Run the web interface."),
    "dashboard-mgr": ("dashboard_commands", "dashboard_group", "Manage custom dashboards."),
    "voice": ("voice_commands", "voice_group", "Capture tasks by voice."),
    "ai": ("ai_commands", "ai_group", "Use the optional AI assistant."),
    "focus": ("pomodoro_commands", "focus_group", "Run a focus timer."),
    "collab": ("collab_commands", "collab_group", "Manage shared projects."),
    "demo": ("demo_commands", "demo_group", "Manage example data."),
    "calendar": ("calendar", "calendar_group", "Manage calendars."),
    "sync": ("calendar", "sync_group", "Manage multi-device synchronization."),
    "export": ("export", "export", "Export tasks to a file."),
    "import": ("transfer", "import_tasks", "Preview tasks from a file, then add copies."),
    "media": ("transfer", "task_media", "Review links or attach and preview local media."),
    "style": ("transfer", "style", "Format a task title or description."),
    "notify": ("notifications", "notify", "Manage task notifications."),
}
ALIASES = {
    "a": "add",
    "ls": "list",
    "l": "list",
    "x": "done",
    "e": "edit",
    "rm": "delete",
    "u": "undo",
    "s": "search",
    "find": "search",
    "ui": "tui",
    "t": "today",
}


class CategorizedGroup(click.Group):
    """Root Click group that presents commands by workflow instead of alphabetically."""

    def shell_complete(self, ctx, incomplete):
        """Use the registry descriptions without importing optional integrations."""
        commands = [
            CompletionItem(name, help=command.get_short_help_str())
            for name, command in sorted(self.commands.items())
            if not command.hidden and name.startswith(incomplete)
        ]
        return commands + click.Command.shell_complete(self, ctx, incomplete)

    def get_command(self, ctx, cmd_name):
        cmd_name = ALIASES.get(cmd_name, cmd_name)
        if cmd_name in LAZY_COMMANDS:
            module, symbol, _ = LAZY_COMMANDS[cmd_name]
            command = getattr(import_module(f".{module}", __package__), symbol)
            return command() if symbol.startswith("get_") else command
        command = super().get_command(ctx, cmd_name)
        if command is not None or ctx.resilient_parsing:
            return command

        visible = [name for name, cmd in self.commands.items() if not getattr(cmd, "hidden", False)]
        matches = get_close_matches(cmd_name, visible, n=1, cutoff=0.72)
        if matches:
            ctx.fail(f"No such command '{cmd_name}'.\n\nDid you mean '{matches[0]}'?")

        return None

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except (TodoCliError, OSError) as error:
            exit_with_error(error, console=Console(stderr=True))

    def format_commands(self, ctx, formatter):
        """Render common commands first, then categorized command groups."""
        visible_commands = {name: cmd for name, cmd in self.commands.items() if not getattr(cmd, "hidden", False)}

        with formatter.section("Common commands"):
            formatter.write_dl(COMMON_COMMANDS, col_max=41)
        with formatter.section("Shortcuts"):
            formatter.write_text("a add    ls list    t today    x done    e edit")
            formatter.write_text("s search    rm delete    u undo    ui tui")

        rendered = set()
        for category, names in COMMAND_CATEGORIES:
            rows = []
            for name in names:
                command = visible_commands.get(name)
                if command is None:
                    continue
                rendered.add(name)
                rows.append((name, command.get_short_help_str()))
            if rows:
                with formatter.section(category):
                    formatter.write_dl(rows)

        leftovers = sorted(set(visible_commands) - rendered)
        if leftovers:
            with formatter.section("Other"):
                formatter.write_dl([(name, visible_commands[name].get_short_help_str()) for name in leftovers])


def _completion_items(values, incomplete, prefix=""):
    """Build Click completion items for values matching the incomplete token."""
    matches = []
    for value in sorted(set(values)):
        completion = f"{prefix}{value}"
        if completion.startswith(incomplete):
            matches.append(CompletionItem(completion))
    return matches


def _completion_config(ctx):
    # Shell completion skips Click callbacks, including main's profile selection.
    from pathlib import Path

    if ctx is not None and (path := ctx.find_root().params.get("config")):
        return load_config(Path(path))
    return get_config()


def _load_completion_todos(ctx):
    """Load todos for data-backed shell completion, returning an empty list on failure."""
    try:
        config = _completion_config(ctx)
        storage = Storage(config)
        projects = storage.list_projects() or [config.default_project]
        todos = []
        for project_name in projects:
            _, project_todos = storage.load_project(project_name)
            todos.extend(project_todos)
        return todos
    except Exception:
        return []


def _complete_projects(ctx, param, incomplete):
    try:
        config = _completion_config(ctx)
        storage = Storage(config)
        return _completion_items(storage.list_projects() or [config.default_project], incomplete)
    except Exception:
        return []


def _complete_tags(ctx, param, incomplete):
    tags: list[str] = []
    for todo in _load_completion_todos(ctx):
        tags.extend(todo.tags or [])
    return _completion_items(tags, incomplete)


def _complete_contexts(ctx, param, incomplete):
    contexts: list[str] = []
    for todo in _load_completion_todos(ctx):
        contexts.extend(todo.context or [])
    return _completion_items(contexts, incomplete)


def _saved_query_names(ctx):
    try:
        from ..services import QueryEngine

        return QueryEngine(str(device_state(_completion_config(ctx)))).list_saved_queries().keys()
    except Exception:
        return []


def _complete_saved_query_names(ctx, param, incomplete):
    return _completion_items(_saved_query_names(ctx), incomplete)


def _complete_saved_query_refs(ctx, param, incomplete):
    if not incomplete.startswith("@"):
        return []
    return _completion_items(_saved_query_names(ctx), incomplete, prefix="@")


def get_storage() -> Storage:
    """Get initialized storage instance."""
    ctx = click.get_current_context(silent=True)
    if ctx and "storage" in ctx.meta:
        return ctx.meta["storage"]
    return Storage(get_config())


def writes_tasks(callback):
    """One writer at a time, including ID allocation and undo history."""

    @wraps(callback)
    def run(*args, **kwargs):
        storage = get_storage()
        click.get_current_context().meta["storage"] = storage
        with storage.transaction():
            return callback(*args, **kwargs)

    return run


def get_operation_history() -> OperationHistory:
    """Get operation history for the current configuration."""
    return OperationHistory(get_config())


def _snapshot_todo(todo: Todo) -> Todo:
    """Capture a detached todo snapshot for history records."""
    return Todo.from_dict(todo.to_dict())


def _record_operation(record: OperationRecord) -> None:
    get_operation_history().append(record)


def format_todo_for_display(todo: Todo, show_id: bool = True) -> str:
    """Format a todo for display with themed styling."""
    text = escape(todo.text)
    parts = [f"[primary]{todo.id}[/primary]"] if show_id else []
    parts.append(f"[bold]{text}[/bold]")
    parts.append(f"[muted]#{escape(todo.project)}[/muted]")
    if todo.pinned:
        parts.append("[warning]PIN[/warning]")
    if todo.priority != Priority.MEDIUM:
        parts.append(f"[{get_priority_style(todo.priority.value)}]{todo.priority.value.upper()}[/]")
    if todo.due_date:
        color = "critical" if todo.is_overdue() else "primary"
        parts.append(f"[{color}]{todo.due_date:%Y-%m-%d}{schedule_label(todo)}[/]")
    parts.extend("@" + escape(t) for t in [*todo.tags, *todo.context])
    parts.extend("+" + escape(a) for a in todo.assignees)
    return " ".join(parts)


def _find_todo(storage: Storage, todo_id: int, project: Optional[str] = None):
    """Find a todo and return its project object and containing list."""
    todo_id = validate_todo_id(todo_id)
    project = validate_project_name(project)

    found = storage.find_task(todo_id, project)
    if found:
        return found
    raise TaskNotFoundError(todo_id, project=project)


def _parse_due_date(value: str):
    """Parse a due-date setter value."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError("Due date cannot be empty.")
    if cleaned.lower() in {"none", "clear", "remove"}:
        return None

    due_date = SmartDateParser().parse(cleaned)
    if due_date is None:
        raise ValidationError(
            f"Could not parse due date '{value}'.",
            suggestion="Use a date like tomorrow, Friday, or 2026-05-24.",
        )
    return due_date


def _schedule_options(command):
    command = click.option("--at", "time", help="Local due time, e.g. 16:00 or '4 pm'. Use none to clear.")(command)
    return click.option(
        "--remind", type=click.Choice(["none", *PRESETS]), help="Task Zen alert on time or this far in advance."
    )(command)


def _schedule(task: Todo, due: str | None, time: str | None, remind: str | None) -> None:
    clock, minutes = read_schedule(task)
    try:
        if due is not None:
            task.due_date = _parse_due_date(due)
            if not task.due_date:
                if time not in {None, "none"} or remind not in {None, "none"}:
                    raise ValidationError("A time or reminder needs a due date.")
                set_schedule(task, None, None)
                return
        if time is None and remind is None:
            return
        if time is not None:
            if time.lower() == "none":
                clock = None
            else:
                if not clock:
                    minutes = 0
                clock = parse_clock(time)
        if remind is not None:
            if not clock and remind != "none":
                raise ValidationError("Set a due time with --at before choosing a reminder.")
            minutes = PRESETS.get(remind)
        if clock and not task.due_date:
            task.due_date = next_due(clock)
        set_schedule(task, clock, minutes)
    except ValueError as error:
        raise ValidationError(str(error)) from error


@click.command()
@click.argument("input_text", nargs=-1)
@click.option("--project", "-p", shell_complete=_complete_projects, help="Default project if not specified in text")
@click.option("--dry-run", is_flag=True, help="Parse without saving to see what would be created")
@click.option("--suggest", is_flag=True, help="Show suggestions for improving the input")
@click.option("--interactive", "interactive_mode", is_flag=True, help="Prompt for task fields")
@click.option("--priority", type=click.Choice([p.value for p in Priority]), help="Override parsed priority.")
@click.option("--due", help="Override parsed due date, e.g. today, Friday or YYYY-MM-DD.")
@click.option("--tag", "-t", multiple=True, shell_complete=_complete_tags, help="Add a tag. Repeat for more.")
@click.option(
    "--context", "-c", multiple=True, shell_complete=_complete_contexts, help="Add a context. Repeat for more."
)
@_schedule_options
def add(input_text, project, dry_run, suggest, interactive_mode, priority, due, tag, context, time, remind):
    """Capture a task with natural language.

    \b
    Examples:
      todo add "Review PR #studio @web due tomorrow"
      todo add "Call doctor @phone ~high est:30m"
      todo add Deploy app --due Friday --priority high
      todo add "Meeting prep [PIN] energy:high est:1h"
    """
    try:
        storage = get_storage()
        config = get_config()

        if interactive_mode:
            if dry_run or suggest or input_text or priority or due is not None or tag or context or time or remind:
                raise click.UsageError("Use --interactive on its own, or preview text with --dry-run or --suggest.")
            _guided_add(storage, config, project)
            return

        input_text = " ".join(input_text)
        if not input_text:
            raise ValidationError(
                "Task text is required.",
                suggestion='Use `todo add "task"` or `todo add --interactive`.',
            )

        result = prepare_task_from_input(config=config, input_text=input_text, project=project)
        todo = result.todo
        if priority:
            todo.priority = Priority(priority)
        _schedule(todo, due, time, remind)
        todo.tags = list(dict.fromkeys([*todo.tags, *validate_name_tokens(tag, field_name="tag")]))
        todo.context = list(dict.fromkeys([*todo.context, *validate_name_tokens(context, field_name="context")]))
        if dry_run:
            get_console().print("[bold yellow]DRY RUN - Would create:[/bold yellow]")
            get_console().print(f"  {format_todo_for_display(todo, show_id=False)}")
        if suggest:
            click.echo("Suggestions:" if result.suggestions else "No suggestions for this input.")
            for suggestion in result.suggestions:
                click.echo(f"  {suggestion}")
        if dry_run or suggest:
            return

        _save_new_task(storage, todo)
        get_console().print(f"[green]Added:[/green] {format_todo_for_display(result.todo)}")

    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not create todo")


def _save_new_task(storage: Storage, todo: Todo) -> None:
    """Wait for any prompts to finish before taking the write lock."""
    with storage.transaction():
        storage.add_todo(todo)
        _record_operation(
            OperationRecord.create(
                "add",
                todo_id=todo.id,
                after=todo,
                after_project=todo.project,
            )
        )


def _split_prompt_tokens(value: str) -> list[str]:
    """Split comma or space separated prompt input into tokens."""
    return [token for token in value.replace(",", " ").split() if token]


def _guided_add(storage: Storage, config, project: Optional[str]) -> None:
    """Prompt for task fields and save a todo."""
    text = validate_task_text(click.prompt("Task"))
    target_project = click.prompt(
        "Project",
        default=project or config.default_project,
        show_default=True,
    )
    target_project = validate_project_name(target_project)
    priority = click.prompt(
        "Priority",
        type=click.Choice(["critical", "high", "medium", "low"]),
        default=config.default_priority.value,
        show_default=True,
    )
    due_input = click.prompt("Due date", default="", show_default=False)
    tags_input = click.prompt("Tags", default="", show_default=False)
    context_input = click.prompt("Contexts", default="", show_default=False)

    tags = validate_name_tokens(_split_prompt_tokens(tags_input), field_name="tag")
    contexts = validate_name_tokens(_split_prompt_tokens(context_input), field_name="context")
    due_date = _parse_due_date(due_input) if due_input.strip() else None

    next_id = 0
    todo = Todo(
        id=next_id,
        text=text,
        project=target_project,
        priority=Priority(priority),
        due_date=due_date,
        tags=tags,
        context=contexts,
    )

    get_console().print("[bold yellow]Preview:[/bold yellow]")
    get_console().print(f"  {format_todo_for_display(todo)}")
    if not click.confirm("Save this task?", default=True):
        get_console().print("[muted]Task not saved.[/muted]")
        return

    _save_new_task(storage, todo)
    get_console().print(f"[green]Added:[/green] {format_todo_for_display(todo)}")


@click.command()
@click.argument("text", nargs=-1, required=True)
@click.option("--project", "-p", shell_complete=_complete_projects, help="Project to add to (default: inbox)")
@click.option(
    "--priority", type=click.Choice(["critical", "high", "medium", "low"]), default=None, help="Task priority"
)
@click.option("--tag", "-t", multiple=True, shell_complete=_complete_tags, help="Add tags (can be used multiple times)")
@click.option(
    "--context",
    "-c",
    multiple=True,
    shell_complete=_complete_contexts,
    help="Add contexts (can be used multiple times)",
)
@click.option("--due", help="Set a due date, e.g. today, Friday or YYYY-MM-DD.")
@_schedule_options
def quick(text, project, priority, tag, context, due, time, remind):
    """Save a literal title without parsing.

    \b
    Examples:
      todo quick "Call the client"
      todo quick "Review PR" --tag work --priority high
      todo quick "Buy groceries" --context errands --project personal
    """
    try:
        storage = get_storage()
        config = get_config()

        text = validate_task_text(" ".join(text))
        target_project = validate_project_name(project or config.default_project)
        tag = tuple(validate_name_tokens(tag, field_name="tag"))
        context = tuple(validate_name_tokens(context, field_name="context"))
        next_id = 0

        todo = Todo(
            id=next_id,
            text=text,
            project=target_project,
            priority=Priority(priority) if priority else config.default_priority,
            due_date=None,
            tags=list(tag) if tag else [],
            context=list(context) if context else [],
        )

        _schedule(todo, due, time, remind)
        _save_new_task(storage, todo)
        get_console().print(f"[success]Quick added:[/success] {format_todo_for_display(todo)}")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not create todo")


@click.command()
@click.option("--project", "-p", shell_complete=_complete_projects, help="Filter by project")
@click.option(
    "--group-by",
    type=click.Choice(["status", "priority", "tag", "context"]),
    default="status",
    help="Group todos by field",
)
@click.option("--tag", "-t", multiple=True, shell_complete=_complete_tags, help="Filter by tags")
@click.option("--context", "-c", multiple=True, shell_complete=_complete_contexts, help="Filter by contexts")
def board(project: str, group_by: str, tag: tuple, context: tuple):
    """Group tasks into columns."""

    tasks = [
        t
        for t in _tasks(project)
        if not t.archived
        and (not tag or set(tag).intersection(t.tags))
        and (not context or set(context).intersection(t.context))
    ]
    if not tasks:
        click.echo("No matching tasks.")
        return
    groups: dict[str, list[Todo]] = {}
    ranked = group_by == "status" and any("zenOrder" in t.custom_fields for t in tasks)
    for task in sorted(tasks, key=manual_key if ranked else agenda_key):
        keys = {
            "status": [task.status.value],
            "priority": [task.priority.value],
            "tag": task.tags or ["No tag"],
            "context": task.context or ["No context"],
        }[group_by]
        for key in dict.fromkeys(keys):
            groups.setdefault(key, []).append(task)
    order = {
        "status": ["pending", "in_progress", "blocked", "completed", "cancelled"],
        "priority": [p.value for p in Priority],
    }.get(group_by, sorted(groups, key=str.casefold))
    console = get_console()
    columns = min(len(groups), max(1, min(3, console.width // 53))) if not _plain() else 1
    width = (console.width - (columns - 1) * 2) // columns
    keys = [key for key in order if key in groups]
    for start in range(0, len(keys), columns):
        blocks = []
        for key in keys[start : start + columns]:
            title = key.replace("_", " ").title() if group_by in {"status", "priority"} else key
            rows = groups[key]
            if _plain():
                click.echo(f"{title} ({len(rows)})")
                for row in rows:
                    click.echo(plain_task(row))
            else:
                heading = Text.assemble((" " + title, f"bold {MINT}"), (f"  {len(rows)} ", MUTED))
                heading.append("─" * max(0, width - heading.cell_len), RULE)
                blocks.append([fit(heading, width), *(task_line(t, width) for t in rows)])
        if blocks:
            for line in zip_longest(*blocks, fillvalue=Text(" " * width)):
                console.print(Text("  ").join(line))
            console.print()
    click.echo(f"{len(tasks)} tasks in {len(groups)} groups")


def _dashboard_grid_settings(config) -> tuple[int, int, list[str]]:
    """Read dashboard grid settings with safe fallbacks."""
    try:
        columns = int(config.dashboard_grid_columns)
    except (TypeError, ValueError):
        columns = 2

    try:
        max_items = int(config.dashboard_grid_max_items)
    except (TypeError, ValueError):
        max_items = 5

    configured_sections = getattr(config, "dashboard_grid_sections", None)
    if not isinstance(configured_sections, list):
        configured_sections = []

    section_order = [section for section in configured_sections if section in DASHBOARD_SECTION_TITLES]
    for section in ("pinned", "overdue", "today", "upcoming"):
        if section not in section_order:
            section_order.append(section)

    return max(1, min(columns, 3)), max(1, max_items), section_order


def _plain():
    return click.get_current_context().obj["plain"]


def _tasks(project=None):
    storage = get_storage()
    if project:
        return storage.load_project(validate_project_name(project))[1]
    return storage.get_all_todos()


def _json(value):
    click.echo(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def _print_tasks(tasks, *, as_json=False, total=None):
    if as_json:
        _json([t.to_dict() for t in tasks])
        return
    if not tasks:
        click.echo("No todos found. Try todo add or change the filters.")
        return
    count = str(len(tasks)) if total in (None, len(tasks)) else f"{len(tasks)} of {total}"
    if _plain():
        for task in tasks:
            click.echo(plain_task(task))
        return
    console = get_console()
    width = console.width
    id_width = max(3, max(len(str(t.id)) for t in tasks))
    label = Text.assemble((" TASKS ", f"bold {MINT}"), (count, MUTED))
    if width >= 64:
        label.append("    ○ open   ◐ started   ! blocked   ◆ pinned", MUTED)
    console.print(fit(label, width))
    console.print(Text("─" * width, style=RULE))
    for task in tasks:
        console.print(task_line(task, width, id_width=id_width))
    if total and total > len(tasks):
        click.echo(f"Showing {count}. Use --limit 0 for all.")


@click.command()
@click.option("--json", "as_json", is_flag=True, help="Print counts and open tasks as JSON.")
def dashboard(as_json):
    """See the agenda and completion counts."""
    tasks = _tasks()
    opened = sorted((t for t in tasks if t.is_open()), key=agenda_key)
    n, late, due, done = summary(tasks)
    if as_json:
        _json(dict(open=n, overdue=late, today=due, completed=done, tasks=[t.to_dict() for t in opened]))
        return
    console = get_console()
    width = console.width
    simple = _plain()
    header = not click.get_current_context().obj["no_banner"]
    if header:
        console.print()
        console.print(banner(width, tasks))
        console.print()
    if width < 64 or not header:
        console.print(f"{n} open  {late} late  {due} today  {done} done")
    if not tasks:
        console.print(Text("Start with one task", style="bold"))
        for example in ('todo add "Buy tea due today"', "todo list", "todo tui"):
            console.print(Text("  " + example, style="primary"))
        return
    if not opened:
        console.print("No open tasks. See finished work with todo list --all.")
    if simple:
        for task in opened:
            click.echo(plain_task(task))
        return

    groups: dict[str, list[Todo]] = {}
    for task in opened:
        groups.setdefault(section_for(task), []).append(task)
    columns, limit, order = _dashboard_grid_settings(get_config())
    keys = [key for key in dict.fromkeys(order + ["later", "backlog"]) if key in groups]
    columns = min(columns, max(1, width // 55), max(1, len(keys)))
    col_width = (width - (columns - 1) * 2) // columns
    slots = max(1, (len(keys) + columns - 1) // columns)
    limit = min(limit, max(1, (console.height - (9 if header else 4)) // slots - 1))
    for i in range(0, len(keys), columns):
        blocks = []
        for key in keys[i : i + columns]:
            rows = groups[key]
            title, color = DASHBOARD_SECTION_TITLES[key]
            label = Text.assemble((" " + title + " ", f"bold {color}"), (str(len(rows)), MUTED))
            if len(rows) > limit:
                label.append(f"  +{len(rows) - limit} more", MUTED)
            label.append(" " + "─" * max(0, col_width - label.cell_len - 1), RULE)
            blocks.append([fit(label, col_width), *(task_line(t, col_width) for t in rows[:limit])])
        for line in zip_longest(*blocks, fillvalue=Text(" " * col_width)):
            console.print(Text("  ").join(line))
    console.print()
    actions = [
        ("todo tui", "interactive"),
        ("todo add", "capture"),
        ("todo list", "open tasks"),
        ("todo --help", "help"),
    ]
    hint = Text(" ")
    for cmd, desc in actions:
        if hint.cell_len + len(cmd) + len(desc) + 2 > width:
            break
        hint.append(cmd, f"bold {MINT}")
        hint.append(" " + desc + "    ", MUTED)
    console.print(fit(hint, width))


@click.command("list")
@click.option("--project", "-p", shell_complete=_complete_projects, help="Filter by project.")
@click.option(
    "--status", type=click.Choice([s.value for s in TodoStatus]), help="Select a status, including closed tasks."
)
@click.option("--priority", "--filter-priority", type=click.Choice([p.value for p in Priority]))
@click.option("--tag", "-t", shell_complete=_complete_tags, help="Match a tag or context.")
@click.option("--all", "include_all", "-a", is_flag=True, help="Include completed, cancelled and archived tasks.")
@click.option("--overdue", is_flag=True, help="Show late tasks.")
@click.option("--today", "due_today", is_flag=True, help="Show tasks due today.")
@click.option("--pinned", is_flag=True)
@click.option(
    "--limit", "-l", type=click.IntRange(min=0), default=50, show_default=True, help="Total rows. Zero shows all."
)
@click.option("--priority-sort", is_flag=True, help="Sort by priority.")
@click.option(
    "--sort", "sort_by", type=click.Choice(SORT_FIELDS), help="Default order is pins, due date, priority, ID."
)
@click.option("--reverse", "-r", is_flag=True)
@click.option("--json", "as_json", is_flag=True, help="Return the filtered rows as JSON.")
def list_todos(
    project,
    status,
    priority,
    tag,
    include_all,
    overdue,
    due_today,
    pinned,
    limit,
    priority_sort,
    sort_by,
    reverse,
    as_json,
):
    """List open tasks across projects."""
    if overdue and due_today:
        raise click.UsageError("Choose either --today or --overdue.")
    try:
        rows = [
            t
            for t in _tasks(project)
            if (include_all or (not t.archived and (status or t.is_open())))
            and (not status or t.status.value == status)
            and (not priority or t.priority.value == priority)
            and (not tag or tag in t.tags or tag in t.context)
            and (not overdue or t.is_overdue())
            and (not due_today or due_key(t) == date.today())
            and (not pinned or t.pinned)
        ]
        ordered = _sort_todos(rows, sort_by or ("priority" if priority_sort else "agenda"), reverse)
        _print_tasks(ordered[: limit or None], as_json=as_json, total=len(rows))
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not list tasks")


@click.command()
@click.option("--json", "as_json", is_flag=True)
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.pass_context
def today(ctx, as_json, project):
    """List open tasks due today."""
    ctx.invoke(list_todos, project=project, due_today=True, limit=0, as_json=as_json)


@click.command()
@click.argument("todo_id", required=False, type=click.IntRange(min=1))
@click.option("--list", "view", type=click.Choice(LISTS), help="Choose a list. Defaults to today.")
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--limit", "-l", type=click.IntRange(min=0), default=3, show_default=True, help="Zero shows all.")
@click.option("--json", "as_json", is_flag=True, help="Return the count and selected tasks without notes.")
def brief(todo_id, view, project, limit, as_json):
    """Check one task or see the first few tasks in a list."""
    from ..application.task_reports import remaining
    from ..application.task_views import ALL_VIEWS, LIST_KEYS, build_views

    if todo_id is not None:
        if view is not None:
            raise click.UsageError("Choose a task number or a list.")
        _, _, task = _find_todo(get_storage(), todo_id, project)
        items = [task]
        count = 1
        heading = "Task status"
    else:
        view = view or "today"
        key = LIST_KEYS[view]
        matches = build_views(_tasks(project))[key]
        count = len(matches)
        items = sorted(matches, key=agenda_key)[: limit or None]
        heading = ALL_VIEWS[key]
    if as_json:
        # Deliberately project an allowlist. Notes, URLs, account metadata
        # and custom fields do not belong in a notification or a shell bar.
        rows = [{
            "id": task.id, "title": task.text, "project": task.project,
            "status": "archived" if task.archived else task.status.value,
            "done": task.completed, "priority": task.priority.value, "pinned": task.pinned,
            "due_day": task.due_date.date().isoformat() if task.due_date else None,
            "due_time": read_schedule(task)[0], "minutes_left": remaining(task),
        } for task in items]
        _json({"list": view, "count": count, "tasks": rows})
        return
    console = get_console()
    console.print(Text.assemble((heading, f"bold {MINT}"), (f"  {count}", MUTED)))
    for task in items:
        status = "archived" if task.archived else task.status.value.replace("_", " ")
        line = Text.assemble((f"#{task.id}  ", SKY), (task.text, "bold"))
        fields = [status, task.project, task.priority.value + " priority"]
        if task.due_date:
            deadline = " ".join(filter(None, (task.due_date.date().isoformat(), read_schedule(task)[0])))
            fields.append(deadline)
        if task.pinned:
            fields.append("pinned")
        line.append("  " + " · ".join(fields), MUTED)
        console.print(line)
    if count > len(items):
        console.print(Text(f"  + {count - len(items)} more", MUTED))


@click.command()
@click.argument("todo_id", type=int)
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--json", "as_json", is_flag=True)
def show(todo_id, project, as_json):
    """Read a task in full, including its notes."""
    _, _, task = _find_todo(get_storage(), todo_id, project)
    if as_json:
        _json(task.to_dict())
        return
    console = get_console()
    console.print(Text(f"{task.id}  {task.text}", "bold"))
    for key, value in task.to_dict().items():
        if key not in {"text", "id"} and value not in (None, "", [], {}, False):
            if isinstance(value, list):
                value = ", ".join(map(str, value))
            console.print(Text.assemble((key.replace("_", " ").capitalize().ljust(16), "primary"), str(value)))


def _set_blocked(todo_id: int, project: str | None, blocked: bool) -> None:
    storage = get_storage()
    obj, rows, task = _find_todo(storage, todo_id, project)
    before = _snapshot_todo(task)
    label = "blocked" if blocked else "unblocked"
    if not task.set_blocked(blocked):
        click.echo(f"Task {task.id} is already {label}.")
        return
    storage.save_project(obj, rows)
    _record_operation(OperationRecord.create("edit", todo_id=task.id, before=before, after=task))
    click.echo(f"Task {task.id} {label}.")


@click.command()
@click.argument("todo_id", type=click.IntRange(min=1))
@click.option("--project", "-p", shell_complete=_complete_projects)
@writes_tasks
def block(todo_id, project):
    """Mark an open task blocked without changing its dependencies."""
    _set_blocked(todo_id, project, True)


@click.command()
@click.argument("todo_id", type=click.IntRange(min=1))
@click.option("--project", "-p", shell_complete=_complete_projects)
@writes_tasks
def unblock(todo_id, project):
    """Move a blocked task to pending. Prerequisites stay untouched."""
    _set_blocked(todo_id, project, False)


@click.command()
@click.argument("todo_id", type=int)
@click.option("--project", "-p", shell_complete=_complete_projects)
@writes_tasks
def reopen(todo_id, project):
    """Reopen a completed or cancelled task."""
    storage = get_storage()
    obj, rows, task = _find_todo(storage, todo_id, project)
    if task.is_open():
        click.echo(f"Task {task.id} is already open.")
        return
    before = _snapshot_todo(task)
    task.archived = False
    task.reopen()
    storage.save_project(obj, rows)
    _record_operation(OperationRecord.create("edit", todo_id=task.id, before=before, after=task))
    click.echo(f"Reopened task {task.id}: {task.text}")


@click.command()
@click.argument("todo_id", type=int)
@click.option(
    "--project", "-p", shell_complete=_complete_projects, help="Project name (if not specified, searches all projects)"
)
@writes_tasks
def done(todo_id, project):
    """Mark a todo as completed."""
    _complete_todo(todo_id, project)


def _complete_todo(todo_id, project):
    """Mark a todo as completed."""
    try:
        storage = get_storage()
        found_project, found_todos, found_todo = _find_todo(storage, todo_id, project)
        if found_todo.completed:
            click.echo(f"Task {todo_id} is already completed.")
            return
        before = _snapshot_todo(found_todo)
        found_todo.complete()
        save_changes(storage, {found_project.name: (found_project, found_todos)}, [
            OperationRecord.create("done", todo_id=found_todo.id, before=before, after=found_todo)
        ])
        get_console().print(f"[green]Completed task {todo_id}: {escape(found_todo.text)}[/green]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not complete task")


@click.command("complete", hidden=True)
@click.argument("todo_id", type=int)
@click.option(
    "--project", "-p", shell_complete=_complete_projects, help="Project name (if not specified, searches all projects)"
)
@writes_tasks
def complete_alias(todo_id, project):
    """Alias for done."""
    _complete_todo(todo_id, project)


@click.command()
@click.argument("todo_id", type=int)
@click.argument("title", nargs=-1)
@click.option("--from-project", shell_complete=_complete_projects, help="Project to search (defaults to all projects)")
@click.option("--text", help="Replace the task text")
@click.option("--priority", type=click.Choice(["critical", "high", "medium", "low"]), help="Set task priority")
@click.option("--status", type=click.Choice(["pending", "in_progress", "blocked"]), help="Set an open task's status.")
@click.option("--due", help="Set due date, or use 'none' to clear it")
@click.option(
    "--project", "-p", "target_project", shell_complete=_complete_projects, help="Move task to another project"
)
@_schedule_options
@writes_tasks
def edit(todo_id, title, from_project, text, priority, status, due, target_project, time, remind):
    """Change the title, status, due date, priority or project."""
    if title and text is not None:
        raise click.UsageError("Give a title or --text, not both.")
    if title:
        text = " ".join(title)
    try:
        if not any(value is not None for value in (text, priority, status, due, target_project, time, remind)):
            raise ValidationError(
                "No edits specified.",
                suggestion="Use --text, --priority, --due, or --project. Try --status for open tasks or --at and --remind for alerts.",
            )

        storage = get_storage()
        project_obj, todos, todo = _find_todo(storage, todo_id, from_project)
        original_project = project_obj.name
        before = _snapshot_todo(todo)

        if status is not None:
            if not todo.is_open():
                raise ValidationError("Choose an open task. Use todo reopen for a completed task.")
            todo.status = TodoStatus(status)
        if text is not None:
            todo.text = validate_task_text(text)
        if priority is not None:
            todo.priority = Priority(priority)
        _schedule(todo, due, time, remind)

        target_project = validate_project_name(target_project)
        if target_project and target_project != original_project:
            target_project_obj, target_todos = storage.load_project(target_project)
            if any(other.id == todo.id for other in target_todos):
                raise ValidationError(f"Task {todo.id} already exists in {target_project}.")
            if todo.parent_id or todo.children:
                raise ValidationError("Move the parent and its subtasks together with todo bulk project.")
            todos.remove(todo)
            todo.project = target_project
            todo.modified = now_utc()
            target_todos.append(todo)
            storage.save_project(target_project_obj, target_todos)
            storage.save_project(project_obj, todos)
        else:
            todo.modified = now_utc()
            storage.save_project(project_obj, todos)

        _record_operation(
            OperationRecord.create(
                "edit",
                todo_id=todo.id,
                before=before,
                after=todo,
                before_project=original_project,
                after_project=todo.project,
            )
        )
        get_console().print(f"[green]Updated task {todo_id}: {escape(todo.text)}[/green]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not edit task")


@click.command()
@click.argument("todo_id", type=int)
@click.option(
    "--project", "-p", shell_complete=_complete_projects, help="Project name (if not specified, searches all projects)"
)
@click.option("--yes", "-y", is_flag=True, help="Delete without confirmation")
@writes_tasks
def delete(todo_id, project, yes):
    """Delete a todo after confirmation."""
    try:
        storage = get_storage()
        project_obj, todos, todo = _find_todo(storage, todo_id, project)
        before = _snapshot_todo(todo)

        validate_removal(todo)
        if todo.children:
            raise ValidationError("Delete the subtasks first or include them with todo bulk delete.")
        if not yes:
            get_console().print(f"[warning]Will delete task {todo.id}: {escape(todo.text)}[/warning]")
            if not click.confirm("Delete this task?"):
                get_console().print("[muted]Deletion cancelled.[/muted]")
                return

        storage.backup_project(project_obj.name)
        todos.remove(todo)
        storage.save_project(project_obj, todos)
        _record_operation(
            OperationRecord.create(
                "delete",
                todo_id=todo.id,
                before=before,
                before_project=project_obj.name,
            )
        )
        get_console().print(f"[green]Deleted task {todo_id}: {escape(todo.text)}[/green]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not delete task")


@click.command()
@writes_tasks
def undo():
    """Undo the last reversible task change."""
    try:
        record = get_operation_history().undo_last(get_storage())
        action = {
            "add": "Removed added task",
            "done": "Reopened completed task",
            "edit": "Restored edited task",
            "delete": "Restored deleted task",
        }.get(record.operation, f"Undid {record.operation}")
        if record.changes:
            click.echo(f"Restored {len(record.changes)} changes.")
        else:
            get_console().print(f"[green]{action} {record.todo_id}[/green]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not undo")


@click.command()
@click.argument("todo_id", type=int)
@click.option("--project", "-p", shell_complete=_complete_projects, help="Project name")
@click.option("--on/--off", "desired", default=None, help="Set the pin explicitly. By default, toggle it.")
@writes_tasks
def pin(todo_id, project, desired):
    """Pin/unpin a todo."""
    try:
        storage = get_storage()
        found_project, found_todos, found_todo = _find_todo(storage, todo_id, project)
        if desired is not None and found_todo.pinned == desired:
            click.echo(f"Task {todo_id} is already {'pinned' if desired else 'unpinned'}.")
            return
        before = _snapshot_todo(found_todo)
        if found_todo.pinned:
            found_todo.unpin()
            action = "Unpinned"
        else:
            found_todo.pin()
            action = "Pinned"

        storage.save_project(found_project, found_todos)
        _record_operation(OperationRecord.create("edit", todo_id=todo_id, before=before, after=found_todo))
        get_console().print(f"[green]{action} task {todo_id}: {escape(found_todo.text)}[/green]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not update task")


@click.command()
@click.argument("query", nargs=-1, required=True, shell_complete=_complete_saved_query_refs)
@click.option("--json", "as_json", is_flag=True)
@click.option("--project", "-p", shell_complete=_complete_projects, help="Limit search to specific project")
@click.option("--save", "save_name", help="Save this query with a name")
@click.option(
    "--sort", "sort_by", type=click.Choice(SORT_FIELDS), help="Sort results by field (priority, due, created, etc.)"
)
@click.option("--limit", "-l", type=click.IntRange(min=0), help="Limit number of results")
@click.option("--reverse", "-r", is_flag=True, help="Reverse sort order")
def search(query, project, save_name, sort_by, limit, reverse, as_json):
    """Search todos with advanced query syntax.

    \b
    Examples:
      todo search "priority:high status:pending"
      todo search "tag:urgent OR tag:important"
      todo search "due:this-week assignee:me"
      todo search "is:overdue NOT project:personal"
      todo search "effort:quick,small energy:low"
    """
    query = " ".join(query)
    engine = _get_query_engine()
    try:
        results = engine.search(_tasks(project), query)
        if save_name:
            with get_storage().transaction():
                _get_query_engine().save_query(save_name, query)
            click.echo(f"Saved query as '{save_name}'", err=as_json)
        if sort_by:
            results = _sort_todos(results, sort_by, reverse)
        elif reverse:
            results.reverse()
        _print_tasks(results[: limit or None], as_json=as_json, total=len(results))
    except ValueError as exc:
        raise click.ClickException(f"Search error: {exc}") from exc


def _sort_todos(todos, sort_field, reverse=False):
    """Sort todos by specified field"""
    sort_keys = {
        "agenda": agenda_key,
        "manual": manual_key,
        "priority": lambda t: (
            {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(t.priority.value if t.priority else "medium", 2),
            t.id,
        ),
        "due": lambda t: ((ensure_aware(t.due_date) if t.due_date else max_utc()), t.id),
        "created": lambda t: (t.created, t.id),
        "project": lambda t: (t.project or "", t.id),
        "status": lambda t: (t.status.value if t.status else "pending", t.id),
        "text": lambda t: (t.text.lower(), t.id),
        "id": lambda t: t.id,
    }

    if sort_field not in sort_keys:
        return todos

    return sorted(todos, key=sort_keys[sort_field], reverse=reverse)


@click.command()
@click.option("--context", "-c", shell_complete=_complete_contexts, help="Current context (e.g., work, home, focus)")
@click.option(
    "--energy", "-e", type=click.Choice(["high", "medium", "low"]), default="medium", help="Current energy level"
)
@click.option("--time", "-t", type=click.IntRange(min=1), help="Available time in minutes")
@click.option("--limit", "-l", type=click.IntRange(min=1), default=5, help="Number of recommendations")
@click.option("--explain", is_flag=True, help="Show detailed explanations for recommendations")
@click.option("--json", "as_json", is_flag=True, help="Include scores and reasons in JSON.")
def recommend(context, energy, time, limit, explain, as_json):
    """Rank actionable tasks by urgency, effort and context."""
    recommendations = _get_recommend_engine().get_recommendations(
        _tasks(), current_context=context, current_energy=energy, available_time=time, limit=limit
    )
    if as_json:
        _json(
            [
                dict(task=rec.todo.to_dict(), score=rec.score, reasons=rec.reasons, category=rec.category)
                for rec in recommendations
            ]
        )
        return
    if not recommendations:
        click.echo("No active tasks to recommend.")
        return
    console = get_console()
    if not _plain():
        console.print(Text.assemble((" RECOMMENDED ", f"bold {MINT}"), (str(len(recommendations)), MUTED)))
    for rec in recommendations:
        if _plain():
            click.echo(plain_task(rec.todo))
        else:
            console.print(task_line(rec.todo, console.width))
        if explain:
            reasons = ", ".join(rec.reasons) or "base priority"
            detail = f"  Score {rec.score:g}  /  {reasons}"
            if _plain():
                click.echo(detail)
            else:
                console.print(Text(detail, MUTED))


@click.command()
@click.option("--list", "list_queries", is_flag=True, help="List all saved queries")
@click.option("--delete", "delete_name", shell_complete=_complete_saved_query_names, help="Delete a saved query")
def queries(list_queries, delete_name):
    """Manage saved search queries."""
    if list_queries and delete_name:
        raise click.UsageError("Choose --list or --delete.")
    if delete_name:
        with get_storage().transaction():
            if not _get_query_engine().delete_query(delete_name):
                raise click.ClickException(f"Saved query '{delete_name}' not found.")
        click.echo(f"Deleted saved query '{delete_name}'.")
        return
    saved = _get_query_engine().list_saved_queries()
    if not saved:
        click.echo("No saved queries. Try todo search 'is:open' --save open.")
    for name, query in saved.items():
        click.echo(f"@{name}  {query}")


@click.command()
@click.argument("action", type=click.Choice(["complete", "pin", "unpin", "priority", "project", "delete"]))
@click.argument("ids", nargs=-1, type=int, required=True)
@click.option(
    "--priority", type=click.Choice(["critical", "high", "medium", "low"]), help="Priority for priority action"
)
@click.option(
    "--project", "-p", "target_project", shell_complete=_complete_projects, help="Target project for project action"
)
@click.option("--confirm", is_flag=True, help="Skip confirmation prompts")
@writes_tasks
def bulk(action, ids, priority, target_project, confirm):
    """Perform bulk operations on multiple todos.

    \b
    Examples:
      todo bulk complete 1 2 3       # Mark todos 1, 2, 3 as complete
      todo bulk pin 5 7 9            # Pin todos 5, 7, 9
      todo bulk priority 1 2 --priority high  # Set priority to high
      todo bulk project 4 5 --project work    # Move to work project
      todo bulk delete 8 9 10 --confirm       # Delete without prompts
    """
    try:
        storage = get_storage()
        config = get_config()

        ids = tuple(validate_todo_id(todo_id) for todo_id in ids)
        target_project = validate_project_name(target_project)

        if not ids:
            raise ValidationError("No todo IDs specified.")

        if action == "priority" and not priority:
            raise ValidationError("--priority option required for priority action.")

        if action == "project" and not target_project:
            raise ValidationError("--project option required for project action.")

        all_projects = storage.list_projects() or [config.default_project]
        found_todos = []
        project_map = {}  # todo_id -> (project, todos_list)
        projects_to_save = {}  # project name -> (project, todos_list)

        for proj_name in all_projects:
            proj, todos = storage.load_project(proj_name)
            for todo in todos:
                if todo.id in ids:
                    if todo.id in project_map:
                        raise ValidationError(f"Task {todo.id} occurs in multiple projects or rows.")
                    found_todos.append(todo)
                    project_map[todo.id] = (proj, todos)

        if not found_todos:
            raise TaskNotFoundError(ids[0])

        missing_ids = set(ids) - {t.id for t in found_todos}
        if missing_ids:
            raise ValidationError(f"Todo IDs not found: {sorted(missing_ids)}")
        if action in {"project", "delete"}:
            for todo in found_todos:
                if action == "delete":
                    validate_removal(todo, set(ids))
                linked = set(todo.children)
                if todo.parent_id and action == "project":
                    linked.add(todo.parent_id)
                if linked.difference(ids):
                    raise ValidationError(f"Include related tasks {sorted(linked.difference(ids))} in the operation.")

        get_console().print(f"\n[primary]Found {len(found_todos)} todos to {action}:[/primary]")
        for todo in found_todos:
            get_console().print(f"  {format_todo_for_display(todo)}")

        if not confirm:
            action_descriptions = {
                "complete": "mark as complete",
                "pin": "pin",
                "unpin": "unpin",
                "priority": f"set priority to {priority}",
                "project": f"move to project {target_project}",
                "delete": "DELETE permanently",
            }
            description = action_descriptions.get(action, action)

            if not click.confirm(f"\nProceed to {description} {len(found_todos)} todos?"):
                get_console().print("[muted]Operation cancelled.[/muted]")
                return

        changes = []
        if action == "project":
            target_proj, target_todos = storage.load_project(target_project)

        for todo in found_todos:
            proj, todos_list = project_map[todo.id]
            before = _snapshot_todo(todo)
            if action == "complete" and not todo.completed:
                todo.complete()
            elif action == "pin" and not todo.pinned:
                todo.pin()
            elif action == "unpin" and todo.pinned:
                todo.unpin()
            elif action == "priority" and todo.priority.value != priority:
                todo.priority = Priority(priority)
            elif action == "project" and todo.project != target_project:
                todos_list.remove(todo)
                todo.project = target_project
                target_todos.append(todo)
                projects_to_save[target_proj.name] = (target_proj, target_todos)
            elif action == "delete":
                if proj.name not in projects_to_save:
                    storage.backup_project(proj.name)
                todos_list.remove(todo)
            else:
                continue
            todo.modified = now_utc()
            projects_to_save[proj.name] = (proj, todos_list)
            changes.append(
                OperationRecord.create(
                    "delete" if action == "delete" else "edit",
                    todo_id=todo.id,
                    before=before,
                    after=None if action == "delete" else todo,
                )
            )

        success_count = len(changes)
        save_changes(storage, projects_to_save, changes)

        if success_count > 0:
            action_past_tense = {
                "complete": "completed",
                "pin": "pinned",
                "unpin": "unpinned",
                "priority": f"set to {priority} priority",
                "project": f"moved to {target_project}",
                "delete": "deleted",
            }
            past_tense = action_past_tense.get(action, f"{action}d")
            get_console().print(f"\n[success]Successfully {past_tense} {success_count} todos[/success]")
        else:
            get_console().print("\n[warning]No todos were modified[/warning]")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix=f"could not {action} tasks")


@click.command()
def projects():
    """List all projects."""
    try:
        storage = get_storage()
        project_names = storage.list_projects()

        if not project_names:
            get_console().print("[yellow]No projects found.[/yellow]")
            return

        get_console().print("[bold]Projects:[/bold]")
        for name in sorted(project_names):
            proj, todos = storage.load_project(name)
            if proj:
                total = len(todos)
                completed = sum(1 for t in todos if t.completed)
                get_console().print(f"  {name} ({completed}/{total} completed)")
    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="could not list projects")


# Create main function that invokes dashboard by default
@click.group(
    cls=CategorizedGroup, invoke_without_command=True, context_settings={"help_option_names": ["-h", "--help"]}
)
@click.version_option(__version__, prog_name="todo")
@click.option("--plain", is_flag=True, help="Simple text for screen readers, pipes and logs.")
@click.option("--no-color", is_flag=True, help="Disable terminal colors.")
@click.option("--config", type=click.Path(), help="Path to config file")
@click.option("--verbose", "-v", is_flag=True, help="Verbose output")
@click.option("--debug", is_flag=True, help="Show stack traces for expected errors")
@click.option("--no-banner", is_flag=True, help="Skip the startup banner")
@click.pass_context
def main(ctx, config, verbose, debug, no_banner, plain, no_color):
    """Local tasks in Markdown. Run todo tui for keyboard controls."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["debug"] = debug
    ctx.obj["no_banner"] = no_banner

    if ctx.invoked_subcommand in {"completion", "open", "help"}:
        return

    from pathlib import Path

    try:
        settings = load_config(Path(config) if config else None)
    except Exception as exc:
        exit_with_error(ValidationError(f"Configuration error: {exc}"), console=Console(stderr=True))
    if ctx.info_name == "todo-zen":
        settings.task_zen = True
    check_workspace_path(Path(settings.data_dir))
    ctx.obj["plain"] = plain or settings.table_style in {"ascii", "simple"} or os.getenv("TERM") == "dumb"
    ctx.obj["no_banner"] = no_banner or ctx.obj["plain"] or settings.theme_compact
    ctx.meta["no_color"] = no_color or ctx.obj["plain"]
    if verbose:
        click.echo(f"Data directory: {settings.data_dir}", err=True)
    if ctx.invoked_subcommand is None:
        ctx.invoke(dashboard)


@main.command("help")
@click.argument("commands", nargs=-1)
@click.pass_context
def command_help(ctx, commands):
    """Show help for a command or subcommand."""
    current = ctx.find_root()
    for name in commands:
        group = current.command
        cmd = group.get_command(current, name) if isinstance(group, click.Group) else None
        if cmd is None:
            raise click.UsageError(f"No such command '{name}'.")
        current = click.Context(cmd, parent=current, info_name=name)
    click.echo(current.get_help())


@main.command("tui")
def tui():
    """Open the full-screen interactive dashboard."""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise click.ClickException("An interactive terminal is required. Use todo list or todo list --json in a pipe.")
    monochrome = click.get_current_context().meta.get("no_color") or get_config().no_color
    previous = os.environ.get("NO_COLOR")
    try:
        if monochrome:
            os.environ["NO_COLOR"] = "1"
        from ..tui import TodoDashboardApp

        TodoDashboardApp(zen=click.get_current_context().find_root().info_name == "todo-zen").run()
    finally:
        if monochrome:
            if previous is None:
                os.environ.pop("NO_COLOR", None)
            else:
                os.environ["NO_COLOR"] = previous


# Add all commands to the main group
@main.command("batch")
@click.argument("text", required=False)
@click.option("--steps", is_flag=True, help="Create a parent with steps instead of unrelated tasks.")
@click.option("--lines", is_flag=True, help="Keep one line per task without splitting sentences.")
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--apply", "save", is_flag=True, help="Save the whole batch. Default is a preview.")
@click.option("--json", "as_json", is_flag=True)
def batch(text, steps, lines, project, save, as_json):
    """Preview a paragraph or read lines from a pipe. Add --apply to save."""
    from ..application import capture
    from ..application.task_tools import workspace

    if text is None:
        if sys.stdin.isatty():
            raise click.UsageError("Enter a passage or pipe one task per line.")
        text = sys.stdin.read(64001)
    if len(text) > 64000:
        raise ValidationError("Use at most 64,000 characters.")
    items = [line.strip() for line in text.splitlines() if line.strip()] if lines else capture.split(text, steps=steps)
    with workspace(get_config()) as data:
        rows = capture.prepare(data, items, steps=steps, project=project)
        summary = capture.preview(rows)
        if save:
            data.save()
    if as_json:
        _json({"rows": summary, "saved": len(rows) if save else 0})
        return
    for row in rows:
        indent = "    " if row.parent_id else ""
        due = row.due_date.date().isoformat() if row.due_date else ""
        click.echo(f"{indent}{row.text}  #{row.project}  {due} {schedule_label(row)}".rstrip())
    click.echo(f"Saved {len(rows)} tasks. Use undo to reverse." if save else "Preview only. Add --apply to save.")


@main.command("repeat")
@click.argument("task_id", type=click.IntRange(min=1))
@click.argument("rule", type=click.Choice([*RULES, "off"]))
@click.option("--project", "-p", shell_complete=_complete_projects, help="Project name.")
def repeat_task(task_id, rule, project):
    """Repeat a task on completion, or turn off the repeat."""
    set_rule(get_storage(), task_id, project, rule)
    click.echo(f"Task {task_id} repeat set to {rule}.")


@main.command("reschedule")
@click.argument("task_id", type=click.IntRange(min=1), required=False)
@click.option("--overdue", is_flag=True, help="Plan every overdue task including elapsed times today.")
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--start", type=click.DateTime(formats=["%Y-%m-%d"]), help="Earliest day, in YYYY-MM-DD.")
@click.option("--fixed", is_flag=True, help="Use the chosen day even if it is crowded.")
@click.option("--weekdays", is_flag=True, help="Keep automatic suggestions to Monday–Friday.")
@click.option("--tasks", default=5, type=click.IntRange(1, 50), show_default=True)
@click.option("--minutes", default=240, type=click.IntRange(15, 1440), show_default=True)
@click.option("--apply", "save", is_flag=True, help="Save all changes in one undoable operation.")
@click.option("--json", "as_json", is_flag=True)
def reschedule(task_id, overdue, project, start, fixed, weekdays, tasks, minutes, save, as_json):
    """Preview a lighter day for ID or --overdue. Add --apply to save."""
    from ..application.planner import Capacity, apply, plan

    storage = get_storage()
    report = plan(storage.get_all_todos(), task_id=task_id, overdue=overdue, project=project,
                  start=start.date() if start else None, fixed=fixed, capacity=Capacity(tasks, minutes, weekdays))
    saved = apply(storage, report) if save and report.moves else 0
    if as_json:
        _json({**report.preview(), "saved": saved})
        return
    if not report.moves:
        click.echo("No overdue tasks in this selection.")
        return
    for move in report.moves:
        book = report.loads[move.target]
        description = str(move.task.due_date.date()) if move.task.due_date else "Undated"
        clock = read_schedule(move.task)[0] or ""
        click.echo(f"#{move.task.id}  {move.task.text}  {description} → {move.target} {clock}"
                   f"  ·  {book.count} tasks, {book.minutes} min")
        for note in move.warnings:
            click.echo(f"    {note}")
    click.echo(f"Saved {saved} changes. Use undo to reverse." if save else "Preview only. Add --apply to save.")


@main.command("fits")
@click.argument("minutes", type=click.IntRange(min=5, max=180), default=30)
@click.option("--energy", "-e", type=click.Choice(["any", "low", "medium", "high"]), default="any")
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--json", "as_json", is_flag=True)
def fits(minutes, energy, project, as_json):
    """Find up to four available tasks within a time and energy budget."""
    from ..application.task_reports import remaining, what_fits

    options = what_fits(_tasks(), minutes, energy, project=validate_project_name(project) if project else None)
    if as_json:
        _json([dict(task.to_dict(), minutes_left=remaining(task)) for task in options])
        return
    if not options:
        click.echo("Nothing fits right now. Try more time or a different energy level.")
    for row in options:
        left = remaining(row)
        label = "No estimate" if left is None else f"{left} min left"
        click.echo(f"{row.id}  {label}  {row.text}  #{row.project}")


@main.command("week")
@click.option("--project", "-p", shell_complete=_complete_projects, help="Filter by project")
@click.option("--json", "as_json", is_flag=True)
def week(project, as_json):
    """Show seven days of open work, remaining minutes and blocked tasks."""
    from ..application.task_reports import week_ahead

    workspace = _tasks()
    scope = validate_project_name(project) if project else None
    days = week_ahead([t for t in workspace if scope is None or t.project == scope], date.today(), workspace=workspace)
    if as_json:
        _json(days)
        return
    click.echo("Week ahead")
    for row in days:
        click.echo(f"{row['day']}  {row['open']:3} open  {row['minutes']:4} min remaining  "
                   f"{row['blocked']:3} blocked  {row['unestimated']:3} without estimates")


@main.command("info")
@click.option("--version", is_flag=True, help="Print the version only.")
@click.pass_context
def info(ctx, version):
    """Show profile paths and project count."""
    click.echo(f"Todo CLI version {__version__}")
    if version:
        return
    config = get_config()
    from pathlib import Path

    selected = ctx.find_root().params.get("config")
    path = Path(selected).expanduser().resolve() if selected else Path.home() / ".todo" / "config.yaml"
    click.echo(f"Data directory: {config.data_dir}")
    click.echo(f"Configuration: {path}")
    click.echo(f"Projects: {len(get_storage().list_projects())}")


main.add_command(add)
main.add_command(quick)
main.add_command(open_app)
main.add_command(board)
main.add_command(dashboard)
main.add_command(list_todos)
main.add_command(brief)
main.add_command(show)
main.add_command(today)
main.add_command(reopen)
main.add_command(block)
main.add_command(unblock)
main.add_command(search)
main.add_command(recommend)
main.add_command(queries)
main.add_command(bulk)


def __getattr__(name):
    if name == "recurring_manager":
        return _manager()
    raise AttributeError(name)


main.add_command(recurring)
for _legacy_recurring_command in (
    list_recurring,
    generate_recurring,
    pause_recurring,
    resume_recurring,
    delete_recurring,
):
    _legacy_recurring_command.hidden = True
    main.add_command(_legacy_recurring_command)
main.add_command(done)
main.add_command(complete_alias)
main.add_command(edit)
main.add_command(delete)
main.add_command(undo)
main.add_command(pin)
main.add_command(projects)

main.add_command(create_completion_group(main))
for name, (_, _, description) in LAZY_COMMANDS.items():
    main.add_command(click.Command(name, help=description))


def _display_flag(ctx, param, value):
    if value and not ctx.resilient_parsing:
        ctx.meta["no_color"] = True
        if param.name == "plain":
            ctx.obj.update(plain=True, no_banner=True)


# Register local display options so Click still handles -- and literal option values.
for _command in (list_todos, today, show, search, dashboard, board, recommend, projects):
    for _flag, _description in (("--plain", "Print simple text."), ("--no-color", "Disable color.")):
        _command.params.append(
            click.Option([_flag], is_flag=True, callback=_display_flag, expose_value=False, help=_description)
        )


if __name__ == "__main__":
    main()
