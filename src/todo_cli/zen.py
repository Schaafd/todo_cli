"""The todo-zen entry point runs the same CLI in an isolated iCloud Drive profile."""

import hashlib
import os
import sys
import tempfile
from pathlib import Path

import yaml

HELP = """todo-zen --init                 Create an empty Task Zen folder in iCloud Drive
todo-zen --copy-from ~/.todo    Copy project Markdown once into a NEW folder
todo-zen tui                    Open the shared dashboard
todo-zen mcp --print-config     Connect a local MCP client to this folder
todo-zen spotlight install      Install Task Zen Search on this Mac
todo-zen info                   Check which folder is active
todo-zen COMMAND ...            Use any todo command in that folder

Choose this same folder in Task Zen → Sync & backup. Use todo --help for commands.
To use another location set TASK_ZEN_DIR to an absolute folder path."""


def _check_pages(folder: Path) -> list[Path]:
    pages = folder / "projects"
    if folder.is_symlink() or not pages.is_dir() or pages.is_symlink():
        raise ValueError(f"Cannot open {pages}. Check iCloud Drive, or start fresh with --init.")
    if any(pages.glob("*.md.icloud")):
        raise ValueError("Choose Keep Downloaded for this workspace in Finder, then retry.")
    files = sorted(pages.glob("*.md"))
    if any(page.is_symlink() or not page.is_file() for page in files):
        raise ValueError("Project files must be ordinary Markdown files.")
    return files


def _new(root: Path, source: Path | None) -> None:
    if root.exists() or root.is_symlink():
        raise ValueError("The destination already exists. Nothing copied. Use todo-zen info to check it.")
    if not root.parent.is_dir():
        raise ValueError("The parent folder is unavailable. Check iCloud Drive or TASK_ZEN_DIR.")
    files = _check_pages(source) if source else []
    if source and (not files or any(not entry.stat().st_size for entry in files)):
        raise ValueError("Choose a workspace with downloaded, nonempty project Markdown.")
    root.mkdir()
    pages = root / "projects"
    pages.mkdir()
    for entry in files:
        original = entry.read_bytes()
        with (pages / entry.name).open("xb") as dest:
            dest.write(original)
        if entry.read_bytes() != original or (pages / entry.name).read_bytes() != original:
            raise ValueError(f"Copy incomplete. Inspect {root} before connecting.")
    if files:
        print(f"Copied {len(files)} project files. The originals are unchanged.")
    print(f"Choose this folder in Task Zen → Sync & backup\n{root}")


def profile(root: Path) -> Path:
    _check_pages(root)
    root = root.resolve(strict=True)
    key = hashlib.sha256(str(root).encode()).hexdigest()
    local = Path.home() / "Library/Application Support/Task Zen/CLI" / key
    local.mkdir(parents=True, exist_ok=True)
    config = local / "config.yaml"
    if config.is_symlink():
        raise ValueError("Choose an ordinary local profile.")
    values = {"data_dir": str(root), "backup_dir": str(local / "backups")}
    if config.exists():
        saved = yaml.safe_load(config.read_text(encoding="utf-8"))
        if not isinstance(saved, dict) or saved.get("data_dir") != str(root):
            raise ValueError(f"This profile no longer points to the selected folder. Check {config}.")
        # The original standalone launcher generated just these two paths.
        # Upgrade that exact profile, leaving explicit user preferences alone.
        if saved != values:
            return config
    with tempfile.NamedTemporaryFile("w", dir=local, encoding="utf-8", delete=False) as output:
        temp = Path(output.name)
        try:
            yaml.safe_dump({**values, "dashboard_auto_refresh": True, "dashboard_refresh_interval": 15}, output)
            output.close()
            temp.replace(config)
        finally:
            temp.unlink(missing_ok=True)
    return config


def main() -> None:
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(HELP)
        return
    if args == ["--version"]:
        from . import __version__

        print(f"todo-zen, version {__version__}")
        return
    root = Path(os.environ.get("TASK_ZEN_DIR") or Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Task Zen")
    os.umask(0o077)
    try:
        if not root.is_absolute() or any(ch in str(root) for ch in "\r\n"):
            raise ValueError("Use an absolute folder path on one line.")
        if args[:1] in (["--init"], ["--copy-from"]):
            if args == ["--init"]:
                return _new(root, None)
            if len(args) == 2 and args[0] == "--copy-from":
                return _new(root, Path(args[1]).expanduser())
            raise ValueError("Use --init on its own or --copy-from followed by a workspace path.")
        if any(arg == "--config" or arg.startswith("--config=") for arg in args):
            raise ValueError("todo-zen selects its own profile. Use todo for other profiles.")
        config = profile(root)
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise SystemExit(f"todo-zen: {error}") from error

    from .cli import main as cli

    cli(args=["--config", str(config), *args], prog_name="todo-zen")
