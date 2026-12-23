"""User-initiated desktop subscription management, independent of task profiles."""

from datetime import datetime
from pathlib import Path

import click

from .. import access
from ..core.errors import TodoCliError


def describe(value: access.Access | None) -> str:
    if value is None:
        return "Task Zen Free · Local tasks, Reminders, backups and file transfer"
    end = datetime.fromtimestamp(value.ends).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    return f"Task Zen Plus · {value.plan} · Verified through {end}"


@click.group("plus", invoke_without_command=True)
@click.pass_context
def plus_group(ctx):
    """Check Plus, import an Apple purchase file or remove this computer's copy."""
    if not ctx.invoked_subcommand:
        ctx.invoke(status)


@plus_group.command()
def status():
    """Show the local purchase status without printing purchase identifiers."""
    try:
        grant = access.status()
    except (OSError, TodoCliError) as error:
        raise click.ClickException(f"{error} {access.RETRY}") from None
    click.echo(describe(grant))
    click.echo("Plus adds boards, new subtasks, extra scenes, Week ahead and iCloud sync.")
    click.echo(access.RETRY)


@plus_group.command("import")
@click.argument("file", type=click.Path(path_type=Path, exists=True, dir_okay=False))
def activate(file: Path):
    """Verify a current Apple subscription for this store."""
    try:
        grant = access.activate(file)
    except (OSError, TodoCliError) as error:
        raise click.ClickException(f"{error} {access.RETRY}") from None
    click.echo(describe(grant))
    click.echo("Keep purchase files private. You can remove the transfer copy.")


@plus_group.command()
def forget():
    """Remove local access. Tasks and billing stay unchanged."""
    try:
        access.forget()
    except (OSError, TodoCliError) as error:
        raise click.ClickException(str(error)) from None
    click.echo("Removed local Plus access. Manage or cancel your subscription with Apple.")
