"""Recovery must be verifiable before replacing even one project."""

import json

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.storage import Storage


@pytest.fixture
def backup(isolated_cli_config):
    config_file, data_dir, backup_dir = isolated_cli_config

    def call(*args):
        return CliRunner().invoke(main, ["--config", str(config_file), *args])

    for project in ["home", "work"]:
        assert call("quick", f"First {project}", "-p", project).exit_code == 0
    assert call("backup", "create", "--name", "trial").exit_code == 0
    return call, data_dir, backup_dir


def test_restore_preserves_new_projects_and_previews(backup):
    call, _data, directory = backup
    assert len(list(directory.glob("*trial.json"))) == 1
    assert call("backup", "verify", "trial").exit_code == 0
    assert call("quick", "Later", "-p", "home").exit_code == 0
    assert call("quick", "Keep", "-p", "other").exit_code == 0
    assert call("backup", "restore", "trial", "--dry-run").exit_code == 0
    assert "Later" in call("list").output
    assert call("backup", "restore", "trial", "--force").exit_code == 0
    listing = call("list").output
    assert "Later" not in listing and "First home" in listing and "Keep" in listing
    assert len(list(directory.glob("*safety.json"))) == 1
    assert "Nothing to undo" in call("undo").output
    assert call("backup", "create", "-n", "trial").exit_code == 0
    assert len(list(directory.glob("*trial.json"))) == 2
    assert call("backup", "restore", "trial", "--force").exit_code != 0


@pytest.mark.parametrize(
    "bad_task",
    [{"status": "typo"}, {"id": 0}, {"text": ""}, {"project": "outside"}, {"id": 1}, {"due_date": "not-a-date"}],
)
def test_invalid_fourth_record_stops_restore_before_write(backup, bad_task):
    call, data, directory = backup
    directory.mkdir(exist_ok=True)
    tasks = [{"id": i, "text": f"Task {i}", "project": "home"} for i in range(1, 5)]
    tasks[-1].update(bad_task)
    bad = directory / "broken.json"
    bad.write_text(json.dumps({"projects": {"home": {"project": {"name": "home"}, "todos": tasks}}}))
    original = (data / "projects/home.md").read_bytes()
    for args in (["verify", "broken"], ["restore", "broken", "--force"]):
        result = call("backup", *args)
        assert result.exit_code != 0 and "home" in result.output, result.output
    assert (data / "projects/home.md").read_bytes() == original


def test_failed_second_project_restore_rolls_back(backup, monkeypatch):
    call, data, _directory = backup
    assert call("quick", "Keep first", "-p", "home").exit_code == 0
    before = (data / "projects/home.md").read_bytes()
    save = Storage.save_project

    def fail_work(self, project, todos):
        if project.name == "work":
            raise OSError("simulated failure")
        return save(self, project, todos)

    monkeypatch.setattr(Storage, "save_project", fail_work)
    result = call("backup", "restore", "trial", "--force")
    assert result.exit_code != 0 and "simulated failure" in result.output
    assert (data / "projects/home.md").read_bytes() == before


def test_backup_paths_and_cleanup_have_a_narrow_scope(backup):
    call, _data, directory = backup
    (directory / "unrelated.json").write_text("{}")
    assert call("backup", "verify", "../unrelated.json").exit_code != 0
    assert call("backup", "create", "--name", "../../outside").exit_code != 0
    assert call("backup", "clean", "--keep", "-1").exit_code != 0
    assert "unrelated" not in call("backup", "clean", "--dry-run", "--keep", "0").output
