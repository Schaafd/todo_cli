"""Explicit navigation to the installed Apple app, never arbitrary URLs or shell commands."""
import subprocess
import sys

import click

from ..core.errors import ValidationError

# Checked against the complete native routes and lenses in private CI.
SCREENS = {
    "add": "add", "editor": "editor", "batch": "batch", "steps": "subtasks", "voice": "voiceDraft",
    "search": "search", "lists": "lists", "projects": "projects", "new-project": "newProject",
    "focus": "focus", "activity": "activity", "week": "weekAhead", "reschedule": "planner",
    "scenes": "scenes", "sound": "sound", "songs": "songs", "command": "command",
    "settings": "settings", "sync": "sync", "export": "export", "import": "imports",
    "account": "account", "plus": "plus", "siri": "siri", "widgets": "widgets",
    "guide": "help", "effects": "effects", "packs": "packs", "display": "display",
}
LISTS = ("open", "today", "overdue", "pinned", "upcoming", "undated", "progress", "blocked",
         "done", "archived", "cancelled", "all")


def address(name: str) -> str:
    if name in LISTS:
        return f"taskzen://widget/list/{LISTS.index(name) + 1}"
    if name in SCREENS:
        return "taskzen://widget/open/" + SCREENS[name]
    raise ValidationError("Choose a Task Zen destination.")


def launch(name: str) -> None:
    url = address(name)
    if sys.platform != "darwin":
        raise ValidationError(f"Open {url} on an Apple device with Task Zen installed.")
    try:
        subprocess.run(["/usr/bin/open", "-b", "com.schaafd.TaskZen", url], check=True,
                       capture_output=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        raise ValidationError(f"Install Task Zen on Mac, or open {url} on your iPhone or iPad.") from None


@click.command("open")
@click.argument("page", type=click.Choice(sorted([*SCREENS, *LISTS])))
@click.option("--link", is_flag=True, help="Print a private navigation link without launching the Mac app.")
def open_app(page: str, link: bool) -> None:
    """Open an Apple app page. Links contain no task, file or purchase information."""
    if link:
        click.echo(address(page))
        return
    try:
        launch(page)
    except ValidationError as error:
        raise click.ClickException(str(error)) from None
