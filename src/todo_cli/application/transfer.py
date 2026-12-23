"""Bounded, portable task files. File input can add tasks, never configure the app."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from copy import deepcopy
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any

from .. import access
from ..core.errors import ValidationError
from ..domain import Todo
from ..domain.schedule import ALERT, PRESETS, TIME, parse_clock, read_schedule, set_schedule
from ..safe_files import read_regular
from ..storage import TodoMarkdownFormat
from ..validation import UNSAFE_DISPLAY, validate_task_text
from .task_tools import WorkspaceTasks, project_key

LIMIT = 10 * 1024 * 1024
ROW_LIMIT = 10_000
PORTABLE = {"zenTitleStyle", "zenBodyStyle", "zenManagedRepeat", "zenNextID", "zenUseDescription", "zenOrder", TIME, ALERT}
DATES = {"due_date", "completed_date", "start_date", "scheduled_date", "created", "modified", "defer_until"}
LISTS = {"tags", "notes", "assignees", "context", "stakeholders", "waiting_for"}
TEXT = {"description", "url", "location", "recurrence", "effort", "energy_level", "created_by", "completed_by", "delegated_to"}
ALIASES = {
    "title": "text", "task": "text", "name": "text", "content": "text", "done": "completed",
    "is_completed": "completed", "is_done": "completed", "due": "due_date", "date": "due_date",
    "deadline": "due_date", "duedate": "due_date", "time": "due_time", "duetime": "due_time",
    "alert_minutes": "reminder_minutes", "reminder": "reminder_minutes", "completed_on": "completed_date",
    "completed_at": "completed_date", "list": "project", "labels": "tags", "note": "notes", "parent": "parent_id",
    "dependencies": "depends_on",
}
CHECK = re.compile(r"^(?:[-*] +)?\[([ xX/!\-])\] +(.+)$")
STATUS = {"x": "completed", "!": "blocked", " ": "pending", "/": "in_progress", "-": "cancelled"}


def _key(raw: str) -> str:
    key = raw.strip().lower().replace("-", "_").replace(" ", "_")
    return ALIASES.get(key, key)


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated JSON field")
    return obj


def _spreadsheet(text: str, ext: str) -> Iterator[dict[str, Any]]:
    first = text.partition("\n")[0]
    sep = "\t" if ext == ".tsv" or "\t" in first else ";" if "," not in first and ";" in first else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)
    headers = [_key(key) for key in next(reader, [])]
    if "text" not in headers or "" in headers or len(set(headers)) != len(headers) or len(headers) > 256:
        raise ValidationError("Use distinct column headings and include a title or text column.")
    for number, fields in enumerate(reader, 2):
        if not any(cell.strip() for cell in fields):
            continue
        if len(fields) != len(headers):
            raise ValidationError(f"Check the column count on row {number}.")
        row = dict(zip(headers, fields, strict=True))
        if row.get("taskzen_csv") == "1":
            row = {k: value.removeprefix("\t") for k, value in row.items()}
        yield row


def _checklist(text: str, markdown: bool) -> Iterator[dict[str, Any]]:
    group = "inbox"
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if markdown and line.startswith("## "):
            group = line[3:].strip()
            continue
        if markdown and line.startswith("#"):
            continue
        match = CHECK.fullmatch(line)
        if match and markdown and "<!-- todo:" in line:
            task = TodoMarkdownFormat.from_markdown("- " + line[line.index("["):], group)
            if task is None:
                raise ValueError
            yield task.to_dict()
        elif match:
            yield {"text": match[2], "status": STATUS[match[1].lower()], "project": group}
        elif not markdown or line.startswith(("- ", "* ")):
            yield {"text": re.sub(r"^[-*] +", "", line), "project": group}


def _calendar(text: str) -> Iterator[dict[str, Any]]:
    from icalendar import Calendar

    # This is a VTODO file reader only. Do not expand recurrences, open
    # attachments, fetch timezone URLs or process alarm actions.
    if re.search(r"(?im)^BEGIN:VTIMEZONE\s*$", text):
        raise ValidationError("Use floating local times or UTC in a VTODO file without embedded time zones.")
    level = 0
    for line in text.splitlines():
        if line.upper().startswith("BEGIN:"):
            level += 1
        elif line.upper().startswith("END:"):
            level -= 1
        if not 0 <= level <= 4:
            raise ValidationError("Check the calendar sections.")
    if level:
        raise ValidationError("The calendar is incomplete.")
    def unescape(value: Any) -> str:
        return re.sub(r"\\([nN;,\\])", lambda m: "\n" if m[1].lower() == "n" else m[1], str(value))

    components = Calendar.from_ical(text)
    for item in components.walk("VTODO"):
        status = {"COMPLETED": "completed", "IN-PROCESS": "in_progress", "CANCELLED": "cancelled"}
        priority = int(item.get("PRIORITY", 0))
        row: dict[str, Any] = {
            "text": str(item.get("SUMMARY", "")), "description": str(item.get("DESCRIPTION", "")),
            "status": status.get(str(item.get("STATUS", "")), "pending"),
            "project": unescape(item.get("X-TASK-ZEN-PROJECT", "inbox")),
            "priority": "critical" if priority == 1 else "high" if 2 <= priority <= 4 else "low" if priority >= 6 else "medium",
            "pinned": str(item.get("X-TASK-ZEN-PINNED", "FALSE")),
            "archived": str(item.get("X-TASK-ZEN-ARCHIVED", "FALSE")),
        }
        if item.get("X-TASK-ZEN-BLOCKED") == "TRUE":
            row["status"] = "blocked"
        if "X-TASK-ZEN-NOTE" in item:
            values = item["X-TASK-ZEN-NOTE"]
            row["notes"] = [unescape(s) for s in (values if isinstance(values, list) else [values])]
        if "CATEGORIES" in item:
            categories = item["CATEGORIES"]
            category_groups: list[Any] = list(categories) if isinstance(categories, list) else [categories]
            row["tags"] = [str(s) for group in category_groups for s in getattr(group, "cats", [])]
        if "DUE" in item:
            due = item.decoded("DUE")
            if isinstance(due, datetime):
                if due.tzinfo:
                    due = due.astimezone()
                row["due_time"] = due.strftime("%H:%M")
                due = due.date()
                for alarm in item.walk("VALARM"):
                    if alarm.get("ACTION") != "DISPLAY" or "TRIGGER" not in alarm:
                        continue
                    lead = alarm.decoded("TRIGGER")
                    if alarm["TRIGGER"].params.get("RELATED") == "END" and isinstance(lead, timedelta):
                        minutes = -lead.total_seconds() / 60
                        if minutes in PRESETS.values():
                            row["reminder_minutes"] = int(minutes)
                            break
            row["due_date"] = due.isoformat()
        yield row


def _whole(value: Any, upper: int = 2_147_483_647) -> int:
    if type(value) not in (int, str) or not re.fullmatch("[0-9]{1,10}", str(value)) or int(value) > upper:
        raise ValueError
    return int(value)


def _positive(value: Any) -> int:
    number = _whole(value)
    if number == 0:
        raise ValueError
    return number


def _flag(value: Any) -> bool:
    normalized = str(value).strip().lower()
    if normalized not in {"0", "1", "true", "false", "yes", "no", "x"}:
        raise ValueError
    return normalized in {"yes", "true", "1", "x"}


def _words(value: Any, key: str) -> list[Any]:
    if isinstance(value, str) and value.strip().startswith("["):
        value = json.loads(value)
    if isinstance(value, str):
        if key == "notes":
            return [value]
        return [s.strip() for s in re.split("[;,]", value) if s.strip()]
    if not isinstance(value, list) or len(value) > ROW_LIMIT:
        raise ValueError
    return value


def _literal(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 65_536 or UNSAFE_DISPLAY.search(value):
        raise ValueError
    return value


def _task(fields: dict[str, Any], number: int) -> Todo:
    row = {_key(k): v for k, v in fields.items() if v != "" and v is not None}
    if len(row) != sum(v != "" and v is not None for v in fields.values()):
        raise ValueError
    # Synthetic IDs are negative until all source IDs have been checked.
    data: dict[str, Any] = {
        "text": validate_task_text(_literal(row["text"])), "project": project_key(_literal(row.get("project", "inbox"))),
        "id": _positive(row["id"]) if "id" in row else -number,
    }
    for k in row.keys() & TEXT:
        data[k] = _literal(row[k])
    for k in row.keys() & LISTS:
        data[k] = [_literal(value) for value in _words(row[k], k)]
    for k in row.keys() & DATES:
        parsed = datetime.fromisoformat(_literal(row[k]))
        data[k] = parsed.isoformat()
    for k in row.keys() & {"archived", "completed", "pinned"}:
        data[k] = _flag(row[k])
    for k in row.keys() & {"time_estimate", "time_spent"}:
        data[k] = _whole(row[k])
    if "progress" in row:
        amount = float(row["progress"])
        if not math.isfinite(amount) or not 0 <= amount <= 1:
            raise ValueError
        data["progress"] = amount
    if "status" in row:
        status = _literal(row["status"]).strip().lower().replace(" ", "_")
        data["status"] = {"done": "completed", "open": "pending", "canceled": "cancelled"}.get(status, status)
    if "priority" in row:
        priority = _literal(row["priority"]).lower()
        data["priority"] = {"p1": "critical", "p2": "high", "p3": "medium", "p4": "low"}.get(priority, priority)
    if "parent_id" in row:
        data["parent_id"] = _positive(row["parent_id"])
    if "depends_on" in row:
        data["depends_on"] = list(dict.fromkeys(_positive(n) for n in _words(row["depends_on"], "depends_on")))
    custom = row.get("custom_fields", {})
    if not isinstance(custom, dict):
        raise ValueError
    task = Todo.from_dict(data)
    if custom.get("zenUseDescription") is True:
        task.custom_fields["zenUseDescription"] = True
    if custom.get("zenManagedRepeat") is True and task.recurrence:
        task.custom_fields["zenManagedRepeat"] = True
    if "zenNextID" in custom:
        linked = _positive(custom["zenNextID"])
        if linked == task.id:
            raise ValueError
        task.custom_fields["zenNextID"] = linked
    if "recurrence_count" in row:
        task.recurrence_count = _whole(row["recurrence_count"], 1_000_001)
    if "zenOrder" in custom and type(custom["zenOrder"]) is int and abs(custom["zenOrder"]) < 2**53:
        task.custom_fields["zenOrder"] = custom["zenOrder"]
    for field in ("zenTitleStyle", "zenBodyStyle"):
        if field in custom:
            from .writing import valid_runs
            if valid_runs(task.text if field == "zenTitleStyle" else task.description, custom[field]):
                task.custom_fields[field] = custom[field]
    clock = row.get("due_time", custom.get(TIME))
    lead = row.get("reminder_minutes", custom.get(ALERT))
    if clock or lead is not None:
        if not clock or not task.due_date:
            raise ValueError
        set_schedule(task, parse_clock(_literal(clock)), _whole(lead) if lead is not None else None)
    return task


def read(path: Path) -> list[Todo]:
    """Decode fully before opening a workspace. Unsupported input is never executed."""
    ext = path.suffix.casefold()
    try:
        text = read_regular(path, LIMIT)[0].decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError
        records: Iterator[Any]
        if ext == ".json":
            document = json.loads(text, object_pairs_hook=_object)
            if isinstance(document, dict):
                document = document.get("todos", document.get("tasks"))
            if not isinstance(document, list):
                raise ValueError
            records = iter(document)
        elif ext in {".csv", ".tsv"}:
            records = _spreadsheet(text, ext)
        elif ext in {".md", ".markdown", ".txt"}:
            records = _checklist(text, ext != ".txt")
        elif ext in {".ical", ".ics"}:
            records = _calendar(text)
        else:
            raise ValidationError("Choose CSV, TSV, JSON, Markdown, plain text or an iCalendar VTODO file.")
        tasks: list[Todo] = []
        ids: set[int] = set()
        for number, record in enumerate(records, 1):
            if not isinstance(record, dict) or len(record) > 256:
                raise ValueError
            if number > ROW_LIMIT:
                raise ValidationError("Choose up to 10,000 tasks per file.")
            item = _task(record, number)
            if item.id in ids:
                raise ValidationError(f"Use unique IDs. Task {number} repeats an earlier ID.")
            ids.add(item.id)
            tasks.append(item)
        if not tasks:
            raise ValidationError("The file has no tasks. Calendar imports use VTODO entries.")
        return tasks
    except ValidationError:
        raise
    except Exception:  # noqa: BLE001 - never echo the contents of a malformed private document
        raise ValidationError("Check the task file, dates, column types, and 10 MB size limit.") from None


@dataclass
class ImportReview:
    additions: list[Todo]
    duplicates: int = 0
    detached: int = 0

    def save(self, data: WorkspaceTasks) -> None:
        if not self.additions:
            return
        if any(row.parent_id for row in self.additions):
            access.require(data.storage.config, "Importing subtasks")
        if self.additions[0].id != data.next_id:
            raise ValidationError("The workspace changed during review. Preview the file again.")
        for row in self.additions:
            data.project(row.project, create=True)[1].append(row)
            data.added.add(row.id)
            data.index[row.id] = row
            data.tasks.append(row)
            data.next_id += 1
        data.save()


def _match(t: Todo, tasks: dict[int, Todo]) -> tuple[Any, ...]:
    parent = tasks.get(t.parent_id) if t.parent_id is not None else None
    return (t.project.casefold(), t.text.strip().casefold(), t.due_date.date() if t.due_date else None,
            read_schedule(t)[0], parent.text.strip().casefold() if parent else None)


def review(source: list[Todo], data: WorkspaceTasks, *, project: str | None = None,
           keep_duplicates: bool = False, flatten: bool = False) -> ImportReview:
    """Add copies with fresh IDs. Never bind to a coincidentally matching local ID."""
    if data.duplicates:
        raise ValidationError("Resolve duplicate IDs in the workspace before importing.")
    target = project_key(project) if project else None
    seen = {_match(t, data.index) for t in data.tasks}
    originals = {t.id: t for t in source}
    names = {name.casefold(): name for name in data.projects}
    mapping: dict[int, int] = {}
    result = ImportReview([])
    for original in source:
        row = deepcopy(original)
        name = target or row.project
        row.project = names.setdefault(name.casefold(), name)
        if flatten:
            row.parent_id = None
        key = _match(row, originals)
        if key in seen:
            result.duplicates += 1
            if not keep_duplicates:
                continue
        seen.add(key)
        row.id = data.next_id + len(result.additions)
        mapping[original.id] = row.id
        result.additions.append(row)
    indexed = {row.id: row for row in result.additions}
    for row in result.additions:
        if row.parent_id is not None:
            row.parent_id = mapping.get(row.parent_id)
            if row.parent_id is None:
                result.detached += 1
            elif row.project != indexed[row.parent_id].project:
                raise ValidationError("Choose one project for a task and its subtasks.")
            else:
                indexed[row.parent_id].children.append(row.id)
        if (following := row.custom_fields.pop("zenNextID", None)) is not None:
            if following in mapping:
                row.custom_fields["zenNextID"] = mapping[following]
            else:
                result.detached += 1
        links = [mapping[n] for n in row.depends_on if n in mapping]
        result.detached += len(row.depends_on) - len(links)
        row.depends_on = links
        for link in links:
            indexed[link].blocks.append(row.id)
    for graph in ({t.id: t.depends_on for t in result.additions},
                  {t.id: [t.parent_id] if t.parent_id else [] for t in result.additions}):
        try:
            TopologicalSorter(graph).prepare()
        except CycleError:
            raise ValidationError("Remove circular parent or dependency links before importing.") from None
    return result


def portable(task: Todo) -> Todo:
    """Drop attachment references, personal paths and service-specific identifiers."""
    copy = deepcopy(task)
    copy.files = []
    copy.custom_fields = {key: value for key, value in copy.custom_fields.items() if key in PORTABLE}
    copy.parent_recurring_id = None
    copy.recurring_template = False
    return copy


def checklist(rows: list[Todo], *, plain: bool = False) -> str:
    if plain:
        marks = {name: mark for mark, name in STATUS.items()}
        return "".join(f"[{marks.get(row.status.value, ' ')}] {row.text}\n" for row in rows)
    groups: dict[str, list[str]] = {}
    for row in rows:
        groups.setdefault(row.project, []).append(TodoMarkdownFormat.to_markdown(portable(row)))
    return "# Task Zen\n" + "".join("\n## " + name + "\n\n" + "\n".join(lines) + "\n" for name, lines in groups.items())
