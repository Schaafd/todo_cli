"""Advance Task Zen-managed repeats in the same transaction as completion."""

import calendar
from copy import deepcopy
from datetime import UTC, date, datetime, time, timedelta

from ..core.errors import TaskNotFoundError, ValidationError
from ..domain import Project, Todo
from ..services.operation_history import OperationHistory, OperationRecord
from ..storage import Storage
from ..utils.datetime import now_utc

RULES = ("daily", "weekdays", "weekly", "monthly", "yearly")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def next_date(rule: str, day: date) -> date | None:
    """Use local calendar days, including the last valid day of a shorter month."""
    name = rule.casefold()
    if name in {"monthly", "yearly"}:
        offset = day.month - 1 + (1 if name == "monthly" else 12)
        year, month = day.year + offset // 12, offset % 12 + 1
        return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
    if name.startswith("weekly:") and name[7:] in DAYS:
        delta = (DAYS.index(name[7:]) - day.weekday()) % 7 or 7
    elif name == "weekdays":
        delta = {4: 3, 5: 2}.get(day.weekday(), 1)
    elif name in {"daily", "weekly"}:
        delta = 1 if name == "daily" else 7
    else:
        return None
    return day + timedelta(days=delta)


def _advance(previous: Todo) -> Todo | None:
    fields = previous.custom_fields
    if (not previous.completed or previous.archived or not previous.recurrence
            or previous.parent_recurring_id is not None or previous.recurring_template
            or fields.get("zenManagedRepeat") is not True or fields.get("zenNextID") is not None):
        return None
    try:
        due = previous.due_date
        source = due.date() if due else date.today()
        day = next_date(previous.recurrence, source)
        if day is None:
            return None
        successor = deepcopy(previous)
        successor.reopen()
        successor.time_spent = 0
        successor.children, successor.depends_on, successor.blocks = [], [], []
        successor.created = successor.modified = now_utc()
        successor.recurrence_count = min(1_000_000, max(0, int(previous.recurrence_count))) + 1
        if due:
            for key in ("start_date", "scheduled_date", "defer_until"):
                if old := getattr(previous, key):
                    setattr(successor, key, old + (day - source))
        successor.due_date = datetime.combine(day, time(), UTC)
        successor.custom_fields.pop("zenReminder", None)
        return successor
    except (OverflowError, ValueError, TypeError, AttributeError) as exc:
        raise ValidationError("Check the repeat rule and date before completing this task.") from exc


def save_changes(
    storage: Storage, projects: dict[str, tuple[Project, list[Todo]]], changes: list[OperationRecord]
) -> None:
    """Called under storage.transaction(). A single Undo also removes any new occurrences."""
    completing = [r for r in changes if r.after and r.before and r.after.get("completed")
                  and not r.before.get("completed") and r.after.get("recurrence")]
    continuing: set[tuple[str, int, int]] = set()
    if completing:
        index = {(name, t.id): t for name, (_, rows) in projects.items() for t in rows}
        new_id = 0
        for record in completing:
            assert record.after_project and record.before
            current = index[record.after_project, record.todo_id]
            successor = _advance(current)
            if successor is None:
                continue
            if not new_id:
                new_id = max(storage.get_next_todo_id(), max(i for _, i in index) + 1)
            if new_id > 2_147_483_647:
                raise ValidationError("No more task IDs are available for repeats.")
            successor.id = new_id
            new_id += 1
            if (successor.parent_id is not None and record.before.get("parent_id") == successor.parent_id
                    and record.before_project == successor.project):
                continuing.add((successor.project, successor.id, successor.parent_id))
            current.custom_fields["zenNextID"] = successor.id
            record.after = current.to_dict()
            projects[successor.project][1].append(successor)
            changes.append(OperationRecord.create("add", todo_id=successor.id, after=successor))
    with storage._continuing_links(continuing):
        for name in sorted(projects):
            storage.save_project(*projects[name])
    OperationHistory(storage.config).append_batch(changes)


def set_rule(store: Storage, task_id: int, project: str | None, rule: str, expected: Todo | None = None) -> None:
    """Edit a single repeat, leaving the independent template scheduler alone."""
    with store.transaction():
        found = store.find_task(task_id, project)
        if not found:
            raise TaskNotFoundError(task_id, project=project)
        obj, rows, task = found
        if expected is not None and task != expected:
            raise ValidationError("Task changed. Reload it before changing its repeat.")
        if task.parent_recurring_id is not None or task.recurring_template:
            raise ValidationError("Use the recurring tools to edit a template.")
        if rule not in (*RULES, "off"):
            raise ValidationError("Choose daily, weekdays, weekly, monthly, yearly or off.")
        if task.custom_fields.get("zenNextID") is not None:
            raise ValidationError("Change the repeat on the latest occurrence.")
        before = deepcopy(task)
        if rule == "off":
            task.recurrence = None
            task.custom_fields.pop("zenManagedRepeat", None)
        else:
            task.recurrence = rule
            task.custom_fields["zenManagedRepeat"] = True
        if before == task:
            return
        task.modified = now_utc()
        save_changes(store, {obj.name: (obj, rows)}, [
            OperationRecord.create("edit", todo_id=task.id, before=before, after=task)
        ])
