"""Workspace safety and local profiles shared by the free Terminal clients.

Only project files belong in a shared folder. The private beta also confines
every invocation, including child processes, to its own practice workspace.
"""

from __future__ import annotations

import hashlib
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING
from unicodedata import normalize

from .core.errors import ValidationError
from .safe_files import require_directory

if TYPE_CHECKING:
    from .config import ConfigModel


class TerminalClient:
    client_name = "task-zen"
    search_name = "Task Zen Search"

    def client_command(self) -> tuple[Path, list[str]] | None:
        """A private distribution can pin companion processes to its own launcher."""
        return None

    def check_scope(self, root: Path) -> None:
        """The regular commands work with any user-selected workspace."""


client = TerminalClient()


def check_workspace_path(path: Path) -> None:
    client.check_scope(path)


def in_icloud(root: Path) -> bool:
    """Recognize Apple's container even when configured through a Finder alias path."""
    home = Path.home()
    roots: tuple[Path, ...] = (home / "Library/Mobile Documents", home / "Library/CloudStorage/iCloud Drive")
    try:
        candidates = (root.expanduser().absolute(), root.expanduser().resolve())
        roots = (*roots, *(folder.resolve() for folder in roots))
    except (OSError, RuntimeError):
        raise ValidationError("Can’t verify the workspace path. Choose a folder without file links.") from None
    for candidate in candidates:
        if any(candidate.is_relative_to(folder) for folder in roots):
            return True
        parts = [part.casefold() for part in candidate.parts]
        if "com~apple~clouddocs" in parts or any(
            pair in {("library", "mobile documents"), ("cloudstorage", "icloud drive")}
            for pair in pairwise(parts)
        ):
            return True
    return False


def _profile_path(path: Path) -> Path:
    # resolve() can preserve the caller's case and Unicode spelling on macOS.
    # Use this only for classifying the location, never to open or write a file.
    return Path(normalize("NFC", str(path)).casefold())


def uses_private_profile(config: ConfigModel) -> bool:
    client.check_scope(Path(config.data_dir))
    path = Path(config.data_dir)
    if getattr(config, "task_zen", False) is True or in_icloud(path):
        return True
    local = Path.home() / "Library/Application Support/Task Zen/Local"
    try:
        path = path.expanduser()
        return (_profile_path(path.absolute()).is_relative_to(_profile_path(local))
                or _profile_path(path.resolve()).is_relative_to(_profile_path(local.resolve())))
    except (OSError, RuntimeError):
        raise ValidationError("Can’t verify the workspace path. Choose a folder without file links.") from None


def profile_home(root: Path) -> Path:
    """Keep per-device settings, identity and undo outside folders shared with other people."""
    key = hashlib.sha256(str(root.expanduser().resolve()).encode()).hexdigest()
    profile = Path.home() / "Library/Application Support/Task Zen/CLI" / key
    for folder in (profile.parent.parent, profile.parent, profile):
        require_directory(folder)
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    return profile


def device_state(config: ConfigModel) -> Path:
    root = Path(config.data_dir)
    return profile_home(root) if uses_private_profile(config) else root
