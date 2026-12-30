"""Project snapshots, integrity checks and recovery for the local store."""

import os
import stat
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path

import click

from ..application.backups import Snapshot, read_backup, read_payload, restore_snapshot, save_snapshot
from ..config import get_config
from ..core.errors import TodoCliError
from ..storage import Storage
from ..utils.datetime import now_utc


def _check_name(name: str) -> None:
    if not name.strip() or "/" in name or "\\" in name or name in {".", ".."} or not name.isprintable():
        raise click.BadParameter("Choose a name without folders or control characters.")


def _files(storage: Storage, name: str | None = None) -> list[Path]:
    if name is not None:
        _check_name(name)
    folder = storage.backup_directory()
    files = [p for p in folder.glob("*.json") if not p.is_symlink() and p.is_file()]
    if name:
        exact = [p for p in files if name in {p.name, p.stem}]
        files = exact or [p for p in files if name in p.stem and not name.endswith(".json")]
        if not files:
            raise click.ClickException(f"No backup matching '{name}' in {folder}.")
    return sorted(files, key=lambda p: p.stat().st_mtime_ns, reverse=True)


def _read(path: Path) -> Snapshot:
    try:
        return read_backup(path)
    except TodoCliError as exc:
        raise click.ClickException(str(exc)) from exc


def _counts(projects: Snapshot) -> str:
    return f"{len(projects)} projects, {sum(len(tasks) for _, tasks in projects.values())} tasks"


@click.group(name="backup")
def backup():
    """Save and restore project and task snapshots."""


@backup.command(name="create")
@click.option("--name", "-n", help="Name to append to the timestamp")
@click.option("--auto", is_flag=True, help="Label this snapshot as automatic")
def create_backup(name: str | None, auto: bool):
    """Save projects and tasks as one JSON file in the configured backup directory."""
    if name is not None:
        _check_name(name)
    storage = Storage(get_config())
    with storage.transaction():
        path = save_snapshot(storage, "auto" if auto else "manual", name)
    click.echo(f"Backup created: {path}")


@backup.command(name="list")
@click.option("--limit", "-l", type=click.IntRange(min=0), default=20, help="Number to show, 0 for all")
def list_backups(limit: int):
    """List backup names, newest first."""
    files = _files(Storage(get_config()))
    if not files:
        click.echo("No backups found.")
    for path in files[: limit or None]:
        try:
            counts = _counts(_read(path))
        except click.ClickException:
            counts = "invalid"
        click.echo(f"{path.name}  {counts}  {path.stat().st_size / 1024:.1f} KiB")


@backup.command(name="verify")
@click.argument("backup_name", required=False)
def verify_backup(backup_name: str | None):
    """Check every task in one or more snapshots."""
    files = _files(Storage(get_config()), backup_name)
    if not files:
        click.echo("No backups found.")
        return
    invalid = 0
    for path in files:
        try:
            click.echo(f"Valid: {path.name}  {_counts(_read(path))}")
        except click.ClickException as exc:
            click.echo(exc.format_message(), err=True)
            invalid += 1
    if invalid:
        raise click.ClickException(f"{invalid} of {len(files)} backups failed verification.")


@backup.command(name="restore")
@click.argument("backup_name")
@click.option("--dry-run", is_flag=True, help="Validate and preview without writing")
@click.option("--force", is_flag=True, help="Skip the confirmation prompt")
def restore_backup(backup_name: str, dry_run: bool, force: bool):
    """Replace matching projects. Keep other projects and save a safety snapshot."""
    storage = Storage(get_config())
    matches = _files(storage, backup_name)
    if len(matches) != 1:
        raise click.ClickException("Several backups matched. Use a filename from todo backup list.")
    projects = _read(matches[0])
    click.echo(f"{matches[0].name}  {_counts(projects)}")
    if not projects:
        click.echo("No projects to restore.")
        return
    for name, (_, tasks) in projects.items():
        click.echo(f"  {name}  {len(tasks)} tasks")
    if dry_run:
        click.echo("Dry run. No projects changed.")
        return
    if not force and not click.confirm("Replace these projects and reset undo history?"):
        click.echo("Restore cancelled.")
        return
    safety = restore_snapshot(storage, projects)
    click.echo(f"Safety backup: {safety.name}")
    click.echo(f"Restored {_counts(projects)}.")


@backup.command(name="auto-setup")
@click.option("--enable/--disable", default=True)
@click.option("--frequency", type=click.Choice(["daily", "weekly", "on-exit"]), default="weekly")
@click.option("--keep", type=click.IntRange(min=1), default=10)
def setup_auto_backup(enable: bool, frequency: str, keep: int):
    """Print scheduling guidance. This does not install a background job."""
    if enable:
        click.echo(f"To run {frequency}, configure your scheduler to run: todo backup create --auto")
        click.echo(f"Preview retention separately: todo backup clean --keep {keep} --dry-run")
    else:
        click.echo("Remove the 'todo backup create --auto' entry in your scheduler.")
    click.echo("No scheduler settings changed.")


def _version(path: Path, directory: int | None = None) -> os.stat_result:
    """Identify the regular file we inspected before asking for confirmation."""
    info = path.lstat() if directory is None else os.stat(path.name, dir_fd=directory, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Not an ordinary backup.")
    return info


def _unchanged(before: os.stat_result, after: os.stat_result) -> bool:
    return (os.path.samestat(before, after) and before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns and before.st_ctime_ns == after.st_ctime_ns)


def _delete_confirmed(storage: Storage, candidates: list[tuple[Path, os.stat_result]]) -> None:
    # Never keep a lock open during an interactive prompt. Check the entire
    # selection again before the first deletion, then each file at removal.
    changed = "A backup changed. Run the cleanup preview again."
    with storage.transaction(), ExitStack() as stack:
        folder = storage.backup_directory()
        fd = None
        try:
            if os.unlink in os.supports_dir_fd and os.stat in os.supports_dir_fd:
                fd = os.open(folder, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
                stack.callback(os.close, fd)
                if not os.path.samestat(os.fstat(fd), storage.backup_directory().lstat()):
                    raise click.ClickException(changed)
            for path, before in candidates:
                if not _unchanged(before, _version(path, fd)):
                    raise click.ClickException(changed)
            for path, before in candidates:
                storage.backup_directory()
                if not _unchanged(before, _version(path, fd)):
                    raise click.ClickException(changed)
                if fd is None:
                    path.unlink()
                else:
                    os.unlink(path.name, dir_fd=fd)
        except (OSError, ValueError) as exc:
            raise click.ClickException(changed) from exc


@backup.command(name="clean")
@click.option("--keep", type=click.IntRange(min=0), default=10, help="Keep this many recent snapshots")
@click.option("--dry-run", is_flag=True, help="Preview files without deleting")
@click.option("--older-than", type=click.IntRange(min=1), help="Only consider files older than N days")
def clean_backups(keep: int, dry_run: bool, older_than: int | None):
    """Remove old snapshots created by this CLI after confirmation."""
    storage = Storage(get_config())
    files = []
    for path in _files(storage):
        try:
            info = _version(path)
            payload = read_payload(path)
            if (isinstance(payload.get("projects"), dict) and payload["backup_metadata"].get("todo_cli_version")
                    and _unchanged(info, _version(path))):
                files.append((path, info))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            continue
    cutoff = (now_utc() - timedelta(days=older_than or 0)).timestamp()
    candidates = [(path, info) for path, info in files[keep:] if info.st_mtime < cutoff]
    if not candidates:
        click.echo("No cleanup needed.")
        return
    for path, _ in candidates:
        click.echo(path.name)
    if not dry_run and click.confirm(f"Delete these {len(candidates)} backups?"):
        _delete_confirmed(storage, candidates)
        click.echo(f"Deleted {len(candidates)} backups.")


def get_backup_commands():
    return backup
