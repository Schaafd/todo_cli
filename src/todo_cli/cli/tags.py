"""Tag discovery and reversible task labeling."""

from collections import Counter

import click

from ..application.task_set import TaskSet, edit_label
from ..config import get_config
from ..domain import TodoStatus
from ..presentation import agenda_key
from ..storage import Storage
from ..validation import validate_name_token
from .tasks import _complete_projects, _complete_tags, _print_tasks, _tasks


def _name(value):
    return validate_name_token(value.lstrip("#@"), field_name="tag")


@click.group(name="tag")
def tags():
    """Find tasks by tag and organize their labels."""


@tags.command("list")
@click.option("--show-counts", is_flag=True, help="Include the number of tasks per tag")
@click.option("--sort-by-count", is_flag=True, help="Show the most-used tags first")
def list_tags(show_counts, sort_by_count):
    """List available tags."""
    counts = Counter(tag for task in _tasks() for tag in set(task.tags))
    if not counts:
        click.echo("No tags found.")
    for name in sorted(counts, key=lambda t: (-counts[t] if sort_by_count else 0, t.casefold())):
        click.echo(f"@{name}" + (f"  {counts[name]}" if show_counts else ""))


def _change(task_id, name, project, add):
    value = _name(name)
    changed = edit_label(Storage(get_config()), task_id, project, "tags", value, add)
    click.echo(f"Task {task_id}  @{value}  {'updated' if changed else 'unchanged'}")


@tags.command("add")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("tag_name", shell_complete=_complete_tags)
@click.option("--project", "-p", shell_complete=_complete_projects)
def add_tag(todo_id, tag_name, project):
    """Add a tag to a task."""
    _change(todo_id, tag_name, project, True)


@tags.command("remove")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("tag_name", shell_complete=_complete_tags)
@click.option("--project", "-p", shell_complete=_complete_projects)
def remove_tag(todo_id, tag_name, project):
    """Remove a tag from a task."""
    _change(todo_id, tag_name, project, False)


@tags.command("find")
@click.argument("tag_names", nargs=-1, required=True, shell_complete=_complete_tags)
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--all-tags", is_flag=True, help="Require every tag")
@click.option("--status", type=click.Choice([s.value for s in TodoStatus]))
@click.option("--limit", "-l", type=click.IntRange(min=0), default=50)
@click.option("--json", "as_json", is_flag=True)
def find_by_tags(tag_names, project, all_tags, status, limit, as_json):
    """Find tasks with any of the requested tags."""
    names = {_name(t) for t in tag_names}
    tasks = [
        task
        for task in _tasks(project)
        if (not status or task.status.value == status)
        and (names.issubset(task.tags) if all_tags else names.intersection(task.tags))
    ]
    tasks.sort(key=lambda t: (not t.is_open(), agenda_key(t)))
    _print_tasks(tasks[: limit or None], as_json=as_json, total=len(tasks))


def _rewrite(project, dry_run, old=None, new=None):
    storage = Storage(get_config())
    with storage.transaction():
        tasks = TaskSet(storage)
        for task in tasks.tasks:
            if (project and task.project != project) or (old and old not in task.tags):
                continue
            updated = list(dict.fromkeys(new if tag == old else tag for tag in task.tags))
            if task.tags != updated:
                tasks.editing(task)
                if dry_run:
                    click.echo(f"  {task.id}  #{task.project}  {task.tags} -> {updated}")
                task.tags = updated
        if not dry_run:
            tasks.save()
    click.echo(f"{'Dry run' if dry_run else 'Updated'}: {len(tasks.before)} tasks.")


@tags.command("rename")
@click.argument("old_tag", shell_complete=_complete_tags)
@click.argument("new_tag")
@click.option("--project", "-p", shell_complete=_complete_projects)
@click.option("--dry-run", is_flag=True)
def rename_tag(old_tag, new_tag, project, dry_run):
    """Rename a tag. Combining two labels keeps one copy per task."""
    _rewrite(project, dry_run, _name(old_tag), _name(new_tag))


@tags.command("clean")
@click.option("--unused-only", is_flag=True, help="Report unused tags")
@click.option("--dry-run", is_flag=True)
@click.option("--project", "-p", shell_complete=_complete_projects)
def clean_tags(unused_only, dry_run, project):
    """Remove duplicate tags within tasks."""
    if unused_only:
        click.echo("There are no unused tags. Tags exist only on tasks.")
        return
    _rewrite(project, dry_run)


@tags.command("stats")
@click.option("--project", "-p", shell_complete=_complete_projects)
def tag_stats(project):
    """Show tag coverage and the ten most common tags."""
    tasks = _tasks(project)
    counts = Counter(tag for task in tasks for tag in set(task.tags))
    tagged = sum(bool(task.tags) for task in tasks)
    click.echo(f"{len(counts)} tags  /  {tagged} of {len(tasks)} tasks tagged")
    for name, count in counts.most_common(10):
        click.echo(f"  {count:>5}  @{name}")


def get_tags_commands():
    return tags
