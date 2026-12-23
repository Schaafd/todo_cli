"""Create portable copies and one-off calendar events. No network or account required."""

from __future__ import annotations

import os
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4

from ..core.errors import ValidationError
from ..domain import Todo
from ..domain.schedule import local_instant, read_schedule
from ..safe_files import require_directory
from . import transfer

EXTENSIONS = (".json", ".csv", ".tsv", ".md", ".txt", ".ics")


def create_copy(path: Path, text: str) -> None:
    """Create a new private file exclusively. Never replace an existing calendar or symlink."""
    parent = path.parent
    require_directory(parent)
    if not parent.is_dir():
        raise ValidationError("Choose an existing folder first.")
    payload = text.encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(descriptor)
    except OSError:
        if os.path.samestat(os.fstat(descriptor), path.lstat()):
            path.unlink()
        raise
    finally:
        os.close(descriptor)


def copy(rows: list[Todo], extension: str) -> str:
    from ..services.export import ExportFormat, ExportManager

    if not rows:
        raise ValidationError("There are no tasks to export in this project.")
    if extension not in EXTENSIONS:
        raise ValidationError("Choose a file ending in " + ", ".join(EXTENSIONS))
    tasks = [transfer.portable(row) for row in rows]
    if extension in (".txt", ".md"):
        return transfer.checklist(tasks, plain=extension == ".txt")
    kind = ExportFormat.ICAL if extension == ".ics" else ExportFormat(extension[1:])
    return ExportManager().export_todos(tasks, kind, include_metadata=True, include_completed=True, portable=True)


def next_half_hour(local: datetime) -> datetime:
    """Round on the local clock and advance in real minutes across a clock change."""
    minute = local.replace(second=0, microsecond=0).astimezone(UTC)
    return minute + timedelta(minutes=30 - local.minute % 30)


def event(task: Todo, *, now: datetime | None = None) -> str:
    """Match the Apple editor. Prefer the scheduled day, then due, then next half-hour."""
    from icalendar import Calendar, Event

    local = (now or datetime.now()).astimezone()
    stamp = local.astimezone(UTC)
    start = next_half_hour(local)
    clock, _ = read_schedule(task)
    day = next((day.date() for day in (task.scheduled_date, task.due_date) if day and day.date() >= local.date()), None)
    if day is not None:
        wall = datetime.combine(day, time.fromisoformat(clock or "09:00"))
        try:
            candidate = local_instant(wall)
        except (OSError, OverflowError, ValueError) as exc:
            raise ValidationError("Choose a valid local time for the event.") from exc
        if candidate > stamp:
            start = candidate
    remaining = max((task.time_estimate or 0) - (task.time_spent or 0), 0)
    calendar, entry = Calendar(), Event()
    calendar.add("prodid", "-//Task Zen//Calendar//EN")
    calendar.add("version", "2.0")
    entry.add("uid", str(uuid4()) + "@taskzen.local")
    entry.add("summary", task.text)
    entry.add("dtstamp", stamp)
    entry.add("dtstart", start)
    entry.add("dtend", start + timedelta(minutes=min(remaining or 30, 1440)))
    calendar.add_component(entry)
    return calendar.to_ical().decode("utf-8")
