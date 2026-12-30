"""Storage hardening tests."""

import pytest

from todo_cli.config import ConfigModel
from todo_cli.core.errors import StorageError
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage


def test_save_project_uses_atomic_write_and_preserves_existing_file_on_replace_failure(tmp_path, monkeypatch):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    project = Project(name="inbox")

    assert storage.save_project(project, [Todo(id=1, text="Original task", project="inbox")])
    project_path = config.get_project_path("inbox")
    original_content = project_path.read_text(encoding="utf-8")

    def fail_replace(self, target):
        raise OSError("simulated replace failure")

    monkeypatch.setattr("pathlib.Path.replace", fail_replace)

    with pytest.raises(StorageError, match="Could not save project"):
        storage.save_project(project, [Todo(id=2, text="New task", project="inbox")])

    assert project_path.read_text(encoding="utf-8") == original_content


def test_save_project_rejects_duplicate_ids(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    project = Project(name="inbox")

    with pytest.raises(ValueError, match="Duplicate todo IDs"):
        storage.save_project(
            project,
            [
                Todo(id=1, text="First task", project="inbox"),
                Todo(id=1, text="Second task", project="inbox"),
            ],
        )


def test_delete_project_creates_backup_before_removing_file(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    project = Project(name="inbox")
    todo = Todo(id=1, text="Task to preserve", project="inbox")

    storage.save_project(project, [todo])

    assert storage.delete_project("inbox") is True

    assert not config.get_project_path("inbox").exists()
    backups = list((tmp_path / "backups").glob("*/inbox.md"))
    assert len(backups) == 1
    assert "Task to preserve" in backups[0].read_text(encoding="utf-8")


def test_load_project_raises_storage_error_for_corrupted_markdown(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    project_path = config.get_project_path("broken")
    project_path.write_text("---\nname: [unterminated\n---\n# Broken\n", encoding="utf-8")

    with pytest.raises(StorageError, match="Could not load project 'broken'"):
        storage.load_project("broken")


def test_load_missing_project_returns_empty_project(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)

    project, todos = storage.load_project("missing")

    assert project.name == "missing"
    assert todos == []
    assert not config.get_project_path("missing").exists()


@pytest.mark.parametrize("operation", ["load", "list", "backup", "save", "delete"])
def test_project_link_never_changes_or_discloses_file(tmp_path, operation):
    config = ConfigModel(data_dir=str(tmp_path / "data"))
    storage = Storage(config)
    target = tmp_path / "elsewhere.txt"
    original = "# Inbox\n\n- [ ] Outside <!-- id: 1 -->\n"
    target.write_text(original)
    link = config.get_project_path("inbox")
    link.symlink_to(target)
    with pytest.raises(StorageError, match="regular|link"):
        {
            "list": storage.list_projects,
            "load": lambda: storage.load_project("inbox"),
            "save": lambda: storage.save_project(Project("inbox"), []),
            "backup": lambda: storage.backup_project("inbox"),
            "delete": lambda: storage.delete_project("inbox"),
        }[operation]()
    assert link.is_symlink() and target.read_text() == original
    assert not list(tmp_path.glob("**/backups/**/*.md"))


def test_storage_rechecks_folders_and_cloud_placeholders_after_launch(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"))
    storage = Storage(config)
    pages = config.get_project_path("studio").parent
    marker = pages / ".studio.md.icloud"
    marker.touch()
    with pytest.raises(StorageError, match="download|Download"):
        storage.save_project(Project("studio"), [Todo(1, "No overwrite")])
    with pytest.raises(StorageError, match="download|Download"):
        storage.list_projects()
    assert not config.get_project_path("studio").exists()
    marker.unlink()
    elsewhere = tmp_path / "unrelated"
    elsewhere.mkdir()
    pages.rmdir()
    pages.symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises(StorageError, match="link|regular"):
        storage.save_project(Project("studio"), [])
    assert not list(elsewhere.iterdir())


@pytest.mark.parametrize("name", [".studio.MD.icloud", "studio.md.ICLOUD", "studio.MD", "studio.Md"])
def test_clients_never_silently_skip_a_project(tmp_path, name):
    from todo_cli.application.task_tools import check_workspace
    from todo_cli.core.errors import ValidationError
    from todo_cli.zen import _check_pages

    folder = tmp_path / "data"
    config = ConfigModel(data_dir=str(folder), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    source = folder / "projects" / name
    source.write_text("# Studio\n")
    with pytest.raises(StorageError):
        storage.list_projects()
    with pytest.raises(ValueError):
        _check_pages(folder)
    with pytest.raises(ValidationError):
        check_workspace(config)
    assert source.read_text() == "# Studio\n"


def test_a_moved_projects_folder_needs_a_fresh_transaction(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    pages = config.get_project_path("studio").parent
    with pytest.raises(StorageError, match="changed"):
        with storage.transaction():
            project, tasks = storage.load_project("studio")
            pages.rename(tmp_path / "old")
            pages.mkdir()
            storage.save_project(project, tasks)
    assert not list(pages.iterdir())
    replacement = Storage(config)
    with replacement.transaction():
        replacement.save_project(Project("studio"), [Todo(1, "Second look")])
    assert replacement.list_projects() == ["studio"]


def test_rollback_does_not_delete_a_replacement_folders_copy(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    path = config.get_project_path("studio")
    with pytest.raises(RuntimeError, match="cancel"):
        with storage.transaction():
            storage.save_project(Project("studio"), [Todo(1, "Take a walk")])
            contents = path.read_bytes()
            path.parent.rename(tmp_path / "moved")
            path.parent.mkdir()
            path.write_bytes(contents)
            raise RuntimeError("cancel")
    assert path.exists() and path.read_bytes() == contents


def test_external_changes_win_over_stale_commit_and_rollback(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"))
    storage = Storage(config)
    path = config.get_project_path("inbox")
    storage.save_project(Project("inbox"), [Todo(1, "Original")])
    other = "# Inbox\n\n- [ ] New on the phone <!-- id: 1 -->\n"
    with pytest.raises(StorageError, match="changed"):
        with storage.transaction():
            p, rows = storage.load_project("inbox")
            path.write_text(other)
            storage.save_project(p, rows)
    assert path.read_text() == other
    with pytest.raises(RuntimeError, match="canceled"):
        with storage.transaction():
            storage.save_project(Project("inbox"), [Todo(1, "Local edit")])
            path.write_text(other)
            raise RuntimeError("canceled")
    assert path.read_text() == other


def test_same_local_lock_does_not_follow_links(tmp_path):
    folder = tmp_path / "data"
    storage = Storage(ConfigModel(data_dir=str(folder)))
    other = tmp_path / "unrelated"
    other.write_text("untouched")
    (folder / ".write.lock").symlink_to(other)
    with pytest.raises(StorageError):
        with storage.transaction():
            pytest.fail("Unsafe lock")
    assert other.read_text() == "untouched"


def test_project_backups_refuse_linked_destinations(tmp_path):
    storage = Storage(ConfigModel(data_dir=str(tmp_path / "data")))
    storage.save_project(Project("inbox"), [Todo(1, "Task")])
    target = tmp_path / "unrelated"
    target.write_text("untouched")
    destination = tmp_path / "saved.md"
    destination.symlink_to(target)
    with pytest.raises(StorageError):
        storage.backup_project("inbox", destination)
    assert destination.is_symlink()
    assert target.read_text() == "untouched"


@pytest.mark.parametrize("action", ["project", "snapshot"])
def test_backup_never_writes_into_a_replaced_destination(tmp_path, monkeypatch, action):
    from todo_cli.application import backups

    storage = Storage(ConfigModel(data_dir=str(tmp_path / "data")))
    storage.save_project(Project("inbox"), [Todo(1, "Keep this local")])
    folder = storage.config.get_backup_path()

    def replace_folder():
        folder.rename(tmp_path / "original")
        folder.mkdir()

    if action == "project":
        replace_folder()
        with pytest.raises(StorageError, match="changed"):
            storage.delete_project("inbox")
    else:
        build = backups.build_backup_payload

        def moved(*args):
            snapshot = build(*args)
            replace_folder()
            return snapshot

        monkeypatch.setattr(backups, "build_backup_payload", moved)
        with pytest.raises(StorageError, match="changed"):
            with storage.transaction():
                backups.save_snapshot(storage, "manual")
    assert not list(folder.iterdir())
    assert storage.config.get_project_path("inbox").is_file()


def test_safety_copy_must_fit_restore_budget_before_changing_any_project(tmp_path, monkeypatch):
    from todo_cli.application import backups

    storage = Storage(ConfigModel(data_dir=str(tmp_path / "data")))
    storage.save_project(Project("inbox"), [Todo(1, "Original 🌊")])
    source = storage.config.get_project_path("inbox")
    original = source.read_bytes()
    monkeypatch.setattr(backups, "WORKSPACE_BYTES", 100)
    with pytest.raises(StorageError, match="too large"):
        backups.restore_snapshot(storage, {"inbox": (Project("inbox"), [Todo(1, "New")])})
    assert source.read_bytes() == original
    assert not list(storage.config.get_backup_path().iterdir())


def test_backup_with_duplicate_ids_is_not_reported_as_recoverable(tmp_path):
    from todo_cli.application import backups

    storage = Storage(ConfigModel(data_dir=str(tmp_path / "data")))
    for name in ("home", "studio"):
        storage.save_project(Project(name), [Todo(1, "Two different rows", project=name)])
    with pytest.raises(StorageError, match="Duplicate"):
        with storage.transaction():
            backups.save_snapshot(storage, "manual")
    assert not list(storage.config.get_backup_path().iterdir())


def test_compact_copy_is_used_if_readable_and_full_format_exceeds_limit(tmp_path, monkeypatch):
    import json

    from todo_cli.application import backups

    storage = Storage(ConfigModel(data_dir=str(tmp_path / "data")))
    storage.save_project(Project("inbox"), [Todo(1, "Original 🌊")])
    payload = backups.build_backup_payload(storage)
    monkeypatch.setattr(backups, "build_backup_payload", lambda *_: payload)
    size = len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
    monkeypatch.setattr(backups, "WORKSPACE_BYTES", size)
    with storage.transaction():
        path = backups.save_snapshot(storage, "manual")
    assert path.stat().st_size == size
    assert backups.read_backup(path)["inbox"][1][0].text == "Original 🌊"
