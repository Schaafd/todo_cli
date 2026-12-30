"""All shell workspaces are free. Isolation still applies to settings and test clients."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from todo_cli import access, zen
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import TodoCliError
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage


@pytest.mark.parametrize("location", ["local", "cloud", "custom"])
def test_every_terminal_workspace_has_all_task_tools(tmp_path, monkeypatch, capsys, location):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("TASK_ZEN_DIR", raising=False)
    cloud = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs"
    cloud.mkdir(parents=True)
    prefix = ["--local"] if location == "local" else []
    root = {"local": tmp_path / "Library/Application Support/Task Zen/Local",
            "cloud": cloud / "Task Zen", "custom": tmp_path / "Custom"}[location]
    if location == "custom":
        monkeypatch.setenv("TASK_ZEN_DIR", str(root))

    def run(*args):
        monkeypatch.setattr("sys.argv", ["todo-zen", *prefix, *args])
        try:
            zen.main()
        except SystemExit as end:
            assert end.code == 0, capsys.readouterr()
        text = capsys.readouterr().out
        assert "requires Plus" not in text and "purchase file" not in text
        return text

    run("--init")
    run("add", "Pack lunch tomorrow #inbox")
    run("week")
    assert "Pack lunch" in run("board")
    run("batch", "Prepare tea; Boil water; Find mug", "--steps", "--apply")
    assert (root / "projects/inbox.md").is_file()
    rows = Storage(ConfigModel.from_yaml(zen.profile(root).read_text())).get_all_todos()
    assert sorted(t.text for t in rows if t.parent_id) == ["Boil water", "Find mug"]
    run("done", "1")
    assert not (root / "operation_history.json").exists()
    assert not (tmp_path / "Library/Application Support/Task Zen/Purchases").exists()


def test_cloud_files_are_writable_from_the_standard_command(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs/Tasks"
    config = ConfigModel(data_dir=str(root), backup_dir=str(tmp_path / "backups"))
    path = tmp_path / "standalone.yaml"
    path.write_text(config.to_yaml())
    store = Storage(config)
    store.save_project(Project("inbox"), [Todo(1, "Prepare"), Todo(2, "List", parent_id=1)])
    for action in (["board"], ["week"], ["done", "2"]):
        result = CliRunner().invoke(main, ["--config", str(path), *action])
        assert result.exit_code == 0, result.output
    assert store.find_task(2)[2].completed
    assert not (root / "operation_history.json").exists()


def test_no_terminal_receipt_commands_or_installer_claims():
    assert "spotlight install" not in zen.HELP
    assert "plus import" not in zen.HELP.lower()
    assert "plus" not in main.commands


def test_local_workspace_spelling_and_alias_do_not_enable_network_sharing(tmp_path, monkeypatch):
    home = tmp_path / "Café"
    monkeypatch.setenv("HOME", str(home))
    local = home / "Library/Application Support/Task Zen/Local"
    local.mkdir(parents=True)
    alias = tmp_path / "alias"
    alias.symlink_to(local, target_is_directory=True)
    variants = [local, alias, home / "library/application support/task zen/LOCAL",
                tmp_path / "Cafe\u0301/Library/Application Support/Task Zen/Local"]
    config = ConfigModel(data_dir=str(local), backup_dir=str(tmp_path / "backups"))
    for workspace in variants:
        for path in (workspace, workspace / "nested"):
            config.data_dir = str(path)
            assert access.uses_private_profile(config), path
    ordinary = ConfigModel(data_dir=str(local.parent / "Local notes"), backup_dir=str(tmp_path / "backups"))
    assert not access.uses_private_profile(ordinary)


def test_invalid_path_fails_closed_when_resolving_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "resolve", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("loop")))
    with pytest.raises(TodoCliError, match="workspace path"):
        access.in_icloud(tmp_path)


def test_cloud_reads_do_not_create_shared_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cloud = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs/Task Zen"
    local = tmp_path / "scratch"
    storage = Storage(ConfigModel(data_dir=str(local), backup_dir=str(tmp_path / "backups")))
    storage.save_project(Project("inbox"), [Todo(1, "Old note")])
    cloud.parent.mkdir(parents=True)
    local.rename(cloud)
    cfg = zen.profile(cloud)
    before = {p: p.read_bytes() for p in cloud.rglob("*") if p.is_file()}
    for action in [["list", "--json"], ["show", "1", "--json"]]:
        output = CliRunner().invoke(main, ["--config", str(cfg), *action], prog_name="todo-zen")
        assert output.exit_code == 0 and "Old note" in output.output, output.output
    assert before == {p: p.read_bytes() for p in cloud.rglob("*") if p.is_file()}


def test_local_command_pins_the_mcp_client_to_the_selected_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TASK_ZEN_DIR", str(tmp_path / "other"))
    monkeypatch.setattr("sys.argv", ["todo-zen", "--local", "mcp", "--print-config"])
    with pytest.raises(SystemExit) as finished:
        zen.main()
    assert finished.value.code == 0
    entry = json.loads(capsys.readouterr().out)["mcpServers"]["task-zen"]
    assert Path(entry["env"]["TASK_ZEN_DIR"]) == tmp_path / "Library/Application Support/Task Zen/Local"


@pytest.mark.parametrize(("args", "phrase"), [
    (["--help"], "spotlight status"),
    (["--local", "--help"], "F2"),
    (["help", "board"], "Usage: todo-zen board"),
    (["--local", "week", "--help"], "Usage: todo-zen --local week"),
    (["spotlight", "status", "-h"], "Usage: todo-zen spotlight status"),
    (["--plain", "batch", "--help"], "Usage: todo-zen batch"),
    (["help", "open"], "Usage: todo-zen open"),
])
def test_read_only_help_works_before_setup(args, phrase, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("TASK_ZEN_DIR", raising=False)
    monkeypatch.setattr("sys.argv", ["todo-zen", *args])
    monkeypatch.setattr(zen, "profile", lambda *_: pytest.fail("Help must not open a profile."))
    try:
        zen.main()
    except SystemExit as result:
        assert result.code == 0
    text = capsys.readouterr().out
    assert phrase in text and "spotlight install" not in text
    assert not list(tmp_path.iterdir())


def test_task_flag_after_separator_is_not_help(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["todo-zen", "--local", "add", "--", "--help"])
    with pytest.raises(SystemExit) as end:
        zen.main()
    assert end.value.code == 0, capsys.readouterr()
    assert "Free local workspace" not in capsys.readouterr().out
