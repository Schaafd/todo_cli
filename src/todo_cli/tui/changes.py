"""Persist editor and dashboard changes through the CLI's shared undo history."""

from dataclasses import replace
from datetime import date, timedelta

from ..application.repetition import save_changes
from ..core.errors import ValidationError
from ..domain import Todo, TodoStatus
from ..domain.order import ORDER, reordered
from ..domain.schedule import set_schedule
from ..services.operation_history import OperationHistory, OperationRecord
from ..storage import Storage
from ..utils.datetime import now_utc
from ..validation import validate_removal, validate_task_text
from .editor import EditResult, SubtaskDraft, _midnight


def set_status(todo: Todo, status: TodoStatus) -> None:
    if todo.status == status:
        return
    if status == TodoStatus.COMPLETED:
        todo.complete()
    else:
        if todo.completed:
            todo.reopen()
        todo.status = status


def move_to(todo: Todo, key: str) -> None:
    if key == "pinned":
        todo.pin()
    elif key == "pin":
        todo.unpin() if todo.pinned else todo.pin()
    elif key in {"today", "upcoming", "overdue", "backlog"}:
        offset = {"today": 0, "upcoming": 7, "overdue": -1}.get(key)
        todo.due_date = _midnight(date.today() + timedelta(days=offset)) if offset is not None else None
        if offset is None:
            set_schedule(todo, None, None)
        set_status(todo, TodoStatus.PENDING)
    elif key == "toggle_block":
        todo.set_blocked(todo.status != TodoStatus.BLOCKED)
    elif key == "toggle":
        todo.reopen() if todo.completed else todo.complete()
    elif key in {"open", "done", "in_progress", "blocked", "cancelled"}:
        set_status(
            todo,
            {
                "open": TodoStatus.PENDING,
                "done": TodoStatus.COMPLETED,
                "in_progress": TodoStatus.IN_PROGRESS,
                "blocked": TodoStatus.BLOCKED,
                "cancelled": TodoStatus.CANCELLED,
            }[key],
        )


def apply_fields(task: Todo, edit: EditResult | SubtaskDraft) -> None:
    task.text = validate_task_text(edit.text)
    task.priority = edit.priority
    task.due_date, task.start_date = edit.due_date, edit.start_date
    task.assignees = list(edit.assignees)
    task.pinned = edit.pinned
    if edit.details is not None:
        edit.details.apply(task)
    if not task.due_date:
        set_schedule(task, None, None)
    set_status(task, edit.status)


def capture_state(task: Todo) -> dict:
    state = task.to_dict()
    # Old checkboxes have no timestamps. Reading one generates new defaults.
    for field in ("created", "modified", "completed_date", "children"):
        state.pop(field, None)
    return state


def verify_current(current: Todo, expected: Todo | None):
    if expected is not None and capture_state(current) != capture_state(expected):
        raise ValidationError("Task changed on disk. Reload with r before editing.")


def change_one(storage: Storage, project: str, task_id: int, key: str, expected: Todo | None = None):
    with storage.transaction():
        found = storage.find_task(task_id, project)
        if found is None:
            raise ValidationError("Task no longer exists. Reload with r.")
        obj, todos, task = found
        verify_current(task, expected)
        before = Todo.from_dict(task.to_dict())
        if key == "delete":
            validate_removal(task)
            if task.children:
                raise ValidationError("Remove subtasks first, or use todo bulk delete with their IDs.")
            storage.backup_project(project)
            todos.remove(task)
            change = OperationRecord.create("delete", todo_id=task_id, before=before)
        else:
            move_to(task, key)
            if task == before:
                return
            task.modified = now_utc()
            change = OperationRecord.create("edit", todo_id=task_id, before=before, after=task)
        save_changes(storage, {obj.name: (obj, todos)}, [change])


def reorder_tasks(storage: Storage, rows: list[Todo], source: int, delta: int) -> None:
    """Recheck the visible order before writing ranks. One Undo reverses a rebalance."""
    destination = source + delta
    updates = reordered(rows, source, destination)
    if not updates:
        return
    with storage.transaction():
        edits = {(row.project, row.id): rank for row, rank in updates}
        # An independent iCloud edit to either adjacent task can change the
        # intended gap even if the task being dragged is unchanged.
        start, end = sorted([source, destination])
        participants = rows[max(0, start - 1) : end + 2]
        expected: dict[str, dict[int, Todo]] = {}
        for row in [*participants, *(task for task, _ in updates)]:
            expected.setdefault(row.project, {})[row.id] = row
        changes = []
        for name in sorted(expected):
            project, tasks = storage.load_project(name)
            current = {task.id: task for task in tasks}
            if len(current) != len(tasks):
                raise ValidationError("Duplicate task IDs. Repair IDs before editing.")
            dirty = False
            for task_id, previous in expected[name].items():
                task = current.get(task_id)
                if task is None:
                    raise ValidationError("Task moved or deleted. Reload with r.")
                verify_current(task, previous)
                rank = edits.get((name, task_id))
                if rank is None:
                    continue
                before = Todo.from_dict(task.to_dict())
                task.custom_fields = {**task.custom_fields, ORDER: rank}
                task.modified = now_utc()
                changes.append(OperationRecord.create("edit", todo_id=task_id, before=before, after=task))
                dirty = True
            if dirty:
                storage.save_project(project, tasks)
        OperationHistory(storage.config).append_batch(changes)


def save_edit(storage: Storage, result: EditResult, expected: list[Todo] | None = None) -> EditResult:
    """Commit a parent and its direct children as one reversible edit."""
    with storage.transaction():
        destination = result.destination or result.project
        source = result.project if result.todo_id else destination
        project, todos = storage.load_project(source)
        by_id = {t.id: t for t in todos}
        if len(by_id) != len(todos):
            raise ValidationError("Duplicate task IDs. Repair IDs before editing.")
        if expected is not None:
            old = {t.id: capture_state(t) for t in expected}
            current = {
                t.id: capture_state(t)
                for t in todos
                if t.id == result.todo_id or t.parent_id == result.todo_id and not t.archived
            }
            if old != current:
                raise ValidationError("Task changed on disk. Reload with r before editing.")
        moving = source != destination
        if moving:
            parent = by_id.get(result.todo_id)
            if not parent or parent.children or parent.parent_id or result.subtasks:
                raise ValidationError("Use todo bulk project to move a parent with its children.")
            target, target_tasks = storage.load_project(destination)
            if any(t.id == result.todo_id for t in target_tasks):
                raise ValidationError(f"ID {result.todo_id} already exists in {destination}.")
        changes = []
        next_id = 0

        def write(task_id: int | None, fields: EditResult | SubtaskDraft, parent: int | None = None):
            nonlocal next_id
            if task_id:
                task = by_id.get(task_id)
                if task is None or (parent and task.parent_id != parent):
                    raise ValidationError("Task changed on disk. Reload with r before editing.")
                before = Todo.from_dict(task.to_dict())
            else:
                if not next_id:
                    next_id = storage.get_next_todo_id()
                task = Todo(id=next_id, text=fields.text, project=destination, parent_id=parent)
                next_id += 1
                todos.append(task)
                before = None
            apply_fields(task, fields)
            if moving:
                task.project = destination
                todos.remove(task)
                target_tasks.append(task)
            if before != task:
                task.modified = now_utc()
                changes.append(
                    OperationRecord.create("edit" if before else "add", todo_id=task.id, before=before, after=task)
                )
            return task.id

        parent_id = write(result.todo_id, result)
        drafts = [replace(draft, id=write(draft.id, draft, parent_id)) for draft in result.subtasks]
        retained = {child.id for child in drafts}
        for task in by_id.values():
            if task.parent_id == parent_id and not task.archived and task.id not in retained:
                validate_removal(task)
                if task.children:
                    raise ValidationError("Remove nested subtasks first.")
                todos.remove(task)
                changes.append(OperationRecord.create("delete", todo_id=task.id, before=task))
        if changes:
            affected = {project.name: (project, todos)}
            if moving:
                affected[target.name] = (target, target_tasks)
            save_changes(storage, affected, changes)
        return replace(result, project=destination, destination=None, todo_id=parent_id, subtasks=drafts)
