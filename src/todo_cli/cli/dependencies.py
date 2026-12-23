"""Task dependency management, including links between projects."""

from graphlib import CycleError, TopologicalSorter

import click

from ..application.task_set import TaskSet
from ..config import get_config
from ..core.errors import ValidationError
from ..storage import Storage


def _check_cycles(tasks: TaskSet, roots: list[int]) -> None:
    pending, graph = roots.copy(), {}
    while pending:
        task_id = pending.pop()
        if task_id in graph:
            continue
        task = tasks.require(task_id)
        graph[task_id] = task.depends_on
        pending.extend(task.depends_on)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        chain = " -> ".join(map(str, exc.args[1]))
        raise ValidationError(f"Circular dependency: {chain}") from exc


@click.group(name="dep")
def dependencies():
    """Link tasks, inspect prerequisites and check for cycles."""


def _change_link(todo_id: int, depends_on_id: int, project: str | None, add: bool):
    storage = Storage(get_config())
    with storage.transaction():
        tasks = TaskSet(storage)
        task = tasks.require(todo_id, project)
        other = tasks.require(depends_on_id) if add else tasks.find(depends_on_id)
        tasks.editing(task)
        if other:
            tasks.editing(other)
        if add and other is not None:
            if depends_on_id not in task.depends_on:
                task.depends_on.append(depends_on_id)
            if todo_id not in other.blocks:
                other.blocks.append(todo_id)
            _check_cycles(tasks, [todo_id])
        else:
            task.depends_on = [i for i in task.depends_on if i != depends_on_id]
            if other:
                other.blocks = [i for i in other.blocks if i != todo_id]
        tasks.save()
    action = "depends on" if add else "no longer depends on"
    click.echo(f"Task {todo_id} {action} {depends_on_id}.")


@dependencies.command(name="add")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("depends_on_id", type=click.IntRange(min=1))
@click.option("--project", "-p", help="Project of the first task")
def add_dependency(todo_id, depends_on_id, project):
    """Make TODO_ID depend on DEPENDS_ON_ID."""
    _change_link(todo_id, depends_on_id, project, True)


@dependencies.command(name="remove")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.argument("depends_on_id", type=click.IntRange(min=1))
@click.option("--project", "-p", help="Project of the first task")
def remove_dependency(todo_id, depends_on_id, project):
    """Remove a prerequisite and its reverse link."""
    _change_link(todo_id, depends_on_id, project, False)


@dependencies.command(name="list")
@click.option("--project", "-p", help="Filter by project")
@click.option("--todo-id", "-t", type=click.IntRange(min=1), help="Show a specific task")
@click.option("--blocked-only", is_flag=True, help="Show only tasks with unmet prerequisites")
def list_dependencies(project, todo_id, blocked_only):
    """List links, including prerequisites in other projects."""
    tasks = TaskSet(Storage(get_config()))
    shown = 0
    for task in [tasks.require(todo_id, project)] if todo_id else tasks.tasks:
        if project and task.project != project:
            continue
        needs = [tasks.find(i) for i in task.depends_on]
        blocked = any(not r or not r.completed for r in needs)
        if (blocked_only and not blocked) or not (task.depends_on or task.blocks or todo_id):
            continue
        click.echo(f"{task.id}  {task.text}  #{task.project}  {'waiting' if blocked else 'ready'}")
        for other_id, other in zip(task.depends_on, needs):
            label = "missing" if not other else ("done" if other.completed else "open")
            click.echo(f"  needs   {other_id}  {other.text if other else ''}  [{label}]")
        for other_id in task.blocks:
            other = tasks.find(other_id)
            click.echo(f"  blocks  {other_id}  {other.text if other else '[missing]'}")
        shown += 1
    if not shown:
        click.echo("No matching dependencies.")


@dependencies.command(name="check")
@click.option("--project", "-p", help="Check dependencies originating in this project")
def check_dependencies(project):
    """Check for missing tasks, cycles and inconsistent reverse links."""
    tasks = TaskSet(Storage(get_config()))
    selected = [t for t in tasks.tasks if not project or t.project == project]
    _check_cycles(tasks, [t.id for t in selected])
    for task in selected:
        for dep_id in task.depends_on:
            if task.id not in tasks.require(dep_id).blocks:
                raise ValidationError(f"Missing reverse link. Repair with todo dep add {task.id} {dep_id}.")
        for other_id in task.blocks:
            if task.id not in tasks.require(other_id).depends_on:
                raise ValidationError(f"Stale reverse link. Repair with todo dep remove {other_id} {task.id}.")
    click.echo(f"Checked {len(selected)} tasks. No dependency issues.")


@dependencies.command(name="unblock")
@click.argument("todo_id", type=click.IntRange(min=1))
@click.option("--project", "-p", help="Project of the blocked task")
@click.option("--force", is_flag=True, help="Complete all listed direct prerequisites")
def unblock_todo(todo_id, project, force):
    """Inspect unfinished prerequisites. Only --force changes tasks."""
    storage = Storage(get_config())
    with storage.transaction():
        tasks = TaskSet(storage)
        todo = tasks.require(todo_id, project)
        _check_cycles(tasks, [todo.id])
        dependencies = [tasks.require(i) for i in todo.depends_on]
        pending = [task for task in dependencies if not task.completed]
        if not pending:
            click.echo(f"Task {todo_id} has no unfinished prerequisites.")
            return
        for task in pending:
            click.echo(f"  {task.id}  {task.text}  #{task.project}")
        if not force:
            click.echo("Use --force to complete these tasks.")
            return
        for task in pending:
            tasks.editing(task)
            task.complete()
        tasks.save()
    click.echo(f"Completed {len(pending)} prerequisites.")


def get_dependencies_commands():
    return dependencies
