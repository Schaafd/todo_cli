"""Billing policy at the same boundaries used by the shell, dashboard and local server."""

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from todo_cli import access
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import TodoCliError
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage
from todo_cli.zen import profile

SIGNED = "eyJhbGciOiJFUzI1NiJ9.e30.bm90LWFuLWFwcGxlLXNpZ25hdHVyZQ"


@pytest.fixture
def sale():
    from appstoreserverlibrary.models.Environment import Environment
    from appstoreserverlibrary.models.InAppOwnershipType import InAppOwnershipType
    from appstoreserverlibrary.models.Type import Type

    now = int(time.time()) * 1000
    return SimpleNamespace(
        environment=Environment.PRODUCTION, type=Type.AUTO_RENEWABLE_SUBSCRIPTION,
        inAppOwnershipType=InAppOwnershipType.PURCHASED, bundleId="com.schaafd.TaskZen",
        productId="com.schaafd.TaskZen.plus.monthly", subscriptionGroupIdentifier="22698818",
        purchaseDate=now - 60000, signedDate=now - 2000, expiresDate=now + 120000,
        revocationDate=None, revocationReason=None, isUpgraded=False, quantity=1,
    )


def fixture(tmp_path):
    path = tmp_path / "Access.json"
    path.write_text(json.dumps({"schema": "task-zen-plus-1", "transaction": SIGNED}))
    return path


def test_no_preferences_profile_or_fake_receipt_can_unlock(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TASK_ZEN_PLUS", "true")
    config = ConfigModel.from_yaml("task_zen: true\nplus: active\npacks: [kyoto, alpine, cosmic]")
    assert not access.plus()
    with pytest.raises(TodoCliError, match="Plus"):
        access.require(config, "Boards")
    with pytest.raises(TodoCliError, match="verify"):
        access.activate(fixture(tmp_path))
    assert not access.receipt_path().exists()
    assert not access.plus()


def test_signed_record_is_bound_to_bundle_group_type_environment_and_time(sale):
    from appstoreserverlibrary.models.Environment import Environment
    from appstoreserverlibrary.models.Type import Type

    for product in ("com.schaafd.TaskZen.plus.yearly", "com.schaafd.TaskZen.plus.monthly"):
        sale.productId = product
        assert access._subscription(sale).ends == sale.expiresDate / 1000
    for key, value in (
        ("type", Type.NON_CONSUMABLE), ("environment", Environment.SANDBOX),
        ("environment", Environment.XCODE), ("environment", Environment.LOCAL_TESTING),
        ("subscriptionGroupIdentifier", "other"), ("revocationDate", sale.purchaseDate + 500),
        ("revocationReason", 0), ("isUpgraded", True), ("bundleId", "another.app"),
        ("productId", "com.schaafd.TaskZen.pack.kyoto"), ("purchaseDate", sale.expiresDate),
        ("expiresDate", None), ("expiresDate", True), ("expiresDate", sale.signedDate),
        ("signedDate", sale.expiresDate + 600000), ("quantity", 2),
    ):
        other = SimpleNamespace(**{**vars(sale), key: value})
        with pytest.raises(TodoCliError):
            access._subscription(other)


def test_access_file_is_explicit_private_local_and_rechecked(tmp_path, monkeypatch, sale):
    monkeypatch.setenv("HOME", str(tmp_path))
    source = fixture(tmp_path)
    monkeypatch.setattr(access, "_verified_transaction", lambda value: sale)
    access.activate(source)
    stamp = access.receipt_path()
    assert access.plus() and stamp.is_file() and stamp.parent != source.parent
    if __import__("os").name == "posix":
        assert stamp.stat().st_mode & 0o077 == 0
    stamp.write_text('{"plus":true}')
    assert not access.plus()
    access.activate(source)
    monkeypatch.setattr(access, "now", lambda: sale.expiresDate / 1000)
    assert not access.plus()
    access.forget()
    assert not stamp.exists() and source.exists()


def test_task_zen_and_cloud_paths_cannot_be_redirected_to_a_free_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cloud = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs"
    root = cloud / "Test"
    (root / "projects").mkdir(parents=True)
    local = tmp_path / "local"
    (local / "projects").mkdir(parents=True)
    link = local / "alias"
    link.symlink_to(cloud, target_is_directory=True)
    assert access.in_icloud(root) and access.in_icloud(link / "Test")
    standalone = ConfigModel(data_dir=str(root), backup_dir=str(local / "backups"))
    with pytest.raises(TodoCliError, match="Plus"):
        Storage(standalone).save_project(Project("inbox"), [Todo(1, "Not sent")])
    assert not (root / "projects/inbox.md").exists()
    cfg = profile(local)
    for command in (["board"], ["week"]):
        result = CliRunner().invoke(main, ["--config", str(cfg), *command], prog_name="todo-zen")
        assert result.exit_code and "Plus" in result.output
    assert CliRunner().invoke(main, ["--config", str(cfg), "add", "Buy fruit"]).exit_code == 0
    config = ConfigModel.from_yaml(cfg.read_text())
    with pytest.raises(TodoCliError, match="Plus"):
        Storage(config).save_project(Project("inbox"), [Todo(1, "Buy fruit"), Todo(2, "Apples", parent_id=1)])
    assert [t.text for t in Storage(config).get_all_todos()] == ["Buy fruit"]


def test_activation_rejects_links_and_overlong_files_before_verification(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(access, "_verified_transaction", lambda _: pytest.fail("Unsafe file was parsed"))
    link = tmp_path / "alias"
    link.symlink_to(fixture(tmp_path))
    giant = tmp_path / "giant"
    giant.write_bytes(b" " * (128 * 1024))
    for candidate in (link, giant):
        with pytest.raises(TodoCliError):
            access.activate(candidate)
    assert not access.plus()


def test_purchase_directory_must_be_private(sale, tmp_path, monkeypatch):
    import os

    if os.name != "posix":
        return
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(access, "_verified_transaction", lambda _: sale)
    folder = access.receipt_path().parent
    folder.mkdir(parents=True)
    folder.chmod(0o755)
    with pytest.raises(TodoCliError, match="private"):
        access.activate(fixture(tmp_path))
    assert not access.receipt_path().exists()


def test_invalid_path_fails_closed_when_resolving_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "resolve", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("loop")))
    with pytest.raises(TodoCliError, match="workspace path"):
        access.in_icloud(tmp_path)


def test_paused_cloud_remains_readable_without_creating_workspace_files(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cloud = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs/Task Zen"
    local = tmp_path / "scratch"
    storage = Storage(ConfigModel(data_dir=str(local), backup_dir=str(tmp_path / "backups")))
    storage.save_project(Project("inbox"), [Todo(1, "Old note")])
    cloud.parent.mkdir(parents=True)
    local.rename(cloud)
    cfg = profile(cloud)
    before = {p: p.read_bytes() for p in cloud.rglob("*") if p.is_file()}
    for action in [["list", "--json"], ["show", "1", "--json"]]:
        output = CliRunner().invoke(main, ["--config", str(cfg), *action], prog_name="todo-zen")
        assert output.exit_code == 0 and "Old note" in output.output, output.output
    assert before == {p: p.read_bytes() for p in cloud.rglob("*") if p.is_file()}


def test_local_command_pins_the_mcp_client_to_the_selected_folder(tmp_path, monkeypatch, capsys):
    from todo_cli import zen

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TASK_ZEN_DIR", str(tmp_path / "other"))
    monkeypatch.setattr("sys.argv", ["todo-zen", "--local", "mcp", "--print-config"])
    with pytest.raises(SystemExit) as finished:
        zen.main()
    assert finished.value.code == 0
    entry = json.loads(capsys.readouterr().out)["mcpServers"]["task-zen"]
    assert Path(entry["env"]["TASK_ZEN_DIR"]) == tmp_path / "Library/Application Support/Task Zen/Local"


def test_reads_respect_accessibility_flags_when_sync_is_paused(tmp_path, monkeypatch, capsys):
    from todo_cli import zen

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("TASK_ZEN_DIR", raising=False)
    cloud = tmp_path / "Library/Mobile Documents/com~apple~CloudDocs/Task Zen"
    local = tmp_path / "scratch"
    store = Storage(ConfigModel(data_dir=str(local), backup_dir=str(tmp_path / "backups")))
    store.save_project(Project("inbox"), [Todo(1, "Readable after lapse")])
    cloud.parent.mkdir(parents=True)
    local.rename(cloud)
    for command in (["--plain", "list"], ["--no-banner", "--no-color", "-v", "show", "1"]):
        monkeypatch.setattr("sys.argv", ["todo-zen", *command])
        with pytest.raises(SystemExit) as finished:
            zen.main()
        assert finished.value.code == 0
        assert "Readable after lapse" in capsys.readouterr().out
    for action in (["--plain", "done", "1"], ["--no-color", "add", "Nope"]):
        monkeypatch.setattr("sys.argv", ["todo-zen", *action])
        with pytest.raises(SystemExit, match="requires Plus"):
            zen.main()
