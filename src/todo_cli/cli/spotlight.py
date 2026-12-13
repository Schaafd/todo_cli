"""Install a private, user-scoped Mac search companion and service its requests."""

import hashlib
import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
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
ASSETS = Path(__file__).resolve().parents[1] / "macos"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def profile_id(config: ConfigModel) -> str:
    return digest(str(Path(config.data_dir).resolve()))


def identifier(task: Todo) -> str:
    # Never resolve a stale result to a task that happens to reuse this numeric ID.
    created = ensure_aware(task.created).astimezone(UTC).isoformat()
    return digest(f"{task.id}:{created}")


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    profile: str
    action: str
    text: str | None = Field(default=None, max_length=4000)
    number: TaskID | None = None
    id: str | None = None
    modified: str | None = None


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
        elif request.action == "complete" and request.number and request.modified and request.id:
            task = data.edit(request.number, request.modified)
            if not task.is_open() or identifier(task) != request.id:
                raise ValidationError("The task changed. Refresh and choose it again.")
            apply_patch(task, TaskPatch(status=TodoStatus.COMPLETED))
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

    Install once, then open the companion. Task indexing is off until you
    enable it. Quit the companion before changing its settings from here.
    """


@spotlight.command(hidden=True)
def bridge() -> None:
    """Exchange data over private pipes only. Text never forms a shell command."""
    try:
        request = Request.model_validate_json(click.get_binary_stream("stdin").read(65536))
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


def development_identity(selector: str, identities: str) -> str:
    """Select a valid Apple Development identity only after an explicit request."""
    available = re.findall(
        r'^\s*[0-9]+\)\s+([0-9A-Fa-f]{40})\s+"Apple Development: [^"\n]+"[ \t]*$', identities, re.MULTILINE
    )
    candidates = {fingerprint.upper() for fingerprint in available}
    if selector.lower() != "auto":
        candidates.intersection_update({selector.upper()})
    if len(candidates) != 1:
        raise click.ClickException(
            "Choose one Apple Development identity. Run security find-identity -v -p codesigning "
            "and pass its 40-character fingerprint to --identity. No certificate was changed."
        )
    return candidates.pop()


@spotlight.command()
@click.option(
    "--identity",
    help="Sign for native Mac Shortcuts using one Apple Development fingerprint, or auto for a single identity.",
)
@click.pass_context
def install(ctx: click.Context, identity: str | None) -> None:
    """Build or update the companion in ~/Applications with Apple's Command Line Tools."""
    app, info = app_details(ctx)
    if not Path(info["TaskZenBinary"]).is_file():
        raise click.ClickException("Install the CLI first, then repeat the spotlight install command.")
    if not Path(get_config().data_dir).is_absolute():
        raise click.ClickException("Use an absolute data_dir in your configuration.")
    updating = installed(app, info)
    if updating:
        control(app, "idle")
        if identity is None and plistlib.loads((app / "Contents/Info.plist").read_bytes()).get("TaskZenAppShortcuts"):
            raise click.ClickException(
                "This app uses Mac Shortcuts. Repeat the update with --identity to preserve them."
            )
    signer = "-"
    if identity is not None:
        signer = development_identity(identity, run("/usr/bin/security", "find-identity", "-v", "-p", "codesigning"))
    info["TaskZenAppShortcuts"] = signer != "-"
    sdk = Path(run("/usr/bin/xcrun", "--sdk", "macosx", "--show-sdk-path"))
    compatible = sdk.parent / "MacOSX26.5.sdk"
    if sdk.resolve().name == "MacOSX27.0.sdk" and compatible.is_dir():
        sdk = compatible
    app.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=app.parent, prefix=".task-zen-") as temporary:
        stage = Path(temporary) / app.name
        contents = stage / "Contents"
        executable = contents / "MacOS" / EXECUTABLE
        executable.parent.mkdir(parents=True)
        (contents / "Resources").mkdir()
        stage.chmod(0o700)
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copyfile(ASSETS / "Zen.icns", contents / "Resources/Zen.icns")
        # Ad hoc builds can use Spotlight and Services. App Intents also
        # needs a trusted signing team or macOS rejects process registration.
        if info["TaskZenAppShortcuts"]:
            catalog = contents / "Resources/Metadata.appintents"
            catalog.mkdir()
            for resource in ("extract.actionsdata", "version.json"):
                shutil.copyfile(ASSETS / catalog.name / resource, catalog / resource)
        click.echo(f"Building {app.stem}…")
        # Copy both inputs together. A cloud file provider can adjust source
        # timestamps in place while swiftc is still reading the checkout.
        inputs = [Path(temporary) / "TaskZenSearch.swift"]
        if info["TaskZenAppShortcuts"]:
            inputs.append(Path(temporary) / "MacActions.swift")
        for source in inputs:
            shutil.copyfile(ASSETS / source.name, source)
        run(
            "/usr/bin/xcrun",
            "swiftc",
            "-target",
            f"{platform.machine()}-apple-macos14.0",
            "-sdk",
            sdk,
            "-swift-version",
            "5",
            "-parse-as-library",
            "-O",
            "-module-name",
            EXECUTABLE,
            *([] if info["TaskZenAppShortcuts"] else ["-D", "TASK_ZEN_SEARCH_ONLY"]),
            *inputs,
            "-o",
            executable,
            timeout=240,
        )
        # A development identity may ask its owner to approve signing in Keychain.
        run("/usr/bin/codesign", "--force", "--sign", signer, "--timestamp=none", stage, timeout=300)
        run("/usr/bin/codesign", "--verify", "--strict", stage)
        if info["TaskZenAppShortcuts"]:
            run("/usr/bin/codesign", "--verify", "-R=anchor apple generic", stage)
        previous = Path(temporary) / "previous"
        if updating:
            control(app, "idle")
            app.rename(previous)
        try:
            stage.rename(app)
        except OSError:
            if updating:
                previous.rename(app)
            raise
    click.echo(f"Installed {app}. Open it to search and add tasks.")
    if info["TaskZenAppShortcuts"]:
        click.echo("Open the app once to register its four native Mac Shortcuts.")
    else:
        click.echo("Spotlight and Services are available. Native Mac Shortcuts need an Apple Development identity.")
    if not updating:
        click.echo("Spotlight indexing starts off. Turn it on in the app to include open task titles and projects.")


@spotlight.command(name="open")
@click.pass_context
def launch(ctx: click.Context) -> None:
    """Open the workspace search window."""
    app, info = app_details(ctx)
    if not installed(app, info):
        raise click.ClickException("Run spotlight install first.")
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
            raise click.ClickException("Run spotlight install first.")
        click.echo(control(app, action))


add_control("enable", "Allow open titles and projects in this Mac’s Spotlight index.")
add_control("disable", "Stop indexing and clear this app’s existing Spotlight results.")
add_control("refresh", "Rebuild open task results if indexing is enabled.")
