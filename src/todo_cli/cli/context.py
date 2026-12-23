"""Named contexts, persisted per configuration profile."""

from collections import Counter

import click

from ..application.task_set import edit_label
from ..config import get_config, save_config
from ..domain import TodoStatus
from ..presentation import agenda_key
from ..storage import Storage
from ..validation import validate_name_token
from .tasks import _complete_contexts, _complete_projects, _print_tasks, _tasks


def _name(value):
    return validate_name_token(value.removeprefix("ctx:").removeprefix("@"), field_name="context")


@click.group(name="ctx")
def context():
    """Choose a context or edit a task's contexts."""


@context.command(name="list")
@click.option("--show-counts", is_flag=True, help="Show the number of tasks in each context")
def list_contexts(show_counts):
    """List contexts. A star marks the active one."""
    tasks = _tasks()
    counts = Counter(name for task in tasks for name in set(task.context))
    current = get_config().current_context
    common = sum(not t.context for t in tasks)
    names = (set(counts) | {current} | set(get_config().custom_contexts)) - {"all"}
    for name in ["all", *sorted(names)]:
        count = len(tasks) if name == "all" else counts[name] + common
        click.echo(f"{'*' if name == current else ' '} {name}" + (f"  {count}" if show_counts else ""))


@context.command(name="set")
@click.argument("context_name", shell_complete=_complete_contexts)
def set_context(context_name):
    """Set the default for ctx view. Use all to clear it."""
    config = get_config()
    config.current_context = _name(context_name)
    save_config(config)
    click.echo(f"Current context: {config.current_context}")


@context.command(name="current")
def show_current_context():
    """Show the saved context for this profile."""
    click.echo(f"Current context: {get_config().current_context}")


def _change(task_id, name, project, add):
    value = _name(name)
    changed = edit_label(Storage(get_config()), task_id, project, "context", value, add)
    click.echo(f"Task {task_id}  ctx:{value}  {'updated' if changed else 'unchanged'}")


@context.command("add")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("context_name", shell_complete=_complete_contexts)
@click.option("--project", "-p", shell_complete=_complete_projects)
def add_context_to_todo(todo_id, context_name, project):
    """Add a context to a task."""
    _change(todo_id, context_name, project, True)


@context.command("remove")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("context_name", shell_complete=_complete_contexts)
@click.option("--project", "-p", shell_complete=_complete_projects)
def remove_context_from_todo(todo_id, context_name, project):
    """Remove a context from a task."""
    _change(todo_id, context_name, project, False)


@context.command(name="view")
@click.argument("context_name", required=False, shell_complete=_complete_contexts)
@click.option("--limit", "-l", type=click.IntRange(min=0), default=20, help="Number to show, 0 for all")
@click.option("--status", type=click.Choice([s.value for s in TodoStatus]))
@click.option("--json", "as_json", is_flag=True)
def view_context(context_name, limit, status, as_json):
    """Show matching tasks and tasks without a context."""
    name = _name(context_name) if context_name else get_config().current_context
    tasks = [
        t
        for t in _tasks()
        if (name == "all" or not t.context or name in t.context) and (not status or t.status.value == status)
    ]
    tasks.sort(key=lambda t: (not t.is_open(), agenda_key(t)))
    if not as_json:
        click.echo(f"Context: {name}")
    _print_tasks(tasks[: limit or None], as_json=as_json, total=len(tasks))


def get_context_commands():
    return context
