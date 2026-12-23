"""Serve an installed Mac companion over standard input and output."""

import hashlib
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
from datetime import UTC
from pathlib import Path

import click
from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as InputError

from .. import __version__
from ..application.task_tools import Data, TaskID, TaskPatch, apply_patch, workspace
from ..config import ConfigModel, get_config
from ..core.errors import ValidationError
from ..domain import Todo, TodoStatus
from ..domain.schedule import read_schedule
from ..utils.datetime import ensure_aware, to_iso_string
from .local_client import local_command

EXECUTABLE = "TaskZenSearch"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def profile_id(config: ConfigModel) -> str:
    return digest(str(Path(config.data_dir).resolve()))


def identifier(task: Todo) -> str:
    # Never resolve a stale result to a task that happens to reuse this numeric ID.
    created = ensure_aware(task.created).astimezone(UTC).isoformat()
    return digest(f"{task.id}:{created}")


def revision(task: Todo) -> str:
    # Synchronized Markdown edits can leave the original modified date intact.
    return digest(json.dumps(task.to_dict(), sort_keys=True, default=str))


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    profile: str
    action: str
    text: str | None = Field(default=None, max_length=4000)
    number: TaskID | None = None
    id: str | None = None
    modified: str | None = None
    revision: str | None = None


def respond(config: ConfigModel, request: Request) -> Data:
    if profile_id(config) != request.profile:
        raise ValidationError("This workspace changed. Reinstall the search app for the selected folder.")
    with workspace(config) as data:
        if data.duplicates:
            raise ValidationError("Resolve duplicate task IDs in the terminal first.")
        selected = None
        if request.action == "add" and request.text:
            task = data.capture(request.text, None)
            selected = identifier(task)
            data.save()
        elif (
            request.action in {"complete", "block", "unblock", "delete"}
            and request.number and request.modified and request.id
        ):
            task = data.edit(request.number, request.modified)
            legacy = request.action == "complete" and request.revision is None
            if not task.is_open() or identifier(task) != request.id or (
                not legacy and revision(task) != request.revision
            ):
                raise ValidationError("The task changed. Refresh and choose it again.")
            if request.action == "complete":
                apply_patch(task, TaskPatch(status=TodoStatus.COMPLETED))
            elif request.action == "delete":
                data.delete(task.id, request.text or "", request.modified)
            else:
                task.set_blocked(request.action == "block")
            data.save()
        elif request.action != "list":
            raise ValidationError("Unknown or incomplete search request.")
        return {
            "selected": selected,
            "tasks": [
                {
                    "id": identifier(row),
                    "number": row.id,
                    "modified": to_iso_string(row.modified),
                    "revision": revision(row),
                    "status": row.status.value,
                    "title": row.text,
                    "project": row.project,
                    "due": row.due_date.date().isoformat() if row.due_date else None,
                    "time": read_schedule(row)[0],
                    "overdue": row.is_overdue(),
                }
                for row in data.select()
            ],
        }


@click.group()
def spotlight() -> None:
    """Use Spotlight and the Services menu on macOS 14 or later.

    Open the separate Mac companion. Task indexing is off until you
    enable it. Quit the companion before changing its settings from here.
    """


@spotlight.command(hidden=True)
def bridge() -> None:
    """Exchange data over private pipes only. Text never forms a shell command."""
    try:
        payload = click.get_binary_stream("stdin").read(65537)
        if len(payload) > 65536:
            raise click.ClickException("Invalid search request.")
        request = Request.model_validate_json(payload)
        click.echo(json.dumps(respond(get_config(), request)))
    except InputError as exc:
        raise click.ClickException("Invalid search request.") from exc


def run(*args: str | Path, timeout: int = 60) -> str:
    try:
        result = subprocess.run(args, check=True, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise click.ClickException("Mac search timed out. Quit the search app and try again.") from exc
    except subprocess.CalledProcessError as exc:
        hint = (exc.stderr or exc.stdout or "").strip()[:1000]
        raise click.ClickException(f"{Path(args[0]).name} failed. {hint}") from exc
    except OSError as exc:
        raise click.ClickException(f"Could not run {args[0]}. Check your Mac command line tools.") from exc
    return result.stdout.strip()


def app_details(ctx: click.Context) -> tuple[Path, Data]:
    if sys.platform != "darwin" or int(platform.mac_ver()[0].split(".")[0]) < 14:
        raise click.ClickException("Mac search requires macOS 14 or later.")
    config = get_config()
    zen, binary, args = local_command(ctx)
    name = "Task Zen Search" if zen else "Todo Search"
    profile = profile_id(config)
    target = Path.home() / "Applications" / f"{name}.app"
    service = "Add to Task Zen" if zen else "Add to Todo"
    bundle_id = f"com.schaafd.{'TaskZen' if zen else 'Todo'}.Search.p{profile}"
    info = {
        "CFBundleName": name,
        "CFBundleDisplayName": name,
        "CFBundleExecutable": EXECUTABLE,
        "CFBundlePackageType": "APPL",
        "CFBundleIdentifier": bundle_id,
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "CFBundleIconFile": "Zen.icns",
        "LSMinimumSystemVersion": "14.0",
        "NSHighResolutionCapable": True,
        "CoreSpotlightContinuation": True,
        "NSMicrophoneUsageDescription": "Speak a task into a draft you can review before saving.",
        "NSSpeechRecognitionUsageDescription": "Transcribe your task on this Mac. No audio is stored.",
        "NSUserActivityTypes": ["com.apple.corespotlightitem"],
        "NSServices": [
            {
                "NSMenuItem": {"default": service},
                "NSMessage": "capture",
                "NSPortName": name,
                "NSSendTypes": ["public.utf8-plain-text", "NSStringPboardType"],
            }
        ],
        "TaskZenProfile": profile,
        "TaskZenBinary": str(binary),
        "TaskZenArgs": args + ["spotlight", "bridge"],
        "TaskZenFolder": str(Path(config.data_dir).absolute()),
        "TaskZenShared": zen,
    }
    return target, info


def installed(app: Path, info: Data) -> bool:
    """An unrelated app, profile or symbolic link is never an install target."""
    if app.is_symlink():
        raise click.ClickException(f"Choose an ordinary app at {app}.")
    if not app.exists():
        return False
    try:
        old = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        valid = app.stat().st_uid == os.getuid() and all(
            old.get(k) == info[k] for k in ("CFBundleIdentifier", "CFBundleExecutable", "TaskZenProfile")
        )
    except (OSError, plistlib.InvalidFileException, AttributeError, ValueError):
        valid = False
    if not valid:
        raise click.ClickException(f"Another application or profile owns {app}. It was left untouched.")
    run("/usr/bin/codesign", "--verify", "--strict", app)
    return True


def control(app: Path, operation: str) -> str:
    return run(app / "Contents/MacOS" / EXECUTABLE, f"--{operation}")


@spotlight.command()
@click.option("--identity", hidden=True)
def install(identity: str | None) -> None:
    """See how to get the separate Mac companion."""
    raise click.ClickException(
        "The separate Mac companion is required. This terminal edition can connect to an existing install. "
        "See https://schaafd.github.io/todo_cli/mac.html"
    )


@spotlight.command(name="open")
@click.pass_context
def launch(ctx: click.Context) -> None:
    """Open the workspace search window."""
    app, info = app_details(ctx)
    if not installed(app, info):
        raise click.ClickException("Install the separate Mac companion first.")
    run("/usr/bin/open", app)


@spotlight.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Check the current profile without listing any task titles."""
    app, info = app_details(ctx)
    click.echo(control(app, "status") if installed(app, info) else f"{app.stem} is not installed.")


@spotlight.command()
@click.pass_context
def uninstall(ctx: click.Context) -> None:
    """Remove this companion and its Spotlight entries. Leave all tasks in place."""
    app, info = app_details(ctx)
    if installed(app, info):
        control(app, "remove")
        shutil.rmtree(app)
        click.echo(f"Removed {app.stem} and its Spotlight entries.")
    else:
        click.echo(f"{app.stem} is not installed.")


def add_control(action: str, help_text: str) -> None:
    @spotlight.command(name=action, help=help_text)
    @click.pass_context
    def command(ctx: click.Context) -> None:
        app, info = app_details(ctx)
        if not installed(app, info):
            raise click.ClickException("Install the separate Mac companion first.")
        click.echo(control(app, action))


add_control("enable", "Allow open titles and projects in this Mac’s Spotlight index.")
add_control("disable", "Stop indexing and clear this app’s existing Spotlight results.")
add_control("refresh", "Rebuild open task results if indexing is enabled.")
