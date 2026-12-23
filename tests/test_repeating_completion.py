"""Cross-client recurrence and safe undo for the shared Task Zen data format."""

from datetime import UTC, date, datetime, timedelta

import pytest
from click.testing import CliRunner

from todo_cli.application.task_tools import WorkspaceTasks
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import TodoCliError
from todo_cli.domain import Project, Todo, TodoStatus
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage
from todo_cli.tui.changes import change_one
from todo_cli.zen import profile


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "local"
    (root / "projects").mkdir(parents=True)
    path = profile(root)
    store = Storage(ConfigModel.from_yaml(path.read_text()))
    due = datetime(2028, 1, 31, tzinfo=UTC)
    task = Todo(1, "Statement", recurrence="monthly", due_date=due, start_date=due-timedelta(days=2),
                scheduled_date=due-timedelta(days=1), defer_until=due-timedelta(days=4),
                time_spent=20, time_estimate=30,
                custom_fields={"zenManagedRepeat": True, "zenDueTime": "13:45", "zenAlertMinutes": 30,
                               "zenReminder": "previous link"})
    store.save_project(Project("inbox"), [task])
    store.save_project(Project("work"), [Todo(12, "Other", project="work")])

    def run(*args):
        result = CliRunner().invoke(main, ["--config", str(path), *args], prog_name="todo-zen")
        assert result.exit_code == 0, (result.exception, result.output)
        return result.output

    return store, run


@pytest.mark.parametrize("method", ["done", "tui", "mcp", "bulk"])
def test_completion_generates_once_offline_and_undo_is_atomic(method, workspace):
    store, run = workspace
    initial = store.load_project("inbox")[1][0]
    if method == "done":
        run("done", "1")
    elif method == "bulk":
        run("bulk", "complete", "1", "--confirm")
    elif method == "tui":
        change_one(store, "inbox", 1, "toggle", expected=initial)
    else:
        with store.transaction():
            book = WorkspaceTasks(store)
            book.edit(1).complete()
            book.save()
    old, future = sorted(store.load_project("inbox")[1], key=lambda row: row.id)
    assert old.completed and old.custom_fields["zenNextID"] == future.id == 13
    assert future.status == TodoStatus.PENDING and not future.completed and future.completed_date is None
    assert future.recurrence_count == 1 and future.time_spent == 0 and future.time_estimate == 30
    assert future.due_date.date() == date(2028, 2, 29)
    assert future.scheduled_date.date() == date(2028, 2, 28)
    assert future.start_date.date() == date(2028, 2, 27) and future.defer_until.date() == date(2028, 2, 25)
    assert future.custom_fields == {"zenManagedRepeat": True, "zenDueTime": "13:45", "zenAlertMinutes": 30}
    run("undo")
    assert store.load_project("inbox")[1] == [initial]


def test_change_rule_reopen_does_not_duplicate_and_off_disables(workspace):
    store, run = workspace
    run("repeat", "1", "weekly")
    run("done", "1")
    run("reopen", "1")
    run("done", "1")
    old, future = sorted(store.load_project("inbox")[1], key=lambda row: row.id)
    assert old.completed and future.due_date.date() == date(2028, 2, 7)
    run("repeat", "13", "off")
    run("done", "13")
    assert len(store.load_project("inbox")[1]) == 2


def test_existing_repeat_can_continue_after_lapse_but_forged_link_cannot_create_children(workspace, monkeypatch):
    store, run = workspace
    project, tasks = store.load_project("inbox")
    tasks[0].parent_id = 2
    tasks.append(Todo(2, "Expenses"))
    with monkeypatch.context() as paid:
        paid.setattr("todo_cli.access.plus", lambda: True)
        store.save_project(project, tasks)
    run("done", "1")
    old, parent, added = sorted(store.load_project("inbox")[1], key=lambda row: row.id)
    assert added.parent_id == 2 and old.completed
    old.custom_fields["zenNextID"] = 14
    with pytest.raises(TodoCliError, match="Plus"):
        store.save_project(project, [old, parent, added, Todo(14, "Injected", parent_id=2)])
    run("undo")
    change_one(store, "inbox", 1, "delete")
    OperationHistory(store.config).undo_last(store)
    assert store.find_task(1)[2].parent_id == 2


@pytest.mark.parametrize("extra", [{"archived": True}, {"parent_recurring_id": 9}, {"recurring_template": True},
                                   {"custom_fields": {}}, {"recurrence": "unknown"}])
def test_skip_archived_unmanaged_and_legacy_records(workspace, extra):
    store, run = workspace
    obj, rows = store.load_project("inbox")
    for k, value in extra.items():
        setattr(rows[0], k, value)
    store.save_project(obj, rows)
    run("done", "1")
    assert len(store.load_project("inbox")[1]) == 1


@pytest.mark.parametrize("rule,source,target", [
    ("weekdays", "2027-01-01", "2027-01-04"), ("weekdays", "2027-01-02", "2027-01-04"),
    ("weekdays", "2027-01-03", "2027-01-04"), ("daily", "2027-12-31", "2028-01-01"),
    ("weekly:friday", "2027-01-01", "2027-01-08"), ("yearly", "2028-02-29", "2029-02-28"),
    ("monthly", "2027-12-31", "2028-01-31"),
])
def test_repeat_rule_matches_apple_calendar(rule, source, target):
    from todo_cli.application.repetition import next_date

    assert next_date(rule, date.fromisoformat(source)) == date.fromisoformat(target)


def test_detached_undo_snapshot():
    row = Todo(1, "Update", custom_fields={"zenTitleStyle": {"runs": [1]}}, tags=["original"])
    original = Todo.from_dict(row.to_dict())
    row.custom_fields["zenTitleStyle"]["runs"].append(2)
    row.tags.append("new")
    assert original.custom_fields["zenTitleStyle"]["runs"] == [1]
    assert original.tags == ["original"]


def test_link_rewritten_when_transferring_a_completed_repeat(workspace, tmp_path):
    import json

    from todo_cli.application.transfer import portable, read, review

    store, run = workspace
    run("done", "1")
    rows = store.load_project("inbox")[1]
    source = tmp_path / "repeats.json"
    source.write_text(json.dumps([portable(t).to_dict() for t in rows]))
    imported = read(source)
    preview = review(imported, WorkspaceTasks(store), project="copy", keep_duplicates=True)
    old, next_row = sorted(preview.additions, key=lambda row: row.completed, reverse=True)
    assert old.id > 13 and old.custom_fields["zenNextID"] == next_row.id
    assert next_row.recurrence_count == 1


def test_input_marks_task_managed_but_never_impersonates_a_template(workspace):
    store, run = workspace
    run("add", "Breathe %daily")
    task = store.find_task(13)[2]
    assert task.recurrence == "daily" and task.custom_fields["zenManagedRepeat"] is True
    run("done", "13")
    assert store.find_task(14)[2].due_date.date() == date.today() + timedelta(days=1)
