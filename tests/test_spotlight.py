"""The Mac companion's pipe and workspace invariants also run on Linux."""

import hashlib
import json
import os
import plistlib
from datetime import date, timedelta
from pathlib import Path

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


def test_mac_shortcut_catalog_matches_the_compiled_module():
    # Updating the intent definitions requires re-running Apple's metadata
    # extractor. App-only UI changes don't invalidate the action definitions.
    root = Path(__file__).resolve().parents[1]
    actions = spotlight.ASSETS / "MacActions.swift"
    fingerprint = hashlib.sha256(actions.read_bytes()).hexdigest()
    assert (root / "macos/shortcuts.sha256").read_text().strip() == (
        f"{fingerprint}  src/todo_cli/macos/MacActions.swift"
    )
    catalog = spotlight.ASSETS / "Metadata.appintents"
    data = json.loads((catalog / "extract.actionsdata").read_bytes())
    assert data["generator"]["version"] == json.loads((catalog / "version.json").read_bytes())["toolsVersion"]
    module = spotlight.EXECUTABLE
    assert data["autoShortcutProviderMangledName"].startswith(f"{len(module)}{module}")
    assert set(data["actions"]) == {"MacAddTask", "MacFindTasks", "MacCompleteTask", "MacOpenTask"}
    assert len(data["autoShortcuts"]) == 4
    assert {item["actionIdentifier"] for item in data["autoShortcuts"]} == set(data["actions"])
    assert all(not item["effectiveBundleIdentifiers"] for item in data["actions"].values())
    assert set(data["entities"]) == {"MacTask"} and set(data["queries"]) == {"MacTaskQuery"}


def test_signing_only_selects_explicit_local_development_identity():
    first, second = "A" * 40, "B" * 40
    first_line = f'  1) {first} "Apple Development: Fixture (TEST123456)"\n'
    managed = f'  2) {second} "Apple Distribution: Other (TEST123456)"\n'
    assert spotlight.development_identity("auto", first_line + managed) == first
    both = first_line + managed.replace("Distribution", "Development")
    assert spotlight.development_identity(second.lower(), both) == second
    for selector, identities in (("auto", both), (second, first_line + managed), ("auto", ""), ("-", first_line)):
        with pytest.raises(click.ClickException, match="Choose one"):
            spotlight.development_identity(selector, identities)


@pytest.fixture
def config(tmp_path):
    return ConfigModel(data_dir=str(tmp_path / "test search"), backup_dir=str(tmp_path / "backups"))


def send(config, action="list", **values):
    request = spotlight.Request(profile=spotlight.profile_id(config), action=action, **values)
    return spotlight.respond(config, request)


def completion(row):
    return {field: row[field] for field in ("id", "number", "modified")}


def test_minimum_data_and_reversible_completion(config):
    page = Project("studio")
    work = Todo(1, "Make a proof", description="private", project="studio", notes=["private note"])
    work.custom_fields["reminderId"] = "private token"
    Storage(config).save_project(page, [work, Todo(2, "Archived", project="studio", archived=True)])
    result = send(config)
    assert "private" not in json.dumps(result)
    assert len(result["tasks"]) == 1
    row = result["tasks"][0]
    assert set(row) == {"id", "number", "modified", "title", "project", "due", "time", "overdue"}
    assert send(config, "complete", **completion(row))["tasks"] == []
    stored = next(task for task in Storage(config).get_all_todos() if task.id == row["number"])
    assert stored.completed and stored.custom_fields["reminderId"] == "private token"
    with pytest.raises(ValidationError, match="changed"):
        send(config, "complete", **completion(row))
    storage = Storage(config)
    with storage.transaction():
        OperationHistory(config).undo_last(storage)
    assert send(config)["tasks"][0]["id"] == row["id"]


def test_capture_date_and_stale_identity(config):
    saved = send(config, "add", text="Pay my bills tomorrow at 4 pm #home")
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
