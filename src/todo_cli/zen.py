"""The todo-zen entry point runs the same CLI in an isolated iCloud Drive profile."""

import os
import sys
import tempfile
from pathlib import Path

import yaml

from . import access
from .core.errors import TodoCliError
from .safe_files import PROJECT_BYTES, WORKSPACE_BYTES, read_regular, require_directory, require_regular

HELP = """Free local workspace
  todo-zen --local tui           Open a free workspace. Press F2 to practice.
  todo-zen --local list          List tasks saved here
  todo-zen --local info          Check the local folder
  todo-zen open today            Open Today in the installed Apple app
  todo-zen --local spotlight status
                                 Check for Task Zen Search on a Mac

Share files with another device
  todo-zen --init                Create a NEW iCloud Drive folder once
  todo-zen --copy-from ~/.todo   Copy local projects into a NEW shared folder
  todo-zen info                  Check the selected shared folder
  todo-zen tui                   Open the shared dashboard
  todo-zen mcp --print-config    Connect a local assistant to this folder

Keep --local before task commands to stay in your free workspace.
The Terminal commands are free, including access to iCloud Drive folders.
To sync from an Apple app, use Task Zen Plus there and choose the same folder.
To choose a custom folder, set TASK_ZEN_DIR to its absolute path.
Run todo-zen help COMMAND for details, or todo --help for all commands."""

_DISPLAY_FLAGS = {"--plain", "--no-color", "--no-banner", "--verbose", "-v", "--debug"}


def _show_help(args: list[str]) -> bool:
    """Resolve only a help request. Never invoke task actions without a checked profile."""
    words = args[:]
    local = words[:1] == ["--local"]
    if local:
        words.pop(0)
    while words and words[0] in _DISPLAY_FLAGS:
        words.pop(0)
    if words[:1] == ["help"]:
        names = words[1:]
    elif words[-1:] in (["-h"], ["--help"]) and "--" not in words:
        names = words[:-1]
    else:
        return False
    if not names:
        print(HELP)
        return True
    if any(name.startswith("-") for name in names):
        return False

    from .cli import main as cli

    cli(args=["help", *names], prog_name="todo-zen --local" if local else "todo-zen")
    return True


def _check_pages(folder: Path) -> list[Path]:
    pages = folder / "projects"
    if folder.is_symlink() or not pages.is_dir() or pages.is_symlink():
        raise ValueError(f"Cannot open {pages}. Check iCloud Drive, or start fresh with --init.")
    if any(pages.glob("*.md.icloud")):
        raise ValueError("Choose Keep Downloaded for this workspace in Finder, then retry.")
    files = sorted(pages.glob("*.md"))
    size = 0
    for page in files:
        info = require_regular(page)
        if info is None or info.st_size > PROJECT_BYTES:
            raise ValueError("A project is too large. Split it into files of at most 16 MB each.")
        size += info.st_size
        if size > WORKSPACE_BYTES:
            raise ValueError("This workspace is larger than 64 MB. Choose a smaller set of projects.")
    return files


def _new(root: Path, source: Path | None) -> None:
    access.check_workspace_path(root)
    if root.exists() or root.is_symlink():
        raise ValueError("The destination already exists. Nothing copied. Use todo-zen info to check it.")
    if not root.parent.is_dir():
        raise ValueError("The parent folder is unavailable. Check iCloud Drive or TASK_ZEN_DIR.")
    files = _check_pages(source) if source else []
    if source and (not files or any(not entry.stat().st_size for entry in files)):
        raise ValueError("Choose a workspace with downloaded, nonempty project Markdown.")
    # Keep unfinished copies outside the visible projects directory. A phone
    # should never see a partial set of Markdown files after a failed copy.
    originals = {entry: read_regular(entry, PROJECT_BYTES)[0] for entry in files}
    require_directory(root.parent)
    root.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix=".import-", dir=root) as stage:
        pages = Path(stage) / "projects"
        pages.mkdir(mode=0o700)
        for entry, original in originals.items():
            with (pages / entry.name).open("xb") as dest:
                dest.write(original)
            if read_regular(pages / entry.name, PROJECT_BYTES)[0] != original:
                raise ValueError("The staged copy could not be verified. Your originals are unchanged.")
        if source and (_check_pages(source) != files or
                       any(read_regular(entry, PROJECT_BYTES)[0] != data for entry, data in originals.items())):
            raise ValueError("A project changed during the copy. Your originals are unchanged.")
        if (root / "projects").exists() or (root / "projects").is_symlink():
            raise ValueError("A different workspace appeared during the copy. Check the destination.")
        access.check_workspace_path(root)
        pages.rename(root / "projects")
    if files:
        print(f"Copied {len(files)} project files. The originals are unchanged.")
    print(f"Task Zen workspace\n{root}")


def profile(root: Path) -> Path:
    _check_pages(root)
    root = root.resolve(strict=True)
    local = access.profile_home(root)
    backups = local / "backups"
    require_directory(backups)
    backups.mkdir(mode=0o700, exist_ok=True)
    config = local / "config.yaml"
    if config.is_symlink():
        raise ValueError("Choose an ordinary local profile.")
    values = {"data_dir": str(root), "backup_dir": str(local / "backups")}
    prefs = {**values, "dashboard_auto_refresh": True, "dashboard_refresh_interval": 15}
    if config.exists():
        saved = yaml.safe_load(read_regular(config, 1024 * 1024)[0].decode("utf-8"))
        if not isinstance(saved, dict) or saved.get("data_dir") != str(root):
            raise ValueError(f"This profile no longer points to the selected folder. Check {config}.")
        if saved.get("task_zen") is True:
            return config
        if saved != values:
            prefs = saved
    with tempfile.NamedTemporaryFile("w", dir=local, encoding="utf-8", delete=False) as output:
        temp = Path(output.name)
        try:
            yaml.safe_dump({**prefs, "task_zen": True}, output)
            output.close()
            temp.replace(config)
        finally:
            temp.unlink(missing_ok=True)
    return config


def main() -> None:
    args = sys.argv[1:]
    if _show_help(args):
        return
    if args == ["--version"]:
        from . import __version__

        print(f"todo-zen, version {__version__}")
        return
    if args[:1] == ["open"]:
        from .cli.companion import open_app

        open_app.main(args=args[1:], prog_name="todo-zen open")
        return

    local = args[:1] == ["--local"]
    if local:
        args = args[1:]
        root = Path.home() / "Library/Application Support/Task Zen/Local"
    else:
        root = Path(os.environ.get("TASK_ZEN_DIR") or Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Task Zen")
    os.umask(0o077)
    try:
        if not root.is_absolute() or any(ch in str(root) for ch in "\r\n"):
            raise ValueError("Use an absolute folder path on one line.")
        access.check_workspace_path(root)
        if local:
            # The spawned MCP client must reopen the folder selected with --local.
            os.environ["TASK_ZEN_DIR"] = str(root)
            require_directory(root.parent)
            root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not root.exists() and args[:1] not in (["--init"], ["--copy-from"]):
                (root / "projects").mkdir(mode=0o700, parents=True, exist_ok=True)
        if args[:1] in (["--init"], ["--copy-from"]):
            if args == ["--init"]:
                return _new(root, None)
            if len(args) == 2 and args[0] == "--copy-from":
                return _new(root, Path(args[1]).expanduser())
            raise ValueError("Use --init on its own or --copy-from followed by a workspace path.")
        if any(arg == "--config" or arg.startswith("--config=") for arg in args):
            raise ValueError("todo-zen selects its own profile. Use todo for other profiles.")
        config = profile(root)
    except TodoCliError as error:
        raise SystemExit(f"todo-zen: {error}\n{error.suggestion or ''}\nFor a separate local workspace use todo-zen --local tui.")
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise SystemExit(f"todo-zen: {error}") from error

    from .cli import main as cli

    cli(args=["--config", str(config), *args], prog_name="todo-zen")
