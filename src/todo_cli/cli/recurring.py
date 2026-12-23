"""Recurring task CLI commands."""

from datetime import datetime, timedelta
from functools import wraps
from typing import Callable, ParamSpec

import click
from click.shell_completion import CompletionItem
from rich.console import Console
from rich.markup import escape

from ..access import device_state
from ..config import get_config
from ..core.errors import StorageError
from ..domain import RecurringTaskManager, create_recurring_task_from_text
from ..storage import Storage
from ..theme import get_themed_console
from ..validation import validate_project_name


def _manager() -> RecurringTaskManager:
    ctx = click.get_current_context(silent=True)
    if ctx is None:
        return RecurringTaskManager(str(device_state(get_config())))
    if "recurring" not in ctx.meta:
        ctx.meta["recurring"] = RecurringTaskManager(str(device_state(get_config())))
    return ctx.meta["recurring"]


class RecurringGroup(click.Group):
    """Recurring command group that preserves the old create shorthand."""

    def resolve_command(
        self, ctx: click.Context, args: list[str]
    ) -> tuple[str | None, click.Command | None, list[str]]:
        if args and args[0] not in self.commands:
            args.insert(0, "create")
        return super().resolve_command(ctx, args)


def get_console() -> Console:
    """Get a themed console that reflects current configuration."""
    return get_themed_console()


def get_storage() -> Storage:
    """Get initialized storage instance."""
    return Storage(get_config())


def _completion_items(values: list[str], incomplete: str) -> list[CompletionItem]:
    """Build Click completion items for values matching the incomplete token."""
    matches = []
    lowered = incomplete.lower()
    for value in values:
        completion = str(value)
        if not incomplete or completion.lower().startswith(lowered):
            matches.append(CompletionItem(completion))
    return matches


def _complete_projects(ctx: click.Context, param: click.Parameter, incomplete: str) -> list[CompletionItem]:
    try:
        from .tasks import _completion_config

        config = _completion_config(ctx)
        storage = Storage(config)
        return _completion_items(storage.list_projects() or [config.default_project], incomplete)
    except Exception:
        return []


_P = ParamSpec("_P")


def _locked_change(fn: Callable[_P, None]) -> Callable[_P, None]:
    @wraps(fn)
    def guarded(*args: _P.args, **kwargs: _P.kwargs) -> None:
        with get_storage().transaction():
            return fn(*args, **kwargs)

    return guarded


@_locked_change
def _create_recurring_task(
    task_text: str,
    pattern: str,
    project: str | None,
    max_occurrences: int | None,
    end_date: str | None,
    preview: bool,
) -> None:
    """Create or preview a recurring task."""
    try:
        template, recurrence_pattern = create_recurring_task_from_text(task_text, pattern)

        if project:
            template.project = validate_project_name(project)

        if max_occurrences:
            recurrence_pattern.max_occurrences = max_occurrences

        if end_date:
            try:
                recurrence_pattern.end_date = datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                raise click.BadParameter("Use YYYY-MM-DD.", param_hint="--end-date") from None

        if preview:
            get_console().print("\n[primary]📅 Preview of recurring task:[/primary]")
            get_console().print(f"  [bold]{escape(template.text)}[/bold]")
            get_console().print(f"  Pattern: {pattern}")
            get_console().print(f"  Project: {template.project}")

            get_console().print("\n[primary]Upcoming occurrences:[/primary]")
            current_date = datetime.now()

            for i in range(min(5, max_occurrences or 5)):
                next_occurrence = _manager().calculate_next_occurrence(current_date, recurrence_pattern)
                if not next_occurrence or (
                    recurrence_pattern.end_date and next_occurrence.date() > recurrence_pattern.end_date.date()
                ):
                    if i == 0:
                        raise ValueError("The schedule ends before its first occurrence.")
                    break
                if next_occurrence:
                    get_console().print(f"  {i + 1}. {next_occurrence.strftime('%Y-%m-%d %H:%M')}")
                    current_date = next_occurrence
                else:
                    break

            get_console().print("\n[muted]Use without --preview to create the recurring task[/muted]")
            return

        recurring_task = _manager().create_recurring_task(template, recurrence_pattern)

        get_console().print("\n[success]✅ Created recurring task:[/success]")
        get_console().print(f"  [bold]{escape(template.text)}[/bold]")
        get_console().print(f"  Pattern: {pattern}")
        get_console().print(
            f"  Next due: {recurring_task.next_due.strftime('%Y-%m-%d %H:%M') if recurring_task.next_due else 'Unknown'}"
        )
        get_console().print(f"  ID: {recurring_task.id}")

        if max_occurrences:
            get_console().print(f"  Max occurrences: {max_occurrences}")
        if end_date:
            get_console().print(f"  Ends: {end_date}")

    except (ValueError, OverflowError) as e:
        raise click.ClickException(str(e)) from e


@click.group(cls=RecurringGroup, invoke_without_command=True)
@click.pass_context
def recurring(ctx: click.Context) -> None:
    """Create and manage recurring tasks."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@recurring.command("create")
@click.argument("task_text")
@click.argument("pattern")
@click.option("--project", "-p", shell_complete=_complete_projects, help="Project for the recurring task")
@click.option("--max-occurrences", type=click.IntRange(min=1), help="Maximum number of occurrences")
@click.option("--end-date", help="End date for recurrence (YYYY-MM-DD)")
@click.option("--preview", is_flag=True, help="Preview next few occurrences without creating")
def recurring_create(
    task_text: str,
    pattern: str,
    project: str | None,
    max_occurrences: int | None,
    end_date: str | None,
    preview: bool,
) -> None:
    """Create a recurring task with smart scheduling."""
    _create_recurring_task(task_text, pattern, project, max_occurrences, end_date, preview)


def _list_recurring_tasks() -> None:
    """List all recurring tasks."""
    recurring_tasks = _manager().list_recurring_tasks()

    if not recurring_tasks:
        get_console().print("[muted]No recurring tasks found.[/muted]")
        get_console().print("[muted]Create one with: todo recurring create 'task description' 'pattern'[/muted]")
        return

    get_console().print(f"\n[primary]📋 Recurring Tasks ({len(recurring_tasks)}):[/primary]")

    for task in recurring_tasks:
        status_icon = "✅" if task.active else "⏸️"
        get_console().print(f"\n{status_icon} [bold]{escape(task.template.text)}[/bold]")
        get_console().print(f"   ID: {task.id}")
        get_console().print(f"   Pattern: {task.pattern.type.value}")
        get_console().print(f"   Project: {task.template.project}")
        get_console().print(f"   Next due: {task.next_due.strftime('%Y-%m-%d %H:%M') if task.next_due else 'N/A'}")
        get_console().print(f"   Occurrences: {task.occurrence_count}")

        if task.pattern.max_occurrences:
            get_console().print(f"   Max occurrences: {task.pattern.max_occurrences}")
        if task.pattern.end_date:
            get_console().print(f"   End date: {task.pattern.end_date.strftime('%Y-%m-%d')}")


@recurring.command("list")
def recurring_list() -> None:
    """List all recurring tasks."""
    _list_recurring_tasks()


@click.command("recurring-list", hidden=True)
def list_recurring() -> None:
    """List all recurring tasks."""
    _list_recurring_tasks()


def _generate_recurring_tasks(days: int, dry_run: bool) -> None:
    """Generate due recurring tasks."""
    storage = get_storage()
    with storage.transaction():
        manager = _manager()
        try:
            generated = manager.generate_due_tasks(datetime.now() + timedelta(days=days))
        except (ValueError, OverflowError) as exc:
            raise click.BadParameter(str(exc), param_hint="--days") from exc
        if not generated:
            click.echo("No recurring tasks due for generation.")
            return
        if dry_run:
            click.echo(f"Would generate {len(generated)} tasks:")
            for task in generated:
                click.echo(f"  {task.due_date:%Y-%m-%d}  {task.text}  #{task.project}")
            return
        next_id = storage.get_next_todo_id()
        projects = {}
        for task_id, task in enumerate(generated, next_id):
            task.id = task_id
            if task.project not in projects:
                projects[task.project] = storage.load_project(task.project)
            projects[task.project][1].append(task)
        for project, tasks in projects.values():
            if not storage.save_project(project, tasks):
                raise StorageError(f"Cannot save recurring tasks for {project.name}.")
        manager.save()
    click.echo(f"Generated and saved {len(generated)} recurring tasks.")


@recurring.command("generate")
@click.option("--days", "-d", type=click.IntRange(min=0), default=30, help="Generate tasks for next N days")
@click.option("--dry-run", is_flag=True, help="Show what would be generated without creating tasks")
def recurring_generate(days: int, dry_run: bool) -> None:
    """Generate due recurring tasks."""
    _generate_recurring_tasks(days, dry_run)


@click.command("recurring-generate", hidden=True)
@click.option("--days", "-d", type=click.IntRange(min=0), default=30, help="Generate tasks for next N days")
@click.option("--dry-run", is_flag=True, help="Show what would be generated without creating tasks")
def generate_recurring(days: int, dry_run: bool) -> None:
    """Generate due recurring tasks."""
    _generate_recurring_tasks(days, dry_run)


@_locked_change
def _pause_recurring_task(task_id: str) -> None:
    """Pause a recurring task."""
    task = _manager().get_recurring_task(task_id)
    if not task:
        raise click.ClickException(f"Recurring task '{task_id}' not found.")

    if not task.active:
        get_console().print(f"[warning]⚠️  Task '{task_id}' is already paused[/warning]")
        return

    _manager().pause_recurring_task(task_id)
    get_console().print(f"[success]✅ Paused recurring task: {escape(task.template.text)}[/success]")


@recurring.command("pause")
@click.argument("task_id")
def recurring_pause(task_id: str) -> None:
    """Pause a recurring task."""
    _pause_recurring_task(task_id)


@click.command("recurring-pause", hidden=True)
@click.argument("task_id")
def pause_recurring(task_id: str) -> None:
    """Pause a recurring task."""
    _pause_recurring_task(task_id)


@_locked_change
def _resume_recurring_task(task_id: str) -> None:
    """Resume a paused recurring task."""
    task = _manager().get_recurring_task(task_id)
    if not task:
        raise click.ClickException(f"Recurring task '{task_id}' not found.")

    if task.active:
        get_console().print(f"[warning]⚠️  Task '{task_id}' is already active[/warning]")
        return

    _manager().resume_recurring_task(task_id)
    get_console().print(f"[success]✅ Resumed recurring task: {escape(task.template.text)}[/success]")


@recurring.command("resume")
@click.argument("task_id")
def recurring_resume(task_id: str) -> None:
    """Resume a paused recurring task."""
    _resume_recurring_task(task_id)


@click.command("recurring-resume", hidden=True)
@click.argument("task_id")
def resume_recurring(task_id: str) -> None:
    """Resume a paused recurring task."""
    _resume_recurring_task(task_id)


@_locked_change
def _delete_recurring_task(task_id: str, confirm: bool) -> None:
    """Delete a recurring task."""
    task = _manager().get_recurring_task(task_id)
    if not task:
        raise click.ClickException(f"Recurring task '{task_id}' not found.")

    get_console().print("\n[warning]Will delete recurring task:[/warning]")
    get_console().print(f"  [bold]{escape(task.template.text)}[/bold]")
    get_console().print(f"  Pattern: {task.template.recurrence}")
    get_console().print(f"  Occurrences generated: {task.occurrence_count}")

    if not confirm and not click.confirm("\nAre you sure you want to delete this recurring task?"):
        get_console().print("[muted]Deletion cancelled.[/muted]")
        return

    _manager().delete_recurring_task(task_id)
    get_console().print("[success]✅ Deleted recurring task[/success]")


@recurring.command("delete")
@click.argument("task_id")
@click.option("--confirm", is_flag=True, help="Skip confirmation prompt")
def recurring_delete(task_id: str, confirm: bool) -> None:
    """Delete a recurring task."""
    _delete_recurring_task(task_id, confirm)


@click.command("recurring-delete", hidden=True)
@click.argument("task_id")
@click.option("--confirm", is_flag=True, help="Skip confirmation prompt")
def delete_recurring(task_id: str, confirm: bool) -> None:
    """Delete a recurring task."""
    _delete_recurring_task(task_id, confirm)
