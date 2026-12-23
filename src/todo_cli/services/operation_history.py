"""Operation history for safe CLI undo."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from ..config import ConfigModel
from ..core.errors import StorageError, TaskNotFoundError, TodoCliError, ValidationError
from ..domain import Todo
from ..safe_files import WORKSPACE_BYTES, read_regular
from ..storage import Storage

MAX_HISTORY_RECORDS = 100


@dataclass
class OperationRecord:
    """A reversible CLI operation."""

    id: str
    operation: str
    timestamp: str
    todo_id: int
    before: Optional[dict[str, Any]] = None
    after: Optional[dict[str, Any]] = None
    before_project: Optional[str] = None
    after_project: Optional[str] = None
    changes: Optional[list[dict[str, Any]]] = None

    @classmethod
    def create(
        cls,
        operation: str,
        *,
        todo_id: int,
        before: Optional[Todo] = None,
        after: Optional[Todo] = None,
        before_project: Optional[str] = None,
        after_project: Optional[str] = None,
    ) -> "OperationRecord":
        return cls(
            id=uuid4().hex,
            operation=operation,
            timestamp=datetime.now(timezone.utc).isoformat(),
            todo_id=todo_id,
            before=before.to_dict() if before else None,
            after=after.to_dict() if after else None,
            before_project=before_project or (before.project if before else None),
            after_project=after_project or (after.project if after else None),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OperationRecord":
        return cls(
            id=data["id"],
            operation=data["operation"],
            timestamp=data["timestamp"],
            todo_id=int(data["todo_id"]),
            before=data.get("before"),
            after=data.get("after"),
            before_project=data.get("before_project"),
            after_project=data.get("after_project"),
            changes=data.get("changes"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "operation": self.operation,
            "timestamp": self.timestamp,
            "todo_id": self.todo_id,
            "before": self.before,
            "after": self.after,
            "before_project": self.before_project,
            "after_project": self.after_project,
            "changes": self.changes,
        }


class OperationHistory:
    """Persist and replay reversible operations."""

    def __init__(self, config: ConfigModel):
        from ..access import device_state

        self.path = device_state(config) / "operation_history.json"

    def append(self, record: OperationRecord) -> None:
        records = self.list_records()
        records.append(record)
        self._write_records(records[-MAX_HISTORY_RECORDS:])

    def append_batch(self, changes: list[OperationRecord]) -> None:
        if not changes:
            return
        if len(changes) == 1:
            self.append(changes[0])
            return
        group = OperationRecord.create("batch", todo_id=changes[0].todo_id)
        group.changes = [change.to_dict() for change in changes]
        self.append(group)

    def list_records(self) -> list[OperationRecord]:
        if not self.path.exists():
            return []

        try:
            data = json.loads(read_regular(self.path, WORKSPACE_BYTES)[0])
            return [OperationRecord.from_dict(item) for item in data.get("records", [])]
        except Exception as e:
            raise StorageError(
                f"Could not read operation history: {e}",
                suggestion="Check the operation_history.json file or move it aside.",
            ) from e

    def undo_last(self, storage: Storage) -> OperationRecord:
        with storage.transaction():
            records = self.list_records()
            if not records:
                raise ValidationError("Nothing to undo.")
            record = records[-1]
            changes = [OperationRecord.from_dict(item) for item in record.changes] if record.changes else [record]
            self._restore(changes, storage)
            self._write_records(records[:-1])
            return record

    def clear(self) -> None:
        """A restore starts a fresh undo history."""
        self._write_records([])

    def _write_records(self, records: list[OperationRecord]) -> None:
        payload = {
            "version": 1,
            "records": [record.to_dict() for record in records],
        }
        try:
            from ..storage import write_text_atomic

            write_text_atomic(self.path, json.dumps(payload, separators=(",", ":")))
        except Exception as e:
            raise StorageError(
                f"Could not write operation history: {e}",
                suggestion="Check data directory permissions and available disk space.",
            ) from e

    def _restore(self, changes: list[OperationRecord], storage: Storage) -> None:
        """Verify the entire batch before writing. Never blindly replace an ID."""
        names = {name for r in changes for name in (r.after_project, r.before_project) if name}
        projects = {name: storage.load_project(name) for name in names}
        restored: set[tuple[str, int, int]] = set()
        for change in reversed(changes):
            if change.operation not in {"add", "edit", "done", "delete"}:
                raise TodoCliError(f"Cannot undo operation '{change.operation}'.")
            if change.operation != "delete":
                if not change.after_project or not change.after:
                    raise TodoCliError("Cannot undo without a saved task snapshot.")
                _, todos = projects[change.after_project]
                matches = [todo for todo in todos if todo.id == change.todo_id]
                if not matches:
                    raise TaskNotFoundError(change.todo_id, project=change.after_project)
                current = matches[0].to_dict()
                # Child links are derived from the other rows in the project.
                if len(matches) != 1 or any(current.get(k) != v for k, v in change.after.items() if k != "children"):
                    raise TodoCliError(f"Task {change.todo_id} changed since this operation. Undo stopped.")
                todos.remove(matches[0])
            if change.operation != "add":
                if not change.before or not change.before_project:
                    raise TodoCliError("Cannot undo without the previous task state.")
                _, destination = projects[change.before_project]
                if any(t.id == change.todo_id for t in destination):
                    raise TodoCliError(f"Cannot restore task {change.todo_id} because that ID already exists.")
                prior = Todo.from_dict(change.before)
                if prior.id != change.todo_id or prior.project != change.before_project:
                    raise TodoCliError("The undo snapshot has an inconsistent ID or project.")
                if prior.parent_id is not None:
                    restored.add((prior.project, prior.id, prior.parent_id))
                destination.append(prior)

        with storage._continuing_links(restored):
            for project, rows in projects.values():
                assert project is not None
                storage.save_project(project, rows)
