"""CLI Commands for calendar integration and synchronization.

Provides command line interfaces for managing calendar integration and multi-device sync.
"""

import json
from pathlib import Path

import click

from ..config import get_config
from ..safe_files import read_regular
from ..storage import Storage, write_text_atomic
from ..sync import ConflictStrategy, SyncConfig, SyncManager, SyncProvider, SyncStatus
from ..sync.calendar_integration import CalendarConfig, CalendarSync, CalendarType, ConflictResolution, SyncDirection


def register_cli_commands(cli):
    """Register all calendar and sync commands with the CLI"""
    cli.add_command(calendar_group)
    cli.add_command(sync_group)


@click.group(name="calendar", help="Calendar integration commands")
def calendar_group():
    """Calendar integration command group"""
    pass


@calendar_group.command("event")
@click.argument("task_id", type=click.IntRange(min=1))
@click.option("-p", "--project")
@click.option("-o", "--output", type=click.Path(dir_okay=False, path_type=Path))
@click.option("--open-after", is_flag=True, help="Open the new .ics with your calendar app to review it.")
def event(task_id, project, output, open_after):
    """Create a calendar block with the task title. It stays independent of the task."""
    from ..application.handoff import create_copy, event as calendar_event
    from ..application.task_set import TaskSet

    path = (output or Path(f"task-{task_id}.ics")).expanduser().absolute()
    if path.suffix.lower() != ".ics":
        raise click.UsageError("Use an .ics file for a calendar event.")
    task = TaskSet(Storage(get_config())).require(task_id, project)
    try:
        create_copy(path, calendar_event(task))
    except FileExistsError as exc:
        raise click.ClickException("That file exists. Pick a new path with --output.") from exc
    except (OSError, ValueError) as exc:
        raise click.ClickException("Could not create the calendar event. Check the destination.") from exc
    click.echo(f"Open {path} in Calendar to review and save the event.")
    if open_after and click.launch(str(path)) != 0:
        raise click.ClickException("The event was saved. Open it in Calendar manually.")


@calendar_group.command(name="list", help="List configured calendars")
def calendar_list():
    """List all configured calendars"""
    calendar_sync = CalendarSync()

    calendars = calendar_sync.list_calendars()

    if not calendars:
        click.echo("No calendars configured. Use 'todo calendar add' to add a calendar.")
        return

    click.echo("\nConfigured Calendars:")
    click.echo("--------------------")

    for cal in calendars:
        available = "✅" if cal["available"] else "❌"
        click.echo(f"{cal['name']} [{cal['type']}] {available}")
        click.echo(f"  Sync: {cal['sync_direction']}")
        click.echo(f"  Last sync: {cal['last_sync'] or 'Never'}")
        click.echo("")


@calendar_group.command(name="add", help="Add a new calendar")
@click.option("--name", "-n", required=True, help="Calendar name")
@click.option(
    "--type",
    "-t",
    "cal_type",
    required=True,
    type=click.Choice(["ical", "apple_calendar", "local_file"]),
    help="Calendar type",
)
@click.option("--path", "-p", help="File path for file-based calendars")
@click.option(
    "--sync",
    "-s",
    default="bidirectional",
    type=click.Choice(["import_only", "export_only", "bidirectional"]),
    help="Sync direction",
)
@click.option(
    "--conflicts",
    "-c",
    default="newest_wins",
    type=click.Choice(["todo_wins", "calendar_wins", "manual", "newest_wins"]),
    help="Conflict resolution strategy",
)
def calendar_add(name, cal_type, path, sync, conflicts):
    """Add a new calendar configuration"""
    # Create config
    config = CalendarConfig(
        name=name,
        calendar_type=CalendarType(cal_type),
        sync_direction=SyncDirection(sync),
        conflict_resolution=ConflictResolution(conflicts),
        file_path=path,
    )

    # Add calendar
    try:
        with Storage(get_config()).transaction():
            success = CalendarSync().add_calendar(config)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if success:
        click.echo(f"Calendar '{name}' added successfully.")
    else:
        raise click.ClickException(f"Cannot add calendar '{name}'. Check the name and path.")


@calendar_group.command(name="remove", help="Remove a calendar")
@click.argument("name")
def calendar_remove(name):
    """Remove a calendar configuration"""
    with Storage(get_config()).transaction():
        if not CalendarSync().remove_calendar(name):
            raise click.ClickException(f"Calendar '{name}' not found.")
    click.echo(f"Calendar '{name}' removed.")


@calendar_group.command(name="sync", help="Sync with calendars")
@click.option("--name", "-n", help="Sync specific calendar (all calendars if not specified)")
@click.option(
    "--prefer",
    type=click.Choice(["todo", "calendar"]),
    help="Pick this side for all simultaneous edits in one named calendar, for this run only.",
)
def calendar_sync(name, prefer):
    """Sync todos with calendars"""
    if prefer and not name:
        raise click.UsageError("Use --name with --prefer to select a single calendar.")
    resolution = ConflictResolution(f"{prefer}_wins") if prefer else None
    manager = CalendarSync()
    names = [name] if name else list(manager.calendars)
    if not names:
        click.echo("No calendars configured. Use 'todo calendar add' to add a calendar.")
        return
    for cal_name in names:
        exported, imported, errors = manager.sync_calendar(cal_name, [], resolution=resolution)
        if errors:
            raise click.ClickException(f"{cal_name}: " + ", ".join(errors))
        click.echo(f"{cal_name}  Exported {exported}  Imported {imported}")


@calendar_group.command(name="status", help="Show calendar status")
@click.option("--name", "-n", help="Show status for specific calendar (all calendars if not specified)")
def calendar_status(name):
    """Show calendar sync status"""
    calendar_sync = CalendarSync()

    if name:
        # Show specific calendar status
        status = calendar_sync.get_calendar_status(name)

        if status.get("error"):
            raise click.ClickException(f"Calendar '{name}': {status['error']}")

        click.echo(f"Calendar: {name}")
        click.echo(f"Type: {status['type']}")
        click.echo(f"Available: {'Yes' if status['available'] else 'No'}")
        click.echo(f"Sync Direction: {status['sync_direction']}")
        click.echo(f"Last Sync: {status['last_sync'] or 'Never'}")
    else:
        # Show all calendars status
        calendars = calendar_sync.list_calendars()

        if not calendars:
            click.echo("No calendars configured. Use 'todo calendar add' to add a calendar.")
            return

        click.echo("Calendar Status:")
        for cal in calendars:
            available = "✅" if cal["available"] else "❌"
            click.echo(f"{cal['name']}: {available} (Last sync: {cal['last_sync'] or 'Never'})")


def _sync_manager():
    manager = SyncManager(Storage(get_config()))
    path = manager.sync_dir / "device_sync.json"
    if path.is_file():
        try:
            manager.configure_sync(SyncConfig.from_dict(json.loads(read_regular(path, 1024 * 1024)[0])))
        except (KeyError, TypeError, ValueError) as exc:
            raise click.ClickException(f"Invalid device sync settings in {path}: {exc}") from exc
    return manager


@click.group(name="sync", help="Multi-device synchronization commands")
def sync_group():
    """Multi-device sync command group"""
    pass


@sync_group.command(name="setup", help="Set up multi-device synchronization")
@click.option("--provider", "-p", required=True, type=click.Choice(["git", "local_file"]), help="Sync provider")
@click.option("--path", required=True, help="Local directory or an existing Git tracking checkout.")
@click.option("--auto/--manual", default=False, help="Record the preference. Scheduling is external.")
@click.option(
    "--conflicts",
    "-c",
    default="newest_wins",
    type=click.Choice(["local_wins", "remote_wins", "manual", "newest_wins"]),
    help="Conflict resolution strategy",
)
def sync_setup(provider, path, auto, conflicts):
    """Set up synchronization"""
    sync_manager = SyncManager(Storage(get_config()))

    # Create sync config
    sync_config = SyncConfig(
        provider=SyncProvider(provider),
        sync_path=str(Path(path).expanduser().absolute()),
        max_history_days=0,
        auto_sync=auto,
        conflict_strategy=ConflictStrategy(conflicts),
    )

    # Configure sync
    success = sync_manager.configure_sync(sync_config)

    if success:
        settings = sync_config.to_dict()
        for key in ("auth_token", "client_id", "client_secret"):
            settings.pop(key, None)
        write_text_atomic(sync_manager.sync_dir / "device_sync.json", json.dumps(settings, indent=2))
        click.echo(f"Sync configured successfully with {provider}.")
        if auto:
            click.echo("No background job was created. Run sync now manually or use a scheduler.")
        click.echo("Run 'todo sync now' to perform initial synchronization.")
    else:
        raise click.ClickException(f"Cannot configure {provider}. Check the directory.")


@sync_group.command(name="now", help="Perform synchronization now")
@click.option("--direction", "-d", default="full", type=click.Choice(["push", "pull", "full"]), help="Sync direction")
def sync_now(direction):
    """Perform synchronization now"""
    sync_manager = _sync_manager()

    with sync_manager.todo_manager.transaction():
        if direction == "push":
            status = sync_manager.sync_up()
        elif direction == "pull":
            status = sync_manager.sync_down()
        else:
            status = sync_manager.full_sync()
        if status == SyncStatus.ERROR:
            raise click.ClickException("Synchronization failed. Check todo sync status.")
    if status == SyncStatus.CONFLICT:
        raise click.ClickException("Conflicts need review. Run todo sync conflicts.")
    click.echo("Synchronization completed.")


@sync_group.command(name="status", help="Show sync status")
def sync_status():
    """Show sync status"""
    sync_manager = _sync_manager()

    status = sync_manager.get_sync_status()

    if not status["configured"]:
        click.echo("Sync not configured. Use 'todo sync setup' to configure.")
        return

    click.echo("Sync Status:")
    click.echo(f"Provider: {status['provider']}")
    click.echo(f"Enabled: {'Yes' if status['enabled'] else 'No'}")
    click.echo(f"Available: {'Yes' if status['available'] else 'No'}")

    if status["last_sync"]:
        click.echo(f"Last Sync: {status['last_sync']['timestamp']} ({status['last_sync']['status']})")
    else:
        click.echo("Last Sync: Never")

    if status["pending_conflicts"] > 0:
        click.echo(f"Pending Conflicts: {status['pending_conflicts']}")
        click.echo("Run 'todo sync conflicts' to view and resolve conflicts.")

    click.echo(f"Device ID: {status['device_id']}")


@sync_group.command(name="conflicts", help="List and resolve sync conflicts")
@click.option("--resolve", "-r", help="Resolve conflict with specified todo ID")
@click.option(
    "--using", "-u", type=click.Choice(["local", "remote"]), help="Resolution strategy (required with --resolve)"
)
def sync_conflicts(resolve, using):
    """List and resolve sync conflicts"""
    sync_manager = _sync_manager()

    if resolve:
        if not using:
            raise click.UsageError("--using is required with --resolve.")

        try:
            todo_id = int(resolve)
            with sync_manager.todo_manager.transaction():
                success = sync_manager.resolve_conflict_manually(todo_id, using)
                if not success:
                    raise click.ClickException(f"Cannot resolve conflict for task {todo_id}.")

            click.echo(f"Conflict for todo {todo_id} resolved using {using} version.")
        except ValueError:
            raise click.BadParameter("Task ID must be a number.") from None

        return

    # List conflicts
    conflicts = sync_manager.get_pending_conflicts()

    if not conflicts:
        click.echo("No pending conflicts.")
        return

    click.echo(f"Pending Conflicts ({len(conflicts)}):")

    for conflict in conflicts:
        todo_id = conflict["todo_id"]
        local = conflict["local_todo"]
        remote = conflict["remote_todo"]

        click.echo(f"\nConflict for todo {todo_id}:")

        if local:
            click.echo(f"  Local: {local['text']}")
            click.echo(f"    Modified: {local['modified']}")

        if remote:
            click.echo(f"  Remote: {remote['text']}")
            click.echo(f"    Modified: {remote['modified']}")

        click.echo(f"  Resolve with: todo sync conflicts --resolve {todo_id} --using local  (or --using remote)")


@sync_group.command(name="history", help="Show sync history")
@click.option("--limit", "-l", default=10, help="Limit number of entries")
def sync_history(limit):
    """Show sync history"""
    sync_manager = _sync_manager()

    history = sync_manager.get_sync_history(limit)

    if not history:
        click.echo("No sync history.")
        return

    click.echo(f"Sync History (last {min(limit, len(history))} entries):")

    for event in history:
        timestamp = event["timestamp"]
        event_type = event["event_type"]
        status = event["status"]
        changes = event["changes_count"]
        conflicts = event["conflicts_count"]

        status_emoji = "✅" if status == "success" else "❌" if status == "error" else "⚠️"

        click.echo(f"{status_emoji} {timestamp} - {event_type.upper()}: {changes} changes, {conflicts} conflicts")

        if event["error_message"]:
            click.echo(f"  Error: {event['error_message']}")
