"""Exercise the MCP protocol against disposable profiles, never the user's files."""

import asyncio
import csv
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from click.testing import CliRunner
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp.exceptions import ToolError

from todo_cli.cli.mcp_server import build_server
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import ValidationError
from todo_cli.domain import Project, Todo
from todo_cli.domain.recurring import RecurringTaskManager
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage


@pytest.fixture
def config(tmp_path):
    return ConfigModel(data_dir=str(tmp_path / "workspace"), backup_dir=str(tmp_path / "backups"))


@pytest.fixture
def call(config):
    server = build_server(config)

    async def invoke(tool, **args):
        result = await server.call_tool(tool, args)
        return result[1]

    return invoke


async def test_mcp_list_views_match_the_board_and_terminal(config, call):
    pending, doing, blocked = Todo(1, "Plan"), Todo(2, "Write"), Todo(3, "Print")
    doing.start()
    blocked.set_blocked(True)
    Storage(config).save_project(Project("inbox"), [pending, doing, blocked])
    assert [row["id"] for row in (await call("list_tasks", view="blocked"))["tasks"]] == [3]
    assert [row["id"] for row in (await call("list_tasks", view="in_progress"))["tasks"]] == [2]


async def test_stdio_protocol_and_two_profiles(tmp_path):
    home = tmp_path / "home"
    root = tmp_path / "Shared folder"
    (root / "projects").mkdir(parents=True)
    env = {
        "HOME": str(home),
        "USERPROFILE": str(home),
        "TASK_ZEN_DIR": str(root),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
        "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
    }
    for module, args in [("zen", []), ("cli", ["--read-only"])]:
        command = f"from todo_cli.{module} import main; main()"
        params = StdioServerParameters(command=sys.executable, args=["-c", command, "mcp", *args], env=env)
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            assert (await session.initialize()).serverInfo.name == "Task Zen"
            tools = {t.name: t for t in (await session.list_tools()).tools}
            assert len(tools) == (21 if args else 44)
            assert tools["get_week_ahead"].annotations.readOnlyHint
            assert all(t.annotations.openWorldHint is False for t in tools.values())
            assert "list_tasks" in tools and tools["list_tasks"].annotations.readOnlyHint
            assert not {"run", "execute", "shell", "get_credentials"} & tools.keys()
            docs = await session.read_resource("taskzen://help/search")
            assert "is:open" in docs.contents[0].text
            initial = await session.call_tool("workspace_info", {})
            assert initial.structuredContent["total"] == 0
            assert initial.structuredContent["read_only"] == bool(args)
            if args:
                assert all(t.annotations.readOnlyHint for t in tools.values())
                assert "add_task" not in tools
                assert (await session.call_tool("add_task", {"text": "Denied"})).isError
                assert "preview_recurring" in tools and "generate_recurring" not in tools
                assert "focus_history" in tools and "start_focus" not in tools
                assert not list((home / ".todo/projects").glob("*.md"))
                continue
            for tool, data in [("get_board", {}), ("get_week_ahead", {}),
                               ("add_task", {"text": "No partial write", "subtasks": ["One"]})]:
                denied = await session.call_tool(tool, data)
                assert denied.isError and "Plus" in denied.content[0].text
            assert not list((root / "projects").glob("*.md"))
            assert tools["delete_task"].annotations.destructiveHint
            response = await session.call_tool("add_task", {"text": "Check a sample #studio tomorrow at 4 pm"})
            assert not response.isError
            task = response.structuredContent["task"]
            assert task["due_time"] == "16:00" and task["reminder_minutes"] == 0
            assert (root / "projects/studio.md").exists()
            invalid = await session.call_tool("update_task", {"task_id": task["id"], "changes": {"command": "date"}})
            assert invalid.isError
            assert (await session.call_tool("list_tasks", {})).structuredContent["total"] == 1
            focus = (await session.call_tool("start_focus", {"minutes": 5, "task_id": task["id"]})).structuredContent
            assert focus["planned_minutes"] == 5
            end = await session.call_tool("control_focus", {"session_id": focus["session_id"], "action": "interrupt"})
            assert end.structuredContent["saved"]["interrupted"]


async def test_calendar_includes_early_alerts_and_exports_are_data_only(call):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    await call(
        "add_task",
        text="Tea",
        project="studio",
        fields={
            "text": "=2+2",
            "due_date": tomorrow,
            "due_time": "00:15",
            "reminder_minutes": 30,
            "notes": ["Checked twice"],
        },
    )
    await call("add_task", text="Write today at 3 pm #studio")
    today = await call("get_agenda", days=1, project="studio")
    due, reminder = today["events"]
    assert due["time"] == "15:00" and due["kind"] == "due" and due["on_time_alert"]
    assert reminder["kind"] == "alert" and reminder["time"] == "23:45" and reminder["due_date"] == tomorrow
    assert (await call("get_agenda", days=2, offset=2, limit=1))["events"][0]["time"] == "00:15"
    csv_page = await call("export_tasks", limit=1)
    assert csv_page["next_offset"] == 1
    parsed = list(csv.DictReader(csv_page["content"].splitlines()))
    assert parsed[0]["text"] == "'=2+2" and "Checked twice" not in csv_page["content"]
    exported = json.loads((await call("export_tasks", format="json"))["content"])
    assert exported[0]["notes"] == ["Checked twice"] and "custom_fields" not in exported[0]
    await call("set_task_status", task_id=2, status="completed")
    assert "- [x] Write" in (await call("export_tasks", view="done", format="checklist"))["content"]
    totals = await call("get_insights", days=1)
    assert totals["created"] == 2 and totals["completed"] == 1
    assert totals["current"]["open"] == 1 and len(totals["activity"]) == 1


async def test_edit_labels_preserves_existing_values_and_summary_detects_broken_links(call, config):
    await call("add_tasks", lines=["Paint @retained @old", "Dry @studio"])
    initial = await call("edit_labels", task_ids=[1, 2], field="tags", add=["new"], remove=["old"])
    assert initial["changed"] == [1, 2]
    assert set((await call("get_task", task_id=1))["tags"]) == {"retained", "new"}
    assert (await call("edit_labels", task_ids=[2], field="tags", add=["new"]))["changed"] == []
    with pytest.raises(ToolError):
        await call("edit_labels", task_ids=[1, 404], field="tags", add=["bad"])
    assert "bad" not in (await call("get_task", task_id=1))["tags"]
    assert (await call("workspace_health"))["ok"]
    Storage(config).save_project(Project("other"), [Todo(3, "Missing", project="other", depends_on=[900])])
    report = await call("workspace_health")
    assert not report["ok"] and report["issues"][0]["related"] == 900


async def test_cli_recurring_schedule_preview_stale_token_and_atomic_generation(call, config, monkeypatch):
    created = await call("create_recurring", text="Plant check", pattern="daily", project="studio", max_occurrences=2)
    action = {"schedule_id": created["schedule_id"], "expected_text": "Plant check"}
    preview = await call("preview_recurring", days=5)
    assert len(preview["preview"]) == 2 and not Storage(config).list_projects()
    assert (await call("list_recurring"))["schedules"][0]["occurrences"] == 0
    await call("change_recurring", **action, action="pause")
    with pytest.raises(ToolError):
        await call("generate_recurring", days=5, review=preview["review"])
    assert not (await call("preview_recurring", days=5))["preview"]
    await call("change_recurring", **action, action="resume")
    review = (await call("preview_recurring", days=5))["review"]
    with monkeypatch.context() as changes:

        def fail(_self):
            raise OSError("schedule write failed")

        changes.setattr(RecurringTaskManager, "save", fail)
        with pytest.raises(ToolError):
            await call("generate_recurring", days=5, review=review)
        assert not Storage(config).list_projects()
    assert (await call("generate_recurring", days=5, review=review))["created"] == [1, 2]
    assert not (await call("preview_recurring", days=5))["preview"]
    with pytest.raises(ToolError):
        await call("generate_recurring", days=5, review=review)
    with pytest.raises(ToolError):
        await call("change_recurring", **action, action="resume")
    await call("change_recurring", **action, action="delete")
    assert not (await call("list_recurring"))["schedules"]
    assert (await call("list_tasks", project="studio"))["total"] == 2


async def test_schedule_paginates_large_batches_without_repeating(call):
    await call("create_recurring", text="Stretch", pattern="daily", max_occurrences=105)
    for count in [100, 5]:
        batch = await call("preview_recurring", days=110)
        assert len(batch["preview"]) == count
        assert (await call("generate_recurring", days=110, review=batch["review"]))["count"] == count
    assert not (await call("preview_recurring", days=110))["preview"]
    pages = [await call("list_tasks", limit=100, offset=offset) for offset in (0, 100)]
    assert len({task["due_date"] for page in pages for task in page["tasks"]}) == 105


async def test_focus_pause_resume_automatic_finish_and_isolation(call, config, monkeypatch):
    from todo_cli.services.pomodoro import PomodoroTimer

    assert (await call("focus_status"))["state"] == "idle"
    focus = await call("start_focus", minutes=4)
    key = focus["session_id"]
    assert focus["state"] == "focus" and 239 <= focus["remaining_seconds"] <= 240
    with pytest.raises(ToolError):
        await call("start_focus")
    with pytest.raises(ToolError):
        await call("control_focus", session_id="different", action="interrupt")
    assert (await call("control_focus", session_id=key, action="pause"))["state"] == "paused"
    assert (await call("control_focus", session_id=key, action="resume"))["state"] == "focus"
    await call("control_focus", session_id=key, action="finish")
    with pytest.raises(ToolError):
        await call("control_focus", session_id=key, action="finish")
    monkeypatch.setattr(PomodoroTimer, "get_remaining_seconds", lambda _timer: 0)
    await call("start_focus", kind="break")
    await asyncio.sleep(0.02)
    assert (await call("focus_status"))["state"] == "idle"
    history = await call("focus_history")
    assert history["stats"]["completed_sessions"] == 1
    assert len(history["recent"]) == 2 and history["recent"][0]["state"] == "short_break"
    assert not list((Path(config.data_dir) / "projects").glob("*.md"))


def test_client_config_preserves_selected_profile(isolated_cli_config, monkeypatch):
    path, _, _ = isolated_cli_config
    runner = CliRunner()
    binary = path.parent / "todo"
    binary.touch()
    monkeypatch.setattr("sys.argv", [str(binary)])
    plain = runner.invoke(main, ["--config", str(path), "mcp", "--print-config", "--read-only"])
    assert plain.exit_code == 0, plain.output
    entry = json.loads(plain.output)["mcpServers"]["todo"]
    assert entry["args"] == ["--config", str(path), "mcp", "--read-only"]
    assert Path(entry["command"]) == binary
    monkeypatch.setenv("TASK_ZEN_DIR", str(path.parent))
    zen = runner.invoke(main, ["--config", str(path), "mcp", "--print-config"], prog_name="todo-zen")
    assert zen.exit_code == 0
    entry = json.loads(zen.output)["mcpServers"]["task-zen"]
    assert entry["args"] == ["mcp"] and entry["env"] == {"TASK_ZEN_DIR": str(path.parent)}


async def test_capture_rollback_and_reversible_parent_tree(call, config):
    preview = await call("preview_task", text="Pay bills tomorrow at 4 pm #home")
    assert preview["due_date"][:10] == (date.today() + timedelta(days=1)).isoformat()
    assert not Storage(config).list_projects()
    with pytest.raises(ToolError):
        await call("add_tasks", lines=["Valid #studio", "   "])
    assert not Storage(config).list_projects()
    result = await call("add_task", text="Pay bills tomorrow at 4 pm #home", subtasks=["Get stamps", "Mail"])
    assert result["task"]["children"] == [2, 3]
    assert [child["parent_id"] for child in result["subtasks"]] == [1, 1]
    before = await call("get_task", task_id=1)
    with pytest.raises(ToolError, match="parent"):
        await call("add_task", text="Outside #studio", parent_id=1)
    with pytest.raises(ToolError, match="ancestor"):
        await call("move_task", task_id=1, project="home", parent_id=3)
    with pytest.raises(ToolError, match="subtasks"):
        await call("delete_task", task_id=1, expected_title=before["text"], expected_modified=before["modified"])
    await call("move_task", task_id=1, project="studio")
    assert {t.project for t in Storage(config).get_all_todos()} == {"studio"}
    changes = (await call("recent_changes"))["changes"]
    assert len(changes) == 2
    with pytest.raises(ToolError):
        await call("undo_last", operation_id=changes[1]["operation_id"])
    await call("undo_last", operation_id=changes[0]["operation_id"])
    assert (await call("get_task", task_id=1))["children"] == [2, 3]
    await call("undo_last", operation_id=changes[1]["operation_id"])
    assert not Storage(config).get_all_todos()


async def test_schedule_patch_preserves_hidden_metadata_and_rejects_stale_edits(call, config):
    storage = Storage(config)
    task = Todo(1, "Read", custom_fields={"zenReminder": "private-id", "provider": "opaque"})
    storage.save_project(Project("inbox"), [task])
    before = await call("get_task", task_id=1)
    assert "private-id" not in str(before)
    changes = {"priority": "critical", "due_date": "2027-04-08", "due_time": "4 pm", "reminder_minutes": 30}
    after = await call("update_task", task_id=1, expected_modified=before["modified"], changes=changes)
    assert after["due_time"] == "16:00" and after["reminder_minutes"] == 30
    assert "private-id" not in json.dumps(after)
    assert storage.get_todo(1).custom_fields["zenReminder"] == "private-id"
    with pytest.raises(ToolError, match="changed"):
        await call("update_task", task_id=1, changes={"text": "New"}, expected_modified=before["modified"])
    with pytest.raises(ToolError):
        await call("move_task", task_id=1, project="elsewhere")
    for invalid in [
        {"due_time": "27:00"},
        {"reminder_minutes": 4},
        {"text": "one\ntwo"},
        {"tags": ["#bad"]},
        {"due_date": "2027-04-31"},
        {"pinned": None},
        {"xyz": True},
        {"text": ""},
        {},
    ]:
        with pytest.raises(ToolError):
            await call("update_task", task_id=1, changes=invalid)
    assert await call("get_task", task_id=1) == after
    cleared = await call("update_task", task_id=1, changes={"due_date": None})
    assert not cleared["due_date"] and "reminder_minutes" not in cleared and "due_time" not in cleared
    assert storage.get_todo(1).custom_fields == task.custom_fields


async def test_links_board_search_activity_and_labels(call, config):
    await call("create_project", name="home")
    with pytest.raises(ToolError, match="already"):
        await call("create_project", name="home")
    await call("add_tasks", lines=["Sketch #home", "Print #home", "Frame #studio"])
    await call("set_dependencies", task_id=2, requires=[1])
    await call("set_dependencies", task_id=3, requires=[2])
    with pytest.raises(ToolError, match="cycle"):
        await call("set_dependencies", task_id=1, requires=[3])
    assert (await call("get_task", task_id=1))["blocks"] == [2]
    await call("set_dependencies", task_id=3, requires=[])
    assert not (await call("get_task", task_id=2))["blocks"]
    await call("reorder_task", task_id=2, reference_id=1)
    board = await call("get_board")
    assert [t["id"] for t in board["columns"]["pending"]["tasks"] if t["project"] == "home"] == [2, 1]
    await call("bulk_update", task_ids=[1, 3], changes={"tags": ["art"], "context": ["office"], "pinned": True})
    await call("append_note", task_id=3, note="Call the gallery")
    await call("log_time", task_id=3, minutes=16)
    assert (await call("get_task", task_id=3))["notes"] == ["Call the gallery"]
    await call("save_search", name="Gallery", query="tag:art")
    assert (await call("saved_searches"))["searches"] == {"Gallery": "tag:art"}
    results = await call("list_tasks", view="pinned", query="@Gallery", limit=1, sort="id")
    assert results["total"] == 2 and results["next_offset"] == 1
    assert (await call("list_tasks", query="gallery", details=True))["tasks"][0]["time_spent"] == 16
    assert (await call("delete_search", name="Gallery"))["removed"]
    assert (await call("list_labels"))["tags"] == {"art": 2}
    assert (await call("get_project", project="studio"))["minutes_logged"] == 16
    assert len((await call("list_projects"))["projects"]) == 2
    assert (await call("recommend_tasks", limit=1))["recommendations"]
    assert (await call("backup_project", project="home"))["backed_up"]
    assert list(Path(config.backup_dir).glob("*/home.md"))


async def test_complete_reopen_delete_and_undo(call, config):
    await call("add_task", text="One")
    await call("set_task_status", task_id=1, status="completed")
    assert (await call("list_tasks", view="done"))["total"] == 1
    await call("set_task_status", task_id=1, status="completed")
    assert len(OperationHistory(config).list_records()) == 2
    reopened = await call("set_task_status", task_id=1, status="pending")
    assert reopened["progress"] == 0
    with pytest.raises(ToolError):
        await call("delete_task", task_id=1, expected_title="Mismatched", expected_modified=reopened["modified"])
    await call("delete_task", task_id=1, expected_title="One", expected_modified=reopened["modified"])
    assert (await call("list_tasks", view="all"))["total"] == 0
    assert list(Path(config.backup_dir).glob("*/inbox.md"))
    await call("undo_last", operation_id=(await call("recent_changes"))["changes"][0]["operation_id"])
    assert (await call("get_task", task_id=1))["text"] == "One"


async def test_bad_project_duplicate_ids_and_symlink_fail_closed(config, call, tmp_path):
    for name in (".hidden", "../escape", "one/two", "hello\nthere"):
        with pytest.raises(ToolError):
            await call("create_project", name=name)
    storage = Storage(config)
    for name in ("a", "b"):
        storage.save_project(Project(name), [Todo(1, "Same ID", project=name)])
    with pytest.raises(ToolError, match="duplicate"):
        await call("set_task_status", task_id=1, status="completed")
    assert not any(t.completed for t in storage.get_all_todos())
    target = tmp_path / "outside.md"
    target.write_text("private")
    if os.name != "nt":
        link = Path(config.data_dir) / "projects/outside.md"
        link.symlink_to(target)
        with pytest.raises(ToolError, match="regular"):
            await call("list_tasks")
        with pytest.raises(ValidationError):
            build_server(config)
        assert target.read_text() == "private"


async def test_failed_second_file_restores_first(config, call, monkeypatch):
    await call("add_tasks", lines=["First #a", "Second #b"])
    before = sorted((t.to_dict() for t in Storage(config).get_all_todos()), key=lambda t: t["id"])
    original = Storage.save_project

    def simulated_disk_failure(self, project, rows):
        if project.name == "b":
            raise ValueError("Out of space")
        return original(self, project, rows)

    monkeypatch.setattr(Storage, "save_project", simulated_disk_failure)
    with pytest.raises(ToolError, match="space"):
        await call("bulk_update", task_ids=[1, 2], changes={"priority": "high"})
    assert sorted((t.to_dict() for t in Storage(config).get_all_todos()), key=lambda t: t["id"]) == before
    assert len(OperationHistory(config).list_records()) == 1


async def test_reschedule_requires_exact_review_before_writing(call, config):
    past = date.today() - timedelta(days=2)
    row = await call("add_task", text="Pay invoice", fields={"due_date": str(past)})
    draft = await call("preview_reschedule", overdue=True)
    assert draft["changes"] == 1
    with pytest.raises(ToolError):
        await call("apply_reschedule", overdue=True, revision="old")
    assert Storage(config).get_all_todos()[0].due_date.date() == past
    assert row["task"]["id"] == draft["moves"][0]["id"]
    response = await call("apply_reschedule", overdue=True, revision=draft["revision"])
    assert response == {"saved": 1}
    with pytest.raises(ToolError):
        await call("apply_reschedule", overdue=True, revision=draft["revision"])
