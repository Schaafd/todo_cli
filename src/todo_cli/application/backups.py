"""Consistent, profile-local backups for the CLI and local web interface."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import __version__
from ..core.errors import StorageError, TodoCliError, ValidationError
from ..domain import Project, Todo
from ..safe_files import WORKSPACE_BYTES, read_regular
from ..services.operation_history import OperationHistory
from ..storage import Storage, write_bytes_atomic
from ..utils.datetime import now_utc
from ..validation import validate_project_name, validate_task_text, validate_todo_id

Snapshot = dict[str, tuple[Project, list[Todo]]]


def read_payload(path: Path) -> dict:
    """Open regular backup files only, including when reading list metadata."""
    try:
        data = json.loads(read_regular(path, WORKSPACE_BYTES)[0])
    except ValueError as error:
        raise ValueError(f"Choose a regular backup file. {error}") from error
    if not isinstance(data, dict):
        raise ValueError("Expected a backup object.")
    return data


def build_backup_payload(storage: Storage, kind: str = "manual") -> dict[str, Any]:
    """Read every project under the caller's write lock or fail without a partial backup."""
    stamp = now_utc()
    projects = {}
    ids: set[int] = set()
    for project_name in storage.list_projects():
        project, tasks = storage.load_project(project_name)
        for task in tasks:
            if task.id in ids:
                raise StorageError(f"Duplicate task ID {task.id}. Resolve it before creating a restorable backup.")
            ids.add(task.id)
        projects[project_name] = {"project": project.to_dict(), "todos": [task.to_dict() for task in tasks]}
    return {
        "projects": projects,
        "config": {"default_project": storage.config.default_project},
        "metadata": {"created_at": stamp.isoformat(), "version": "1.0"},
        "backup_metadata": {
            "timestamp": stamp.isoformat(),
            "backup_type": kind,
            "version": "1.0",
            "todo_cli_version": __version__,
        },
    }


def save_snapshot(storage: Storage, kind: str, name: str | None = None) -> Path:
    """Write a full snapshot to this profile's backup folder under the caller's lock."""
    suffix = f"_{name}" if name else ""
    filename = f"{now_utc():%Y%m%d_%H%M%S_%f}_{kind}{suffix}.json"
    if not filename.isprintable() or "/" in filename or "\\" in filename:
        raise ValidationError("Choose a file name without folders or control characters.")
    storage.backup_directory()
    payload = build_backup_payload(storage, kind)
    # The reader enforces a byte budget. A safety snapshot that exceeds it
    # cannot be used to recover from a restore, even if the write succeeded.
    encoded = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    if len(encoded) > WORKSPACE_BYTES:
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > WORKSPACE_BYTES:
            raise StorageError("This snapshot is too large to restore. No task files were changed.")
    path = storage.backup_directory() / filename
    if path.is_symlink() or path.exists():
        raise StorageError(f"Backup already exists: {path.name}")
    try:
        write_bytes_atomic(path, encoded, replace=False)
    except FileExistsError as error:
        raise StorageError(f"Backup already exists: {path.name}") from error
    storage.backup_directory()
    return path


def _validate_task(row: dict, project: str, ids: set[int]) -> Todo:
    if not isinstance(row, dict) or type(row.get("id")) is not int or not isinstance(row.get("text"), str):
        raise ValueError("Expected a numeric ID and task text")
    task_id = validate_todo_id(row["id"])
    if task_id in ids:
        raise ValueError(f"Duplicate ID {task_id}")
    ids.add(task_id)
    validate_task_text(row["text"])
    if row.get("project", project) != project:
        raise ValueError(f"Wrong project for task {task_id}")
    for field in (
        "created",
        "modified",
        "start_date",
        "due_date",
        "completed_date",
        "scheduled_date",
        "next_due",
        "defer_until",
    ):
        if row.get(field) is not None:
            datetime.fromisoformat(row[field])
    for field in ("tags", "context", "assignees", "children", "depends_on", "blocks", "notes", "files"):
        if field in row and not isinstance(row[field], list):
            raise ValueError(f"Invalid {field} for task {task_id}")
    for field in ("completed", "pinned", "archived"):
        if field in row and not isinstance(row[field], bool):
            raise ValueError(f"Invalid {field} for task {task_id}")
    return Todo.from_dict({**row, "project": project})


def read_backup(path: Path) -> Snapshot:
    """Deserialize every record before restore can write any project."""
    context = path.name
    try:
        payload = read_payload(path)
        projects = payload["projects"]
        if not isinstance(projects, dict):
            raise ValueError("Expected a projects object")
        result = {}
        ids: set[int] = set()
        for name, data in projects.items():
            context = f"{path.name}, project {name}"
            if validate_project_name(name) != name or not isinstance(data, dict) or not isinstance(data["todos"], list):
                raise ValueError("Invalid project record")
            project = Project.from_dict(data.get("project") or {"name": name})
            if project.name != name:
                raise ValueError("Project name differs from its backup key")
            tasks = []
            for index, row in enumerate(data["todos"], 1):
                context = f"{path.name}, project {name}, row {index}"
                tasks.append(_validate_task(row, name, ids))
            result[name] = project, tasks
        return result
    except (TodoCliError, OSError, TypeError, KeyError, ValueError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValidationError(f"Invalid backup ({context}): {exc}") from exc


def restore_snapshot(storage: Storage, projects: Snapshot) -> Path:
    """Replace only the reviewed projects and keep a safety copy even on write failure."""
    if not projects:
        raise ValidationError("No projects to restore.")
    with storage.transaction():
        restoring = {task.id for _, tasks in projects.values() for task in tasks}
        for name in set(storage.list_projects()) - projects.keys():
            _, kept = storage.load_project(name)
            if any(task.id in restoring for task in kept):
                raise ValidationError(f"An ID collides with an existing task in '{name}'. No projects changed.")
        safety = save_snapshot(storage, "pre_restore_safety")
        for project, tasks in projects.values():
            if not storage.save_project(project, tasks):
                raise StorageError(f"Cannot save project '{project.name}'.")
        OperationHistory(storage.config).clear()
        return safety
