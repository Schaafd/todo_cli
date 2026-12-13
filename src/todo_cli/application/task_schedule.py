"""Project the shared task schedule into both REST APIs without exposing sync identifiers."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from ..domain.order import ORDER, manual_key
from ..domain.schedule import PRESETS, next_due, parse_clock, read_schedule, set_schedule
from ..domain.todo import Todo
from ..utils.datetime import ensure_aware

SCHEDULE_FIELDS = frozenset({"due_date", "due_time", "reminder_minutes"})


def schedule_response(task: Todo) -> dict[str, Any]:
    """Leave ordinary legacy responses unchanged. Never export the whole custom field map."""
    fields: dict[str, Any] = {}
    clock, minutes = read_schedule(task)
    if clock:
        fields.update(due_time=clock, reminder_minutes=minutes)
    if ORDER in task.custom_fields:
        fields["manual_order"] = manual_key(task)[0]
    if task.parent_id is not None:
        fields["parent_id"] = task.parent_id
    return fields


def update_schedule(task: Todo, changes: Mapping[str, Any]) -> None:
    """Missing keys preserve existing values. Explicit null clears that part of the schedule."""
    if SCHEDULE_FIELDS.isdisjoint(changes):
        return
    clock, minutes = read_schedule(task)
    due = changes.get("due_date", task.due_date)
    if isinstance(due, str):
        try:
            due = datetime.fromisoformat(due) if due else None
        except ValueError as exc:
            raise ValueError("Use an ISO date or timestamp.") from exc
    if due is None and "due_date" in changes:
        if changes.get("due_time") or changes.get("reminder_minutes") is not None:
            raise ValueError("A time or reminder needs a due date.")
        clock = None
    if "due_time" in changes:
        if not clock:
            minutes = 0
        clock = parse_clock(changes["due_time"]) if changes["due_time"] is not None else None
    if "reminder_minutes" in changes:
        minutes = changes["reminder_minutes"]
        if minutes is not None:
            if not clock:
                raise ValueError("Choose a due time before setting an alert.")
            if type(minutes) is not int or minutes not in PRESETS.values():
                raise ValueError("Choose a supported reminder offset.")
    task.due_date = next_due(clock) if clock and due is None else ensure_aware(due)
    set_schedule(task, clock, minutes)
