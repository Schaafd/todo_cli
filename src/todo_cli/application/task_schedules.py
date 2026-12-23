"""The terminal's recurring templates, separate from Task Zen's repeat-on-completion rules."""

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from ..access import device_state
from ..core.errors import ValidationError
from ..domain import Todo
from ..domain.recurring import RecurrenceParser, RecurringTask, RecurringTaskManager
from ..validation import validate_task_text
from .task_tools import Data, WorkspaceTasks, project_key


def describe(schedule: RecurringTask) -> Data:
    pattern = schedule.pattern
    return {
        "schedule_id": schedule.id,
        "text": schedule.template.text,
        "project": schedule.template.project,
        "pattern": schedule.template.recurrence,
        "frequency": pattern.type.value,
        "interval": pattern.interval,
        "weekdays": pattern.days_of_week,
        "month_days": pattern.days_of_month,
        "active": schedule.active,
        "occurrences": schedule.occurrence_count,
        "max_occurrences": pattern.max_occurrences,
        "through": pattern.end_date.date().isoformat() if pattern.end_date else None,
        "next_due": schedule.next_due.date().isoformat() if schedule.active and schedule.next_due else None,
    }


def create(
    data: WorkspaceTasks, text: str, pattern: str, project: str | None, maximum: int | None, through: date | None
) -> Data:
    config = data.storage.config
    template = Todo(0, validate_task_text(text), project=project_key(project or config.default_project))
    data.project(template.project, create=True)
    rule = RecurrenceParser.parse(pattern)
    if not rule:
        raise ValidationError("Try daily, every 2 weeks, weekdays, every Monday, monthly or yearly.")
    rule.max_occurrences = maximum
    if through:
        rule.end_date = datetime.combine(through, datetime.min.time())
    manager = RecurringTaskManager(str(device_state(config)))
    return describe(manager.create_recurring_task(template, rule))


def change(
    manager: RecurringTaskManager, schedule_id: str, action: Literal["pause", "resume", "delete"], expected_text: str
) -> Data:
    schedule = manager.get_recurring_task(schedule_id)
    if not schedule or schedule.template.text != expected_text:
        raise ValidationError("Read the schedules again. Use the exact schedule ID and title.")
    if action == "delete":
        manager.delete_recurring_task(schedule_id)
        return {"removed": schedule_id}
    if action == "resume":
        rule = schedule.pattern
        if (
            not schedule.next_due
            or (rule.max_occurrences and schedule.occurrence_count >= rule.max_occurrences)
            or (rule.end_date and schedule.next_due.date() > rule.end_date.date())
        ):
            raise ValidationError("This schedule has ended.")
        manager.resume_recurring_task(schedule_id)
    else:
        manager.pause_recurring_task(schedule_id)
    return describe(schedule)


def occurrences(data: WorkspaceTasks, days: int, *, review: str | None = None) -> Data:
    """Preview or apply exactly the same bounded batch. The CLI also shares this cursor."""
    manager = RecurringTaskManager(str(device_state(data.storage.config)))
    until = datetime.now() + timedelta(days=days)
    tasks = manager.generate_due_tasks(until, limit=100)
    rows = []
    for task in tasks:
        data.project(task.project, create=True)
        rows.append(
            {
                "schedule_id": task.parent_recurring_id,
                "occurrence": task.recurrence_count,
                "text": task.text,
                "project": task.project,
                "due_date": task.due_date.date().isoformat() if task.due_date else None,
            }
        )
    token = None
    if rows:
        digest = hashlib.sha256(Path(manager.recurring_file).read_bytes())
        digest.update(json.dumps([until.date().isoformat(), rows], sort_keys=True).encode())
        token = digest.hexdigest()
    if review is None:
        return {"preview": rows, "review": token, "days": days, "through": until.date().isoformat()}
    if not token or token != review:
        raise ValidationError("The schedule preview is missing or has changed. Preview the batch again.")
    touched = set()
    for task in tasks:
        task.id = data.next_id
        data.next_id += 1
        data.projects[task.project][1].append(task)
        touched.add(task.project)
    # As in 'todo recurring generate', commit the cursor last. A failed
    # cursor write rolls back project files via the outer storage transaction.
    for name in sorted(touched):
        data.storage.save_project(*data.projects[name])
    manager.save()
    return {"created": [task.id for task in tasks], "count": len(tasks)}
