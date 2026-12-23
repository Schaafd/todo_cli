"""The Mac companion's pipe and workspace invariants also run on Linux."""

import json
import os
import plistlib
from datetime import date, timedelta

import click
import pytest
from click.testing import CliRunner

from todo_cli.cli import spotlight
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import ValidationError
from todo_cli.domain import Project, Todo
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage


@pytest.mark.parametrize("args", [[], ["--identity", "auto"]])
def test_native_setup_never_uses_keys_or_installs_from_the_public_cli(args, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(spotlight, "run", lambda *args, **kwargs: pytest.fail("unexpected native action"))
    result = CliRunner().invoke(spotlight.spotlight, ["install", *args])
    assert result.exit_code == 1 and "separate Mac companion" in result.output
    assert not (tmp_path / "Applications").exists()


@pytest.fixture
def config(tmp_path):
    return ConfigModel(data_dir=str(tmp_path / "test search"), backup_dir=str(tmp_path / "backups"))


def send(config, action="list", **values):
    request = spotlight.Request(profile=spotlight.profile_id(config), action=action, **values)
    return spotlight.respond(config, request)


def completion(row):
    return {field: row[field] for field in ("id", "number", "modified", "revision")}


def test_minimum_data_and_reversible_completion(config):
    page = Project("studio")
    work = Todo(1, "Make a proof", description="private", project="studio", notes=["private note"])
    work.custom_fields["reminderId"] = "private token"
    Storage(config).save_project(page, [work, Todo(2, "Archived", project="studio", archived=True)])
    result = send(config)
    assert "private" not in json.dumps(result)
    assert len(result["tasks"]) == 1
    row = result["tasks"][0]
    assert set(row) == {"id", "number", "modified", "title", "project", "due", "time", "overdue", "revision", "status"}
    assert send(config, "complete", **completion(row))["tasks"] == []
    stored = next(task for task in Storage(config).get_all_todos() if task.id == row["number"])
    assert stored.completed and stored.custom_fields["reminderId"] == "private token"
    with pytest.raises(ValidationError, match="changed"):
        send(config, "complete", **completion(row))
    storage = Storage(config)
    with storage.transaction():
        OperationHistory(config).undo_last(storage)
    assert send(config)["tasks"][0]["id"] == row["id"]


@pytest.mark.parametrize("time", ["4 pm", "four p.m."])
def test_capture_date_and_stale_identity(config, time):
    saved = send(config, "add", text=f"Pay my bills tomorrow at {time} #home")
    row = saved["tasks"][0]
    assert row["title"] == "Pay my bills" and row["project"] == "home"
    assert row["due"] == (date.today() + timedelta(days=1)).isoformat() and row["time"] == "16:00"
    assert row["id"] == saved["selected"] and row == send(config)["tasks"][0]
    page, tasks = Storage(config).load_project("home")
    tasks[0].created -= timedelta(days=1)
    Storage(config).save_project(page, tasks)
    assert send(config)["tasks"][0]["id"] != row["id"]
    with pytest.raises(ValidationError, match="changed"):
        send(config, "complete", **completion(row))
    assert Storage(config).get_all_todos()[0].is_open()


def test_status_actions_are_current_and_reversible(config):
    row = send(config, "add", text="Send the proof #studio")["tasks"][0]
    blocked = send(config, "block", **completion(row))["tasks"][0]
    assert blocked["status"] == "blocked" and blocked["id"] == row["id"]
    with pytest.raises(ValidationError, match="changed"):
        send(config, "complete", **completion(row))
    current = send(config, "unblock", **completion(blocked))["tasks"][0]
    assert current["status"] == "pending"
    with pytest.raises(ValidationError, match="exact title"):
        send(config, "delete", text="old title", **completion(current))
    assert not send(config, "delete", text=row["title"], **completion(current))["tasks"]
    storage = Storage(config)
    with storage.transaction():
        OperationHistory(config).undo_last(storage)
    assert send(config)["tasks"][0]["id"] == row["id"]


def test_rejects_edits_without_new_timestamp(config):
    row = send(config, "add", text="First #studio")["tasks"][0]
    storage = Storage(config)
    page, tasks = storage.load_project("studio")
    tasks[0].notes.append("Revised elsewhere")
    storage.save_project(page, tasks)
    fresh = send(config)["tasks"][0]
    assert fresh["modified"] == row["modified"] and fresh["revision"] != row["revision"]
    for action in ("block", "complete", "delete"):
        with pytest.raises(ValidationError, match="changed"):
            send(config, action, text=row["title"], **completion(row))
    assert send(config)["tasks"] == [fresh]
    legacy = completion(fresh)
    legacy.pop("revision")
    with pytest.raises(ValidationError, match="changed"):
        send(config, "block", **legacy)
    assert not send(config, "complete", **legacy)["tasks"]


def test_wrong_workspace_or_duplicate_ids(config):
    with pytest.raises(ValidationError, match="workspace"):
        spotlight.respond(config, spotlight.Request(profile="other", action="add", text="Ignore me"))
    assert not Storage(config).list_projects()
    for project in ("one", "two"):
        Storage(config).save_project(Project(project), [Todo(1, "Sample", project=project)])
    with pytest.raises(ValidationError, match="duplicate"):
        send(config)


def test_private_bridge_uses_stdin_and_rejects_arbitrary_fields(isolated_cli_config):
    config_path, data_dir, _ = isolated_cli_config
    invoke = CliRunner().invoke
    args = ["--config", str(config_path), "spotlight", "bridge"]
    request = {"profile": spotlight.digest(str(data_dir.resolve())), "action": "add", "text": "Buy milk #home"}
    result = invoke(main, args, input=json.dumps(request))
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["tasks"][0]["title"] == "Buy milk"
    denied = invoke(main, args, input=json.dumps({**request, "args": ["--config", "elsewhere"]}))
    assert denied.exit_code != 0 and "Invalid search request" in denied.output
    oversized = invoke(main, args, input=json.dumps(request).ljust(65536) + "1")
    assert oversized.exit_code != 0 and "Invalid search request" in oversized.output
    assert len(json.loads(invoke(main, args, input=json.dumps({
        "profile": request["profile"], "action": "list",
    })).output)["tasks"]) == 1
    assert "bridge" not in invoke(main, [*args[:-1], "--help"]).output


def test_installer_does_not_touch_other_app_or_profile(tmp_path):
    name = tmp_path / "Task Zen Search.app"
    identity = {"CFBundleIdentifier": "primary", "TaskZenProfile": "key", "CFBundleExecutable": "Search"}
    assert not spotlight.installed(name, identity)
    (name / "Contents").mkdir(parents=True)
    for old in [b"not a plist", plistlib.dumps({**identity, "TaskZenProfile": "another"})]:
        path = name / "Contents" / "Info.plist"
        path.write_bytes(old)
        with pytest.raises(click.ClickException, match="left untouched"):
            spotlight.installed(name, identity)
        assert path.read_bytes() == old
    if os.name != "nt":
        link = tmp_path / "other"
        link.symlink_to(name, target_is_directory=True)
        with pytest.raises(click.ClickException, match="ordinary"):
            spotlight.installed(link, identity)
