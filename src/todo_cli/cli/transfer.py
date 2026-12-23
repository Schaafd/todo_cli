"""Preview and comment on portable data before any write."""
from pathlib import Path

import click

from ..application import transfer, writing
from ..application.task_tools import workspace
from ..config import get_config
from ..storage import Storage


@click.command("import")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-p", "--project", help="Override the projects in this file.")
@click.option("--flatten", is_flag=True, help="Turn subtasks into separate tasks.")
@click.option("--keep-duplicates", is_flag=True, help="Also add tasks matching the same project, title, parent and deadline.")
@click.option("--apply", "save", is_flag=True, help="Add as new tasks. Preview is the default.")
def import_tasks(file: Path, project: str | None, flatten: bool, keep_duplicates: bool, save: bool):
    """Review JSON, CSV, TSV, Markdown, plain text or iCalendar tasks."""
    rows = transfer.read(file)
    with workspace(get_config()) as data:
        plan = transfer.review(rows, data, project=project, flatten=flatten, keep_duplicates=keep_duplicates)
        if save:
            plan.save(data)
    click.echo(f"{len(plan.additions)} additions · {plan.duplicates} matches · {plan.detached} missing links")
    if save:
        click.echo("Tasks added as copies. Use undo to reverse." if plan.additions else "No changes.")
        return
    for task in plan.additions[:25]:
        due = f"  {task.due_date.date()}" if task.due_date else ""
        click.echo(f"  {'↳ ' if task.parent_id else ''}{task.text}   #{task.project}{due}")
    if len(plan.additions) > 25:
        click.echo(f"Showing the first 25 of {len(plan.additions)}.")
    if any(t.parent_id for t in plan.additions):
        click.echo("Subtasks require Plus in Task Zen. Use --flatten for separate tasks.")
    click.echo("Preview only. Add --apply to save new tasks.")


@click.command("style")
@click.argument("task_id", type=click.IntRange(min=1))
@click.argument("kind", type=click.Choice([*writing.STYLES, "clear"]))
@click.option("-p", "--project")
@click.option("--description", is_flag=True, help="Style the description instead of the title.")
@click.option("--phrase", help="Style just one exact phrase. Leave blank to format the whole field.")
def style(task_id: int, kind: str, project: str | None, description: bool, phrase: str | None):
    """Toggle a style on a task. For example, style 6 bold --phrase Friday."""
    store = Storage(get_config())
    writing.style_task(store, task_id, project, kind, description=description, phrase=phrase)
    click.echo(f"Updated formatting for #{task_id}.")


@click.command("media")
@click.argument("task_id", type=click.IntRange(min=1))
@click.option("-p", "--project")
@click.option("--attach", type=click.Path(dir_okay=False, exists=True), help="Reference a local JPEG, MP4, MOV or M4V.")
@click.option("--link", help="Append an HTTPS link to the description.")
@click.option("--open", "view", type=click.IntRange(min=1), help="Confirm and open an item by number on this Mac.")
@click.option("--detach", type=click.IntRange(min=1), help="Remove an attachment by number. Keeps the original file.")
def task_media(task_id, project, attach, link, view, detach):
    """Review a task’s links and attachments. Nothing opens automatically."""
    from ..application import media
    from ..application.task_set import TaskSet

    if sum(option is not None for option in (attach, link, view, detach)) > 1:
        raise click.UsageError("Choose only one media action at a time.")
    store = Storage(get_config())
    try:
        with store.transaction():
            task = TaskSet(store).require(task_id, project)
        if attach is not None or link is not None:
            media.attach(store, task, link if link is not None else attach, remote=link is not None)
            click.echo("Link added." if link else "Attached. The original file stays on this computer.")
            return
        rows = media.items(task)
        index = view or detach
        if index:
            if index > len(rows):
                raise click.UsageError("List the media first and use a number shown there.")
            entry = rows[index - 1]
            if view:
                click.confirm(f"Open {entry.kind.lower()} {index} · {entry.caption}?", abort=True)
                media.open_item(store, task, entry)
            else:
                media.detach(store, task, entry)
                click.echo("Detached. The original file is unchanged.")
            return
        for number, entry in enumerate(rows, start=1):
            click.echo(f"{number}  {entry.kind}  {entry.caption}")
        click.echo("Use --open NUMBER to review." if rows else "Use --attach FILE or --link URL.")
    except (ValueError, OSError) as error:
        raise click.ClickException(str(error)) from None
