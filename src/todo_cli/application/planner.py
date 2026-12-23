"""Local-day workload planning shared by the dashboard, CLI and MCP.

Dates are calendar labels. Timed alerts use the computer's local time zone,
including DST transitions. Project filters limit changes, never reservations.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from ..core.errors import ValidationError
from ..domain import Priority, Todo, TodoStatus
from ..domain.schedule import alarm_instant, local_instant, read_schedule
from ..storage import Storage
from .task_set import TaskSet

DAY = timedelta(days=1)


@dataclass(frozen=True)
class Capacity:
    count: int = 5
    minutes: int = 240
    weekdays: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.count <= 50 or not 15 <= self.minutes <= 1_440:
            raise ValidationError("Choose 1–50 tasks and 15–1440 minutes a day.")


@dataclass
class Load:
    count: int = 0
    minutes: int = 0

    def add(self, minutes: int, delta: int = 1) -> None:
        self.count += delta
        self.minutes += minutes * delta

    def pressure(self, limit: Capacity, more: int = 0) -> float:
        return max((self.count + int(more > 0)) / limit.count, (self.minutes + more) / limit.minutes)


@dataclass
class Move:
    task: Todo
    target: date
    move_work: bool
    warnings: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return self.move_work or self.target != _day(self.task.due_date)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.task.id, "project": self.task.project, "title": self.task.text,
            "from": str(self.task.due_date.date()) if self.task.due_date else None,
            "to": str(self.target), "time": read_schedule(self.task)[0],
            "move_work_date": self.move_work, "warnings": list(self.warnings),
            "changed": self.changed,
        }


@dataclass
class Plan:
    moves: list[Move]
    loads: dict[date, Load]
    today: date
    scope: dict[str, Any]

    @property
    def revision(self) -> str:
        # Bind the review to full row content. A reused ID is not the same task.
        data = [str(self.today), [(move.as_dict(), move.task.to_dict()) for move in self.moves]]
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

    def preview(self) -> dict[str, Any]:
        return {
            "day": str(self.today), "moves": [m.as_dict() for m in self.moves],
            "changes": sum(m.changed for m in self.moves), "revision": self.revision,
        }


def _day(value: datetime | None) -> date | None:
    return value.date() if value else None


def _minutes(task: Todo) -> int:
    return 25 if task.time_estimate is None else max(1, task.time_estimate - task.time_spent)


def _fits_clock(task: Todo, target: date, now: datetime) -> tuple[bool, bool]:
    clock, lead = read_schedule(task)
    if not clock:
        return True, True
    due = datetime.combine(target, time.fromisoformat(clock))
    try:
        at = local_instant(due)
        if at.astimezone().replace(tzinfo=None) != due:
            return False, False  # Do not propose an unavailable clock time.
        current = now.astimezone(UTC)
        return at > current, lead is None or alarm_instant(at, lead) > current
    except (OverflowError, OSError, ValueError):
        return False, False


def overdue_at(task: Todo, now: datetime) -> bool:
    if not task.is_open() or not task.due_date:
        return False
    due = task.due_date.date()
    if due != now.date():
        return due < now.date()
    clock, _ = read_schedule(task)
    if not clock:
        return False
    try:
        return local_instant(datetime.combine(due, time.fromisoformat(clock))) <= now.astimezone(UTC)
    except (OverflowError, OSError, ValueError):
        return False


def _priority(task: Todo) -> tuple[Any, ...]:
    return (list(Priority).index(task.priority), not task.pinned, _day(task.due_date) or date.max,
            read_schedule(task)[0] or "~", task.id)


def _ordered(rows: dict[int, Todo]) -> list[Todo]:
    """Iterative dependency-first walk, including long lists imported from files."""
    finished: set[int] = set()
    active: set[int] = set()
    result: list[Todo] = []
    for task in sorted(rows.values(), key=_priority):
        stack = [(task, False)]
        while stack:
            item, leaving = stack.pop()
            if item.id in finished:
                continue
            if leaving:
                active.remove(item.id)
                finished.add(item.id)
                result.append(item)
            else:
                if item.id in active:
                    raise ValidationError(f"Check the dependency cycle on #{item.id}.")
                active.add(item.id)
                stack.append((item, True))
                stack.extend((rows[key], False) for key in reversed(item.depends_on) if key in rows)
    return result


def _choose(row: Todo, earliest: date, reserved: date | None, now: datetime,
            limit: Capacity, loads: dict[date, Load], cursor: dict[tuple[date, int], date]) -> date:
    amount = _minutes(row)
    key = (earliest, amount)
    target = earliest if reserved == earliest else cursor.get(key, earliest)
    considered = 0
    best: tuple[float, date] | None = None
    first = True
    # Once all occupied dates are full there must be space beyond them.
    # Leave room for a week of alert lead time and daylight saving changes.
    for _ in range((len(loads) + 21) * 2):
        if not limit.weekdays or target.weekday() < 5:
            load = loads.get(target, Load())
            fits = not load.count or load.pressure(limit, amount) <= 1
            if fits and first:
                if reserved != earliest:
                    cursor[key] = target
                first = False
            if fits and all(_fits_clock(row, target, now)):
                candidate = (load.pressure(limit) + 0.075 * considered, target)
                if best is None or candidate < best:
                    best = candidate
                if not load.count:
                    break
            considered += 1
        if (considered >= 7 and best is not None) or target == date.max:
            break
        target += DAY
    if best is None:
        raise ValidationError(f"No suitable date for #{row.id}. Choose a day or change its time.")
    return best[1]


def plan(rows: list[Todo], *, task_id: int | None = None, overdue: bool = False, project: str | None = None,
         start: date | None = None, fixed: bool = False, capacity: Capacity = Capacity(),
         now: datetime | None = None) -> Plan:
    """Prepare a preview without modifying any of the input rows."""
    now = now or datetime.now()
    today = now.date()
    start = start or today
    if (task_id is None) != overdue:
        raise ValidationError("Choose one task ID or all overdue tasks.")
    if start < today:
        raise ValidationError("Choose today or a future date.")
    index = {task.id: task for task in rows}
    if len(index) != len(rows):
        raise ValidationError("Resolve duplicate task IDs before rescheduling.")
    selected = {
        task.id: task for task in rows
        if task.is_open() and (not project or task.project == project)
        and (overdue_at(task, now) if overdue else task.id == task_id)
    }
    if not overdue and not selected:
        raise ValidationError("Choose an open task in this project.")
    loads: defaultdict[date, Load] = defaultdict(Load)
    for task in rows:
        if task.is_open() and task.id not in selected:
            for slot in {_day(task.due_date), _day(task.scheduled_date)}:
                if slot and slot >= today:
                    loads[slot].add(_minutes(task))
    reserved = {}
    for item in selected.values():
        day = _day(item.scheduled_date)
        if day and day >= today and day != _day(item.due_date):
            reserved[item.id] = day
            loads[day].add(_minutes(item))

    assigned: dict[int, date] = {}
    cursor: dict[tuple[date, int], date] = {}
    moves: list[Move] = []
    for task in _ordered(selected):
        amount = _minutes(task)
        separate = reserved.get(task.id)
        if separate:
            loads[separate].add(amount, -1)
        dependencies = [index[n] for n in task.depends_on if n in index and not index[n].completed]
        candidates = [start, separate, _day(task.start_date), _day(task.defer_until)]
        for other in dependencies:
            due = assigned.get(other.id) or _day(other.due_date)
            before, after = read_schedule(other)[0], read_schedule(task)[0]
            if due and before and after and before > after:
                if due == date.max:
                    raise ValidationError(f"Check the deadline on #{other.id}.")
                due += DAY
            candidates.append(due)
        earliest = max(d for d in candidates if d is not None)
        target = start if fixed else _choose(task, earliest, separate, now, capacity, loads, cursor)
        future, reminder = _fits_clock(task, target, now)
        if not future:
            raise ValidationError(f"The time for #{task.id} has passed or does not exist on that day.")
        work = _day(task.scheduled_date)
        move = Move(task, target, bool(work and not separate and work != target))
        if target < earliest:
            move.warnings.append("Earlier than planned work, a start date or a dependency.")
        if task.status == TodoStatus.BLOCKED or dependencies:
            move.warnings.append("Check blocked work or dependencies.")
        if not reminder:
            move.warnings.append("The reminder time has passed.")
        assigned[task.id] = target
        loads[target].add(amount)
        if separate and separate != target:
            loads[separate].add(amount)
        moves.append(move)
    for move in moves:
        if loads[move.target].pressure(capacity) > 1:
            move.warnings.append("Above your daily limit.")
    return Plan(moves, dict(loads), today, {"task_id": task_id, "overdue": overdue, "start": start,
                                                "fixed": fixed, "project": project, "capacity": capacity})


def apply(storage: Storage, review: Plan, *, now: datetime | None = None) -> int:
    """Never keep a write lock while someone is looking at the preview."""
    with storage.transaction():
        data = TaskSet(storage)
        fresh = plan(data.tasks, now=now, **review.scope)
        if fresh.revision != review.revision:
            raise ValidationError("The tasks, workload or time changed. Review a fresh plan before saving.")
        changed = 0
        for move in fresh.moves:
            if move.changed:
                task = move.task
                data.editing(task)
                task.due_date = datetime.combine(move.target, time.min, UTC)
                if move.move_work:
                    task.scheduled_date = task.due_date
                changed += 1
        data.save()
        return changed
