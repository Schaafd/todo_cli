"""Read-only projections of one Task Zen snapshot. No external calendars or files."""

import csv
import io
import json
from collections import Counter
from datetime import date, datetime, time, timedelta
from graphlib import CycleError, TopologicalSorter
from typing import Literal

from ..domain import Todo
from ..domain.schedule import alarm_instant, local_instant, read_schedule
from ..utils.datetime import ensure_aware
from .task_tools import Data, WorkspaceTasks, summary, task_data


def remaining(task: Todo) -> int | None:
    if not task.time_estimate or task.time_estimate <= 0:
        return None
    return max(0, task.time_estimate - task.time_spent)


def _completed_ids(rows: list[Todo]) -> set[int]:
    counts = Counter(t.id for t in rows)
    return {t.id for t in rows if t.completed and counts[t.id] == 1}


def what_fits(rows: list[Todo], minutes: int = 30, energy: str = "any", *,
              project: str | None = None, now: datetime | None = None) -> list[Todo]:
    """The current project limits suggestions. Resolve prerequisites in the entire workspace."""
    import heapq
    from ..domain import TodoStatus
    from ..presentation import agenda_key

    if not 5 <= minutes <= 180 or energy not in ("any", "low", "medium", "high"):
        raise ValueError("Choose 5 to 180 minutes and any, low, medium or high energy.")
    instant = ensure_aware(now) if now else datetime.now().astimezone()
    today = instant.date()
    complete = _completed_ids(rows)
    eligible = (
        t for t in rows
        if t.is_open() and t.status != TodoStatus.BLOCKED and (not project or t.project == project)
        and (remaining(t) or 0) <= minutes and (energy == "any" or (t.energy_level or "medium") == energy)
        and (not t.defer_until or t.defer_until <= instant)
        and (not t.start_date or t.start_date.date() <= today)
        and complete.issuperset(t.depends_on)
    )
    return heapq.nsmallest(4, eligible, key=agenda_key)


def week_ahead(rows: list[Todo], today: date, *, workspace: list[Todo] | None = None) -> list[Data]:
    """The seven local days after today, exactly like the Apple Week ahead screen."""
    complete = _completed_ids(rows if workspace is None else workspace)
    dates = [today + timedelta(days=n) for n in range(1, 8)]
    days: dict[date, Data] = {
        day: {"day": day.isoformat(), "open": 0, "minutes": 0, "blocked": 0, "unestimated": 0}
        for day in dates
    }
    for task in rows:
        if not task.due_date or not task.is_open():
            continue
        row = days.get(task.due_date.date())
        if row:
            left = remaining(task)
            row["open"] += 1
            row["minutes"] += left or 0
            row["unestimated"] += int(left is None)
            row["blocked"] += int(task.status.value == "blocked" or not complete.issuperset(task.depends_on))
    return list(days.values())


def agenda(rows: list[Todo], start: date, days: int, offset: int, limit: int) -> Data:
    """Include an alert in its own local day even when the deadline falls after the window."""
    end = start + timedelta(days=days - 1)
    events: list[Data] = []
    for task in rows:
        if task.due_date is None:
            continue
        day = task.due_date.date()
        if day < start or (day - end).days > 7:
            continue  # The longest alert preset is a calendar week.
        clock, lead = read_schedule(task)
        instant = None
        if clock:
            try:
                instant = local_instant(datetime.combine(day, time.fromisoformat(clock)))
                clock = instant.astimezone().strftime("%H:%M")
            except (OverflowError, OSError, ValueError):
                pass  # Keep the deadline visible if this local date cannot be represented.
        item = {"task_id": task.id, "text": task.text, "project": task.project, "due_date": day.isoformat()}
        if start <= day <= end:
            events.append({**item, "day": day.isoformat(), "time": clock, "kind": "due", "on_time_alert": lead == 0})
        if instant and lead:
            try:
                alert = alarm_instant(instant, lead).astimezone()
            except (OverflowError, OSError, ValueError):
                continue
            if start <= alert.date() <= end:
                events.append(
                    {
                        **item,
                        "kind": "alert",
                        "day": alert.date().isoformat(),
                        "time": alert.strftime("%H:%M"),
                        "lead_minutes": lead,
                    }
                )
    events.sort(key=lambda item: (item["day"], item["time"] or "", item["task_id"]))
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "total": len(events),
        "events": events[offset : offset + limit],
        "next_offset": offset + limit if offset + limit < len(events) else None,
    }


def insights(rows: list[Todo], days: int) -> Data:
    """Calendar-day activity from task timestamps, independent of the CLI analytics cache."""
    today = date.today()
    first = today - timedelta(days=days - 1)
    created: Counter[date] = Counter()
    closed: Counter[date] = Counter()
    due: Counter[date] = Counter()
    for task in rows:
        created[ensure_aware(task.created).astimezone().date()] += 1
        if task.completed and task.completed_date:
            closed[ensure_aware(task.completed_date).astimezone().date()] += 1
        if task.is_open() and task.due_date:
            due[task.due_date.date()] += 1
    activity = [
        {"day": day.isoformat(), "created": created[day], "completed": closed[day], "still_due": due[day]}
        for day in (first + timedelta(days=i) for i in range(days))
    ]
    return {
        "current": summary(rows),
        "activity": activity,
        "created": sum(row["created"] for row in activity),
        "completed": sum(row["completed"] for row in activity),
        "undated_open": sum(t.is_open() and t.due_date is None for t in rows),
        "deferred_open": sum(t.is_open() and t.is_deferred() for t in rows),
    }


def health(data: WorkspaceTasks) -> Data:
    """Describe inconsistent IDs and links without exposing raw provider data."""
    issues: list[Data] = [{"id": key, "problem": "duplicate"} for key in sorted(data.duplicates)]
    for task in data.tasks:
        if task.parent_id is not None:
            parent = data.index.get(task.parent_id)
            if parent is None or parent.project != task.project:
                issues.append({"id": task.id, "problem": "missing or cross-project parent", "related": task.parent_id})
        for field, inverse in (("depends_on", "blocks"), ("blocks", "depends_on")):
            for key in getattr(task, field):
                other = data.index.get(key)
                if not other or task.id not in getattr(other, inverse):
                    issues.append({"id": task.id, "problem": f"broken {field} link", "related": key})
    if not data.duplicates:
        for label, graph in (
            ("dependency", {t.id: t.depends_on for t in data.tasks}),
            ("subtask", {t.id: [t.parent_id] if t.parent_id is not None else [] for t in data.tasks}),
        ):
            try:
                TopologicalSorter(graph).prepare()
            except CycleError as exc:
                issues.append({"problem": f"{label} cycle", "tasks": exc.args[1][:100]})
    return {
        "projects": len(data.projects),
        "tasks": len(data.tasks),
        "ok": not issues,
        "issue_count": len(issues),
        "issues": issues[:100],
    }


def export_rows(rows: list[Todo], format: Literal["csv", "json", "checklist"]) -> str:
    """Return content directly to the caller. Never accept an output path."""
    if format == "json":
        return json.dumps([task_data(t, detail=True) for t in rows], ensure_ascii=False)
    if format == "checklist":
        return "\n".join(
            f"- [{'x' if t.completed else ' '}] {t.text} (#{t.id}, {t.project}, {t.status.value})" for t in rows
        )
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "text", "project", "status", "priority", "due_date", "due_time", "reminder_minutes"])

    def cell(text: str) -> str:
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) else text

    for task in rows:
        day = task.due_date.date().isoformat() if task.due_date else ""
        writer.writerow(
            [
                task.id,
                cell(task.text),
                cell(task.project),
                task.status.value,
                task.priority.value,
                day,
                *read_schedule(task),
            ]
        )
    return output.getvalue()
