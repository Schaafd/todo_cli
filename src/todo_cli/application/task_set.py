"""A single read of the projects involved in cross-project task edits."""

from copy import deepcopy

from ..core.errors import TaskNotFoundError, ValidationError
from ..domain import Todo
from ..services.operation_history import OperationHistory, OperationRecord
from ..storage import Storage
from ..utils.datetime import now_utc


class TaskSet:
    """Resolve IDs without ever picking an arbitrary project for duplicate IDs."""

    def __init__(self, storage: Storage):
        self.storage = storage
        self.projects = {name: storage.load_project(name) for name in storage.list_projects()}
        self.tasks = [task for _, rows in self.projects.values() for task in rows]
        self.index: dict[int, Todo] = {}
        self.duplicates = set()
        for task in self.tasks:
            if task.id in self.index:
                self.duplicates.add(task.id)
            self.index[task.id] = task
        self.before: dict[int, Todo] = {}

    def find(self, task_id: int, project: str | None = None) -> Todo | None:
        if task_id in self.duplicates:
            raise ValidationError(f"Task {task_id} has duplicate IDs. Resolve these before changing links.")
        task = self.index.get(task_id)
        return task if task and (project is None or task.project == project) else None

    def require(self, task_id: int, project: str | None = None) -> Todo:
        task = self.find(task_id, project)
        if task is None:
            raise TaskNotFoundError(task_id, project=project)
        return task

    def editing(self, task: Todo) -> None:
        """Remember the original for undo, once per touched task."""
        if task.id not in self.before:
            self.before[task.id] = deepcopy(task)

    def save(self) -> None:
        """Call inside storage.transaction() to serialize edits and roll back failures."""
        changes = []
        affected = set()
        for task_id, before in self.before.items():
            task = self.require(task_id)
            if before == task:
                continue
            task.modified = now_utc()
            affected.add(task.project)
            changes.append(OperationRecord.create("edit", todo_id=task_id, before=before, after=task))
        for name in sorted(affected):
            project, rows = self.projects[name]
            self.storage.save_project(project, rows)
        OperationHistory(self.storage.config).append_batch(changes)


def edit_label(storage, task_id, project, field, value, add):
    """Apply a tag or context edit to one unambiguous row and record its inverse."""
    with storage.transaction():
        match = storage.find_task(task_id, project)
        if not match:
            raise TaskNotFoundError(task_id, project=project)
        obj, rows, task = match
        labels = getattr(task, field)
        if add == (value in labels):
            return False
        before = deepcopy(task)
        setattr(task, field, [*labels, value] if add else [name for name in labels if name != value])
        task.modified = now_utc()
        storage.save_project(obj, rows)
        OperationHistory(storage.config).append(
            OperationRecord.create("edit", todo_id=task.id, before=before, after=task)
        )
        return True
