"""Typed local workspace operations shared by the stdio tools.

A call works on one snapshot. Writes use the CLI transaction and undo journal,
including moves, dependency edits, and parent/child batches.
"""

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..config import ConfigModel
from ..core.errors import ValidationError
from ..domain import Priority, Project, Todo, TodoStatus
from ..domain.order import ORDER, manual_key, reordered
from ..domain.schedule import PRESETS
from ..presentation import agenda_key
from ..services.operation_history import OperationHistory, OperationRecord
from ..services.query_engine import QueryEngine
from ..storage import Storage
from ..utils.datetime import ensure_aware, now_utc, to_iso_string
from ..validation import validate_name_tokens, validate_project_name, validate_removal, validate_task_text
from .task_commands import prepare_task_from_input
from .task_schedule import schedule_response, update_schedule
from .task_set import TaskSet

TaskID = Annotated[int, Field(gt=0, strict=True)]
PageSize = Annotated[int, Field(ge=1, le=100)]
TaskView = Literal[
    "open", "active", "today", "overdue", "week", "undated", "pinned", "blocked", "in_progress",
    "done", "cancelled", "archived", "all"
]
SortBy = Literal["agenda", "manual", "id", "title"]
Data = dict[str, Any]


class TaskPatch(BaseModel):
    """Omit unchanged fields. Null clears a date, time, alert, URL, estimate or recurrence."""

    model_config = ConfigDict(extra="forbid")
    text: str | None = None
    description: str | None = Field(default=None, max_length=20000)
    priority: Priority | None = None
    status: TodoStatus | None = None
    pinned: StrictBool | None = None
    archived: StrictBool | None = None
    tags: list[str] | None = Field(default=None, max_length=100)
    context: list[str] | None = Field(default=None, max_length=100)
    assignees: list[str] | None = Field(default=None, max_length=100)
    notes: list[str] | None = Field(default=None, max_length=1000)
    start_date: date | None = None
    due_date: date | None = None
    scheduled_date: date | None = None
    defer_until: date | None = None
    due_time: str | None = Field(default=None, description="Local time, for example 16:00 or 4 pm")
    reminder_minutes: int | None = Field(
        default=None, strict=True, description="Minutes before due. 0, 5, 15, 30, 60, 120, 1440, 2880, 10080"
    )
    time_estimate: int | None = Field(default=None, strict=True, ge=0, le=1000000)
    recurrence: Literal["daily", "weekdays", "weekly", "monthly", "yearly"] | None = None
    location: str | None = Field(default=None, max_length=500)
    url: str | None = Field(default=None, max_length=4096)
    energy_level: Literal["low", "medium", "high"] | None = None
    progress: float | None = Field(default=None, ge=0, le=1)


def project_key(name: str) -> str:
    clean = validate_project_name(name)
    if clean.startswith(".") or len(clean.encode("utf-8")) > 240:
        raise ValidationError("Choose a visible project name of up to 240 bytes.")
    return clean


def task_data(task: Todo, *, detail: bool = False) -> Data:
    """No sync identifiers, private file paths, provider settings or raw metadata."""
    fields = task.to_dict()
    names: tuple[str, ...] = (
        "id",
        "text",
        "project",
        "priority",
        "status",
        "pinned",
        "archived",
        "parent_id",
        "due_date",
        "time_estimate",
        "modified",
    )
    if detail:
        names += (
            "description",
            "created",
            "completed_date",
            "context",
            "tags",
            "assignees",
            "notes",
            "children",
            "depends_on",
            "blocks",
            "time_spent",
            "progress",
            "location",
            "url",
            "recurrence",
            "scheduled_date",
            "start_date",
            "defer_until",
            "energy_level",
            "effort",
        )
    result = {k: fields[k] for k in names}
    result.update(schedule_response(task))
    return result


def _in_view(task: Todo, view: TaskView, today: date) -> bool:
    if view == "all":
        return True
    if task.archived:
        return view == "archived"
    if view == "done":
        return task.completed
    if view == "cancelled":
        return task.status == TodoStatus.CANCELLED
    if not task.is_open():
        return False
    due = task.due_date.date() if task.due_date else None
    if view == "week":
        return due is not None and today < due <= today + timedelta(days=7)
    if view == "overdue":
        return due is not None and due < today
    if view == "active":
        return task.is_active()
    if view in {"blocked", "in_progress"}:
        return task.status.value == view
    return (
        view == "open"
        or (view == "pinned" and task.pinned)
        or (view == "undated" and due is None)
        or (view == "today" and due == today)
    )


def _status(task: Todo, value: TodoStatus) -> None:
    if task.status == value:
        return
    if value == TodoStatus.COMPLETED:
        task.complete()
    else:
        if task.completed:
            task.reopen()
        task.status = value


def apply_patch(task: Todo, patch: TaskPatch) -> None:
    changes = patch.model_dump(exclude_unset=True, mode="json")
    if not changes:
        raise ValidationError("Provide at least one field to edit.")
    clearable = {
        "due_date",
        "due_time",
        "reminder_minutes",
        "scheduled_date",
        "start_date",
        "defer_until",
        "location",
        "url",
        "time_estimate",
        "recurrence",
    }
    for key, value in changes.items():
        if value is None and key not in clearable:
            raise ValidationError(f"{key} cannot be null.")
    if "text" in changes:
        task.text = validate_task_text(changes["text"])
    if patch.priority is not None:
        task.priority = patch.priority
    if patch.status is not None:
        _status(task, patch.status)
    if patch.progress is not None:
        if (task.completed and patch.progress < 1) or (patch.status and not task.completed and patch.progress == 1):
            raise ValidationError("Use progress 1 for completed tasks. Reopen the task to lower progress.")
        if patch.progress != task.progress:
            task.update_progress(patch.progress)
    for key in ("description", "pinned", "archived", "location", "url", "time_estimate", "energy_level"):
        if key in changes:
            setattr(task, key, changes[key])
    for key in ("tags", "context"):
        if key in changes:
            setattr(task, key, list(dict.fromkeys(validate_name_tokens(changes[key], field_name=key))))
    for key in ("assignees", "notes"):
        if key in changes:
            setattr(task, key, [validate_task_text(text, field_name=key) for text in changes[key]])
    for key in ("start_date", "scheduled_date", "defer_until"):
        if key in changes:
            day = changes[key]
            setattr(task, key, ensure_aware(datetime.fromisoformat(day)) if day else None)
    if "recurrence" in changes:
        if task.parent_recurring_id is not None or task.recurring_template:
            raise ValidationError("Edit a managed template with the recurring tools.")
        task.recurrence = patch.recurrence
        if patch.recurrence:
            task.custom_fields["zenManagedRepeat"] = True
        else:
            task.custom_fields.pop("zenManagedRepeat", None)
    if patch.reminder_minutes is not None and patch.reminder_minutes not in PRESETS.values():
        raise ValidationError("Choose a supported reminder offset.")
    update_schedule(task, changes)


class WorkspaceTasks(TaskSet):
    """Read through fresh project files, with one undo record for a whole change."""

    def __init__(self, storage: Storage):
        super().__init__(storage)
        self.added: set[int] = set()
        self.deleted: set[int] = set()
        self.next_id = max(self.index, default=0) + 1

    def select(
        self,
        *,
        view: TaskView = "open",
        project: str | None = None,
        query: str = "",
        status: TodoStatus | None = None,
        sort: SortBy = "agenda",
    ) -> list[Todo]:
        today = date.today()
        rows = [
            row
            for row in self.tasks
            if row.id not in self.deleted
            and (project is None or row.project == project)
            and (status is None or row.status == status)
            and _in_view(row, view, today)
        ]
        if query.strip():
            rows = QueryEngine(self.storage.config.data_dir).search(rows, query.strip())
        if sort == "title":
            return sorted(rows, key=lambda t: (t.text.casefold(), t.id))
        if sort == "id":
            return sorted(rows, key=lambda t: t.id)
        return sorted(rows, key=manual_key if sort == "manual" else agenda_key)

    def project(self, name: str, *, create: bool = False) -> tuple[Project, list[Todo]]:
        name = project_key(name)
        if name not in self.projects:
            collision = next((key for key in self.projects if key.casefold() == name.casefold()), None)
            if collision:
                raise ValidationError(f"Use the existing spelling {collision!r}.")
            if not create:
                raise ValidationError(f"No such project: {name}")
            self.projects[name] = self.storage.load_project(name)
        return self.projects[name]

    def prepare(self, text: str, project: str | None, parent_id: int | None = None) -> Todo:
        if parent_id is not None:
            from ..access import require

            require(self.storage.config, "Adding subtasks")
        parent = self.require(parent_id) if parent_id is not None else None
        if project is not None:
            project = project_key(project)
        result = prepare_task_from_input(
            config=self.storage.config, input_text=text, project=project or (parent.project if parent else None)
        )
        task = result.todo
        task.project = project_key(task.project)
        if project and project != task.project:
            raise ValidationError("Use the same project in text and the project field.")
        if parent and parent.project != task.project:
            raise ValidationError("Subtasks belong in their parent's project.")
        task.parent_id = parent_id
        if task.recurrence in {"daily", "weekdays", "weekly", "monthly", "yearly"}:
            task.custom_fields["zenManagedRepeat"] = True
        return task

    def capture(
        self, text: str, project: str | None, parent_id: int | None = None, patch: TaskPatch | None = None
    ) -> Todo:
        task = self.prepare(text, project, parent_id)
        if patch:
            apply_patch(task, patch)
        task.id = self.next_id
        self.next_id += 1
        self.project(task.project, create=True)[1].append(task)
        self.added.add(task.id)
        self.index[task.id] = task
        self.tasks.append(task)
        if parent_id is not None:
            self.require(parent_id).children.append(task.id)
        return task

    def edit(self, key: int, expected_modified: str | None = None) -> Todo:
        task = self.require(key)
        if expected_modified and to_iso_string(task.modified) != expected_modified:
            raise ValidationError(f"Task {key} changed. Read it again before editing.")
        self.editing(task)
        return task

    def link(self, task_id: int, dependencies: list[int]) -> Todo:
        task = self.edit(task_id)
        if task.id in dependencies or len(set(dependencies)) != len(dependencies):
            raise ValidationError("Each prerequisite must be unique and different from the task.")
        for key in set(task.depends_on) - set(dependencies):
            other = self.edit(key)
            other.blocks = [i for i in other.blocks if i != task.id]
        for key in set(dependencies) - set(task.depends_on):
            other = self.edit(key)
            if task.id not in other.blocks:
                other.blocks.append(task.id)
        task.depends_on = dependencies
        try:
            TopologicalSorter({t.id: t.depends_on for t in self.tasks}).prepare()
        except CycleError as exc:
            raise ValidationError("That would create a dependency cycle.") from exc
        return task

    def move(self, task_id: int, destination: str, parent_id: int | None = None) -> Todo:
        root = self.edit(task_id)
        target, rows = self.project(destination, create=True)
        if parent_id is not None and self.require(parent_id).project != target.name:
            raise ValidationError("Choose a parent in the destination project.")
        group, pending = set(), [task_id]
        while pending:
            key = pending.pop()
            if key in group:
                raise ValidationError("Resolve the existing subtask loop first.")
            group.add(key)
            pending.extend(self.require(key).children)
        if parent_id in group:
            raise ValidationError("A task cannot be its own ancestor.")
        for key in sorted(group):
            task = self.require(key)
            if task.project == target.name:
                continue
            if task.custom_fields.get("zenReminder"):
                raise ValidationError("Disconnect linked Reminders in Task Zen before moving projects.")
            self.editing(task)
            self.projects[task.project][1].remove(task)
            task.project = target.name
            rows.append(task)
        root.parent_id = parent_id
        return root

    def place(self, task_id: int, anchor_id: int, after: bool) -> Todo:
        task = self.require(task_id)
        anchor = self.require(anchor_id)
        if task.id == anchor.id or task.project != anchor.project:
            raise ValidationError("Choose a different reference task in the same project.")
        rows = sorted(self.projects[task.project][1], key=manual_key)
        src, dst = rows.index(task), rows.index(anchor)
        dst = dst + int(after) - int(src < dst)
        for row, rank in reordered(rows, src, dst):
            self.editing(row)
            row.custom_fields[ORDER] = rank
        return task

    def delete(self, task_id: int, expected_title: str, expected_modified: str) -> None:
        task = self.edit(task_id, expected_modified)
        if not expected_modified or task.text != expected_title:
            raise ValidationError("Read the task again and supply its exact title and modification time.")
        validate_removal(task)
        if task.children:
            raise ValidationError("Move or delete the subtasks first.")
        self.deleted.add(task.id)
        self.projects[task.project][1].remove(task)

    def save(self) -> None:
        changed = []
        affected = set()
        for key in sorted(self.added | self.before.keys()):
            old = self.before.get(key)
            new = None if key in self.deleted else self.require(key)
            if new == old:
                continue
            if new:
                new.modified = now_utc()
                affected.add(new.project)
            if old:
                affected.add(old.project)
            verb = "delete" if not new else "add" if not old else "edit"
            changed.append(OperationRecord.create(verb, todo_id=key, before=old, after=new))
        for project in {self.before[key].project for key in self.deleted}:
            self.storage.backup_project(project)
        for project in sorted(affected):
            self.storage.save_project(*self.projects[project])
        OperationHistory(self.storage.config).append_batch(changed)


def summary(rows: list[Todo]) -> Data:
    return {
        "total": len(rows),
        "open": sum(t.is_open() for t in rows),
        "overdue": sum(t.is_overdue() for t in rows),
        "status": dict(Counter(t.status.value for t in rows)),
        "priority": dict(Counter(t.priority.value for t in rows)),
        "minutes_logged": sum(t.time_spent for t in rows),
        "open_estimate_minutes": sum(t.time_estimate or 0 for t in rows if t.is_open()),
    }


def check_workspace(config: ConfigModel) -> None:
    """A running client cannot switch roots or follow project-file symlinks."""
    from ..access import device_state, require_cloud

    require_cloud(Path(config.data_dir))
    root = Path(config.data_dir)
    pages = root / "projects"
    paths = [
        root,
        pages,
        Path(config.backup_dir),
        root / "saved_queries.yaml",
        device_state(config) / "operation_history.json",
        root / "recurring_tasks.yaml",
        root / "pomodoro_history.json",
        root / "pomodoro_history.json.lock",
        root / ".write.lock",
    ]
    if any(path.is_symlink() for path in paths):
        raise ValidationError("Task tools require ordinary workspace, backup and metadata paths.")
    if any(pages.glob("*.md.icloud")):
        raise ValidationError("Download all project files in Finder before using this workspace.")
    if any(entry.is_symlink() or not entry.is_file() for entry in pages.glob("*.md")):
        raise ValidationError("Task tools require regular, downloaded project files.")


@contextmanager
def workspace(config: ConfigModel) -> Iterator[WorkspaceTasks]:
    check_workspace(config)
    storage = Storage(config)
    with storage.transaction():
        check_workspace(config)
        yield WorkspaceTasks(storage)
