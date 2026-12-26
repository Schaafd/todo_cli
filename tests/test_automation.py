"""Apple-independent equivalents of the task actions. All data is disposable."""

import json
from datetime import date, datetime, timedelta

import pytest
from click.testing import CliRunner

from todo_cli.cli.companion import LISTS
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.domain import Project, Todo, TodoStatus
from todo_cli.domain.schedule import set_schedule
from todo_cli.storage import Storage


@pytest.fixture
def workspace(isolated_cli_config):
    config, data, backups = isolated_cli_config
    storage = Storage(ConfigModel(data_dir=str(data), backup_dir=str(backups)))
    today = datetime.combine(date.today(), datetime.min.time()).astimezone()
    tasks = [Todo(id=i, text=f"Sample {i}", project="studio") for i in range(1, 12)]
    for task in tasks[:4]:
        task.due_date = today
    tasks[1].pin()
    tasks[2].time_estimate = 30
    tasks[2].time_spent = 10
    tasks[2].notes = ["Not for the summary"]
    tasks[2].description = "Leave this in the task"
    set_schedule(tasks[2], "16:00", 30)
    tasks[4].due_date = today - timedelta(days=1)
    tasks[5].due_date = today + timedelta(days=7)
    tasks[6].complete()
    tasks[7].archived = True
    tasks[8].status = TodoStatus.CANCELLED
    tasks[9].set_blocked(True)
    tasks[10].status = TodoStatus.IN_PROGRESS
    storage.save_project(Project(name="studio"), tasks)

    def invoke(*args, success=True):
        result = CliRunner().invoke(main, ["--config", str(config), *args])
        assert (result.exit_code == 0) == success, (result.output, result.exception)
        return result.output

    return invoke


def test_brief_omits_freeform_data_and_returns_real_count(workspace):
    result = json.loads(workspace("brief", "--json"))
    assert result["list"] == "today"
    assert result["count"] == 4
    assert len(result["tasks"]) == 3
    assert result["tasks"][0]["id"] == 2
    assert result["tasks"][0]["pinned"]
    row = json.loads(workspace("brief", "3", "--json"))["tasks"][0]
    assert row == {
        "id": 3, "title": "Sample 3", "project": "studio", "status": "pending", "done": False,
        "priority": "medium", "pinned": False, "due_day": date.today().isoformat(),
        "due_time": "16:00", "minutes_left": 20,
    }
    text = workspace("brief", "3")
    assert "16:00" in text and "Sample 3" in text
    assert "Not for" not in text and "Leave this" not in text
    assert "completed" in workspace("brief", "7").lower()
    assert "archived" in workspace("brief", "8").lower()


def test_all_twelve_lists_match_the_keyboard_dashboard(workspace):
    expected = {"today": 4, "pinned": 1, "open": 8, "overdue": 1, "upcoming": 1, "progress": 1,
                "undated": 2, "blocked": 1, "done": 1, "archived": 1, "cancelled": 1, "all": 11}
    assert set(expected) == set(LISTS)
    for name in LISTS:
        report = json.loads(workspace("brief", "--list", name, "--project", "studio", "--limit", "0", "--json"))
        assert len(report["tasks"]) == report["count"] == expected[name]
    workspace("brief", "3", "--list", "all", success=False)
    workspace("brief", "999", success=False)
    workspace("brief", "3", "-p", "unknown", success=False)


def test_explicit_status_and_pin_are_safe_to_repeat_and_undo(workspace):
    for _ in range(2):
        workspace("pin", "1", "--on")
    assert json.loads(workspace("brief", "1", "--json"))["tasks"][0]["pinned"] is True
    workspace("undo")
    assert not json.loads(workspace("brief", "1", "--json"))["tasks"][0]["pinned"]
    workspace("pin", "2", "--off")
    assert not json.loads(workspace("brief", "2", "--json"))["tasks"][0]["pinned"]
    workspace("edit", "1", "--status", "in_progress")
    assert "in progress" in workspace("brief", "1").lower()
    workspace("edit", "1", "--status", "pending")
    assert "pending" in workspace("brief", "1").lower()
    workspace("edit", "1", "--status", "blocked")
    assert "blocked" in workspace("brief", "1").lower()
    workspace("edit", "7", "--status", "pending", success=False)
    workspace("edit", "8", "--status", "pending", success=False)
    workspace("edit", "9", "--status", "pending", success=False)
    workspace("edit", "1", "--status", "completed", success=False)
