"""Local iCalendar reconciliation. Only mapped fields and single events are synchronized."""

from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from icalendar import Calendar, Event

from ..domain import Todo
from ..safe_files import PROJECT_BYTES, read_regular, require_regular
from ..storage import Storage, write_text_atomic
from ..utils.datetime import ensure_aware, now_utc
from ..validation import validate_task_text
from .calendar_integration import ConflictResolution, SyncDirection


def _calendar(path: Path, importing: bool) -> Calendar:
    if path.is_symlink() or path.suffix.lower() != ".ics":
        raise ValueError("Use a regular .ics calendar file.")
    info = require_regular(path, missing=True)
    if info is not None and info.st_size:
        data = Calendar.from_ical(read_regular(path, PROJECT_BYTES)[0])
        if data.name != "VCALENDAR" or data.errors:
            raise ValueError(f"Invalid calendar in {path}.")
        return data
    if importing:
        raise ValueError(f"No calendar to import at {path}.")
    data = Calendar()
    data.add("version", "2.0")
    data.add("prodid", "-//Todo CLI//EN")
    return data


def _time(value) -> datetime:
    if isinstance(value, datetime):
        return ensure_aware(value)
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=timezone.utc)
    raise ValueError("The event needs a valid DTSTART.")


def _fields(event):
    start = event.decoded("dtstart")
    due = _time(start)
    minutes = None
    if isinstance(start, datetime) and "dtend" in event:
        minutes = max(0, int((_time(event.decoded("dtend")) - due).total_seconds() / 60))
    return {
        "text": validate_task_text(" ".join(str(event.get("summary", "Untitled event")).splitlines())),
        "description": str(event.get("description", "")),
        "location": str(event.get("location", "")) or None,
        "due_date": due,
        "time_estimate": minutes,
    }


def _write_event(event: Event, task: Todo) -> None:
    if task.due_date is None:
        raise ValueError("Calendar events require a due date.")
    for name in ("summary", "description", "location", "dtstart", "dtend", "duration", "last-modified", "dtstamp"):
        event.pop(name, None)
    event.add("summary", task.text)
    event.add("dtstamp", now_utc())
    event.add("last-modified", task.modified)
    if task.location:
        event.add("location", task.location)
    if task.description:
        event.add("description", task.description)
    if task.due_date.time().replace(microsecond=0) in (time.min, time(23, 59, 59)):
        event.add("dtstart", task.due_date.date())
        event.add("dtend", task.due_date.date() + timedelta(days=1))
    else:
        event.add("dtstart", task.due_date)
        if task.time_estimate:
            event.add("dtend", task.due_date + timedelta(minutes=task.time_estimate))


def _fingerprint(task: Todo) -> str:
    fields = (task.text, task.description, task.location, task.due_date, task.time_estimate)
    return sha256(repr(fields).encode()).hexdigest()


def _event_hash(event) -> str:
    return sha256(event.to_ical()).hexdigest()


def sync_file(storage: Storage, config, mappings: dict, eligible) -> tuple[int, int]:
    """Reconcile by UID. Do not trust external numeric task IDs or delete unrelated events."""
    path = Path(config.file_path)
    def revision():
        info = require_regular(path, missing=True)
        return (info.st_ino, info.st_mtime_ns, info.st_size) if info else None

    original = revision()
    data = _calendar(path, config.sync_direction == SyncDirection.IMPORT_ONLY)

    def save(_events):
        content = data.to_ical()
        if len(content) > PROJECT_BYTES:
            raise ValueError("The combined calendar exceeds 16 MB.")
        if revision() != original:
            raise ValueError("The calendar changed during sync. Review it and retry.")
        write_text_atomic(path, content.decode("utf-8"))

    return reconcile_events(storage, config, mappings, eligible, data, save)


def reconcile_events(storage: Storage, config, mappings: dict, eligible, data: Calendar, save) -> tuple[int, int]:
    """Reconcile once per unique event, committing only changed calendar entries."""
    loading = config.sync_direction != SyncDirection.EXPORT_ONLY
    saving = config.sync_direction != SyncDirection.IMPORT_ONLY
    changed = []
    events = {}
    for event in data.walk("VEVENT"):
        if not isinstance(event, Event):
            raise ValueError("Unexpected calendar component.")
        uid = str(event.get("uid", ""))
        if not uid or event.errors:
            raise ValueError("Every event must have a UID and valid fields.")
        if "rrule" in event or "recurrence-id" in event:
            continue
        if uid in events:
            raise ValueError(f"Duplicate event UID: {uid}")
        events[uid] = event

    projects = {name: storage.load_project(name) for name in storage.list_projects()}
    tasks = [task for _, rows in projects.values() for task in rows]
    by_id = {task.id: task for task in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("Resolve duplicate task IDs before synchronizing.")
    exportable = {t.id for t in eligible(tasks) if t.due_date}
    next_id = max(by_id, default=0) + 1
    touched = set()
    linked = set()
    imported = exported = 0
    for uid, event in events.items():
        link = mappings.get(uid)
        if not link:
            if not loading or "x-todo-cli-origin" in event or str(event.get("status", "")) == "CANCELLED":
                continue
            project = storage.config.default_project
            if project not in projects:
                projects[project] = storage.load_project(project)
            task = Todo(id=next_id, project=project, **_fields(event))
            projects[project][1].append(task)
            next_id += 1
            touched.add(project)
            imported += 1
        else:
            match = by_id.get(link["id"])
            if not match or match.created.isoformat() != link["created"]:
                continue
            task = match
            changed_here = _fingerprint(task) != link["task"]
            changed_there = _event_hash(event) != link["event"]
            if changed_here and changed_there and loading and saving:
                policy = config.conflict_resolution
                if policy == ConflictResolution.MANUAL:
                    raise ValueError(
                        f"Task {task.id} and its event both changed. Review both versions, then sync this calendar with --name and --prefer todo or --prefer calendar."
                    )
                prefer_event = policy == ConflictResolution.CALENDAR_WINS
                if policy == ConflictResolution.NEWEST_WINS:
                    prefer_event = "last-modified" in event and _time(event.decoded("last-modified")) > task.modified
                changed_here, changed_there = not prefer_event, prefer_event
            if loading and changed_there:
                for key, value in _fields(event).items():
                    setattr(task, key, value)
                task.modified = now_utc()
                touched.add(task.project)
                imported += 1
            elif saving and task.id in exportable and (changed_here or changed_there):
                _write_event(event, task)
                changed.append(event)
                exported += 1
        linked.add(task.id)
        mappings[uid] = {
            "id": task.id,
            "created": task.created.isoformat(),
            "task": _fingerprint(task),
            "event": _event_hash(event),
        }
    if saving:
        for task_id in sorted(exportable - linked):
            task = by_id[task_id]
            uid = str(uuid5(NAMESPACE_URL, f"todo-cli/{task_id}/{task.created.isoformat()}"))
            if uid in events:
                continue
            event = Event()
            event.add("uid", uid)
            event.add("x-todo-cli-origin", "todo-cli")
            _write_event(event, task)
            data.add_component(event)
            changed.append(event)
            exported += 1
            mappings[uid] = {
                "id": task.id,
                "created": task.created.isoformat(),
                "task": _fingerprint(task),
                "event": _event_hash(event),
            }
    for name in sorted(touched):
        storage.save_project(*projects[name])
    if exported:
        save(changed)
    return exported, imported
