"""Application-layer task command handlers."""

from dataclasses import dataclass
from typing import Optional

from ..config import ConfigModel
from ..core.errors import ValidationError
from ..domain import TaskBuilder, Todo, parse_task_input
from ..storage import Storage
from ..validation import validate_parsed_task, validate_project_name, validate_task_text


@dataclass
class AddTaskResult:
    todo: Todo
    suggestions: list[str]


def prepare_task_from_input(
    *,
    config: ConfigModel,
    input_text: str,
    project: Optional[str] = None,
) -> AddTaskResult:
    """Build a validated task for preview or saving."""
    input_text = validate_task_text(input_text)
    project = validate_project_name(project)

    parsed, errors, suggestions = parse_task_input(
        input_text,
        config,
        project_hint=project or config.default_project,
    )

    blocking_errors = [e for e in errors if e.severity == "error"]
    if blocking_errors:
        joined = "; ".join(e.message for e in blocking_errors)
        raise ValidationError(joined)

    validate_parsed_task(parsed)

    target_project = parsed.project or project or config.default_project
    target_project = validate_project_name(target_project)
    todo = TaskBuilder(config).build(parsed, 0)
    todo.project = target_project
    if todo.recurrence in {"daily", "weekdays", "weekly", "monthly", "yearly"}:
        todo.custom_fields["zenManagedRepeat"] = True
    return AddTaskResult(todo=todo, suggestions=suggestions)


def add_task_from_input(
    *,
    storage: Storage,
    config: ConfigModel,
    input_text: str,
    project: Optional[str] = None,
) -> AddTaskResult:
    """Parse natural-language input and persist a new task."""
    result = prepare_task_from_input(config=config, input_text=input_text, project=project)
    storage.add_todo(result.todo)
    return result
