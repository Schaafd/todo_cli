"""Indirect file access must respect exactly the same boundaries as Markdown."""
import os
from pathlib import Path

import pytest

from todo_cli import access
from todo_cli.config import load_config
from todo_cli.core.errors import StorageError, ValidationError
from todo_cli.domain import Project, Todo
from todo_cli.domain.recurring import RecurringTaskManager
from todo_cli.services.pomodoro import PomodoroTimer
from todo_cli.services.query_engine import QueryEngine
from todo_cli.storage import Storage
from todo_cli.validation import validate_task_text


@pytest.mark.parametrize(("name", "opener", "valid"), [
    ("pomodoro_history.json", lambda path: PomodoroTimer(data_dir=path, strict=True), "[]"),
    ("saved_queries.yaml", lambda path: QueryEngine(str(path)), "{}"),
    ("recurring_tasks.yaml", lambda path: RecurringTaskManager(str(path)), '{"recurring_tasks":[]}'),
])
@pytest.mark.parametrize("kind", ["link", "hardlink", "oversize"])
def test_unsafe_workspace_metadata_is_refused(tmp_path, name, opener, valid, kind):
    outside = tmp_path / "outside"
    outside.write_text(valid)
    target = tmp_path / name
    if kind == "link":
        target.symlink_to(outside)
    elif kind == "hardlink":
        os.link(outside, target)
    else:
        target.write_text(valid + " " * (16 * 1024 * 1024))
    with pytest.raises(StorageError):
        opener(tmp_path)
    assert outside.read_text() == valid


def test_task_zen_local_workspace_is_recognized_without_markers(isolated_cli_config, tmp_path, monkeypatch):
    config = load_config(isolated_cli_config[0])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    config.data_dir = str(tmp_path / "Library/Application Support/Task Zen/Local")
    config.task_zen = False
    assert access.required(config)


@pytest.mark.parametrize("attack", ["\x1b[31m", "\x9b", "\u202e", "\u202d"])
def test_unsafe_display_controls_cannot_enter_task_files(attack, isolated_cli_config):
    with pytest.raises(ValidationError):
        validate_task_text("Proceed " + attack + " with booking")
    storage = Storage(load_config(isolated_cli_config[0]))
    with pytest.raises((StorageError, ValidationError)):
        storage.save_project(Project("inbox"), [Todo(1, "Work", description="Note" + attack)])
    assert not storage.get_all_todos()


def test_localized_titles_and_legitimate_line_breaks_work(isolated_cli_config):
    storage = Storage(load_config(isolated_cli_config[0]))
    sample = Todo(1, "موعد العشاء 🌙", description="Tōkyō\n\tKyōto 👩‍🍳\nשבת")
    storage.save_project(Project("inbox"), [sample])
    assert storage.get_all_todos()[0].description == sample.description


def test_shared_aliases_are_rejected_without_repeating_expansion():
    from todo_cli.validation import validate_display

    leaf = ["sample"]
    with pytest.raises(ValidationError):
        validate_display({"first": leaf, "second": leaf})


@pytest.mark.parametrize("provider", ["git", "local_file"])
def test_generic_device_sync_also_guards_icloud_destinations(isolated_cli_config, tmp_path, monkeypatch, provider):
    from click.testing import CliRunner
    from todo_cli.cli.tasks import main

    cloud = tmp_path / "Library" / "Mobile Documents" / "Fake container"
    cloud.mkdir(parents=True)
    monkeypatch.setattr(access, "plus", lambda: False)
    result = CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), "sync", "setup",
                                      "--provider", provider, "--path", str(cloud)])
    assert result.exit_code != 0 and "Plus" in result.output
    assert not list(cloud.iterdir())


def test_zen_ignores_device_configuration_in_task_files(isolated_cli_config, tmp_path, monkeypatch):
    from todo_cli.services.operation_history import OperationHistory
    from todo_cli.sync.calendar_integration import CalendarSync
    from todo_cli.sync.service import SyncManager

    config = load_config(isolated_cli_config[0])
    config.task_zen = True
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    root = Path(config.data_dir)
    (root / "sync").mkdir()
    (root / "sync/device_id.txt").write_text("foreign-id")
    (root / "calendar_sync_history.json").write_text("not settings")
    device = SyncManager(Storage(config))
    assert device.device_id != "foreign-id"
    assert not device.sync_dir.is_relative_to(root)
    assert not CalendarSync().sync_history_file.is_relative_to(root)
    assert not OperationHistory(config).path.is_relative_to(root)
    assert (root / "sync/device_id.txt").read_text() == "foreign-id"


def test_sync_refuses_outside_and_linked_device_files(tmp_path):
    from todo_cli.sync.service import LocalFileAdapter, SyncConfig, SyncProvider

    folder = tmp_path / "shared"
    folder.mkdir()
    fake = tmp_path / "outside.json"
    fake.write_text("stay")
    adapter = LocalFileAdapter(SyncConfig(provider=SyncProvider.LOCAL_FILE, sync_path=str(folder)))
    for file in ["../outside.json", str(fake), "todos_local.json"]:
        if file == "todos_local.json":
            os.link(fake, folder / file)
        assert adapter.download_data(file) is None
        assert not adapter.upload_data("changed", file)
        assert not adapter.delete_file(file)
        assert fake.read_text() == "stay"
