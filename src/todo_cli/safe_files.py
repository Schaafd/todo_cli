"""Bounded reads for files that can be shared with another device."""

from __future__ import annotations

import os
import stat
from pathlib import Path

# Match the exchange limits used by the Apple clients.
PROJECT_BYTES = 16 * 1024 * 1024
WORKSPACE_BYTES = 64 * 1024 * 1024
MAX_TASKS = 50_000


def require_directory(path: Path) -> os.stat_result | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Choose a regular folder without links.")
    return info


def project_files(folder: Path) -> list[Path]:
    """List the same downloaded Markdown files on case-sensitive and insensitive volumes."""
    projects = []
    for entry in folder.iterdir():
        name = entry.name.lower()
        if name.endswith(".md.icloud"):
            raise ValueError("Choose Keep Downloaded for this workspace in Finder, then retry.")
        if not name.endswith(".md"):
            continue
        if entry.suffix != ".md" or entry.stem.strip() != entry.stem:
            raise ValueError("Use project names without surrounding spaces and a lowercase .md extension.")
        require_regular(entry)
        projects.append(entry)
    return sorted(projects)


def require_regular(path: Path, *, missing: bool = False) -> os.stat_result | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing:
            return None
        raise
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.is_symlink():
        raise ValueError("Choose a regular file without links.")
    return info


def read_regular(path: Path, limit: int) -> tuple[bytes, os.stat_result]:
    """Recheck the open descriptor. Never block on a pipe or follow a final link."""
    before = require_regular(path)
    if before is None:
        raise FileNotFoundError(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.path.samestat(before, info):
            raise ValueError("The file changed or is no longer a regular file.")
        if info.st_size > limit:
            raise ValueError(f"File exceeds the {limit:,} byte limit.")
        data = handle.read(limit + 1)
        after = os.fstat(handle.fileno())
        if (len(data) != info.st_size or after.st_nlink != 1 or after.st_size != info.st_size
                or after.st_mtime_ns != info.st_mtime_ns or not os.path.samestat(path.lstat(), info)):
            raise ValueError("The file changed while it was being read. Refresh and try again.")
        return data, after


def checked_database(path: Path, *, create: bool = False) -> Path:
    """Check the database and SQLite side files on each new connection."""
    path = Path(path)
    if str(path) == ":memory:":
        return path
    require_directory(path.parent)
    for suffix in ("", "-wal", "-journal", "-shm"):
        require_regular(path.with_name(path.name + suffix), missing=True)
    if create and not path.exists():
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            require_regular(path)
        else:
            os.close(descriptor)
    return path
