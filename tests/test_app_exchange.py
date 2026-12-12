"""Round-trip app sync through a fake adapter and a real temporary mapping database."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import httpx
import pytest

from todo_cli.config import load_config
from todo_cli.domain import Priority, Todo
from todo_cli.storage import Storage
from todo_cli.sync.app_sync_manager import AppSyncManager
from todo_cli.sync.app_sync_models import (
    AppSyncConfig,
    AppSyncProvider,
    ConflictStrategy,
    ExternalTodoItem,
    SyncMapping,
    SyncResult,
    SyncStatus,
)
from todo_cli.sync.providers.todoist_adapter import TodoistAdapter, TodoistAPI
from todo_cli.sync.sync_mapping_store import SyncMappingStore

PROVIDER = AppSyncProvider.TODOIST


@pytest.fixture
def exchange(isolated_cli_config, tmp_path):
    config = load_config(isolated_cli_config[0])
    storage = Storage(config)
    manager = AppSyncManager(storage)
    manager._mapping_store = SyncMappingStore(tmp_path / "mappings.db")
    adapter = AsyncMock()
    adapter.provider = PROVIDER
    adapter.config = AppSyncConfig(provider=PROVIDER, enabled=True, conflict_strategy=ConflictStrategy.MANUAL)
    adapter.should_sync_todo = lambda task: True
    adapter.verify_item_exists.return_value = True
    adapter.update_item.return_value = True
    adapter.create_item.return_value = "new"
    manager.register_adapter(PROVIDER, adapter)
    return manager, adapter, storage


def sample_item():
    return ExternalTodoItem(
        external_id="e",
        provider=PROVIDER,
        title="Draft",
        priority=3,
        project="press",
        updated_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_two_way_sync_keeps_local_metadata_and_changes(exchange):
    manager, adapter, storage = exchange
    remote = sample_item()
    adapter.fetch_items.return_value = [remote]
    result = await manager._sync_provider_internal(PROVIDER)
    assert not result.errors and result.items_created == 1
    task = storage.get_todo(1)
    assert task.priority == Priority.HIGH
    created = task.created
    task.text = "Desk"
    task.pinned = True
    task.notes = ["Keep"]
    storage.update_todo(task)
    result = await manager._sync_provider_internal(PROVIDER)
    assert not result.errors
    assert storage.get_todo(1).text == "Desk"
    adapter.update_item.assert_awaited_once()
    remote.title = "Desk"
    assert (await manager._sync_provider_internal(PROVIDER)).items_updated == 0
    remote.title = "Incoming"
    remote.updated_at += timedelta(days=1)
    result = await manager._sync_provider_internal(PROVIDER)
    assert result.items_updated == 1 and not result.errors
    received = storage.get_todo(1)
    assert (received.text, received.created, received.pinned, received.notes) == ("Incoming", created, True, ["Keep"])
    adapter.update_item.assert_awaited_once()
    adapter.create_item.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_results_and_failed_updates_keep_mappings(exchange):
    manager, adapter, storage = exchange
    task = Todo(id=1, text="Current", project="press")
    storage.add_todo(task)
    mapping = SyncMapping(1, "existing", PROVIDER, task.modified, "old", local_hash="old", remote_hash="old")
    await manager.mapping_store.save_mapping(mapping)
    result = SyncResult(SyncStatus.SUCCESS, PROVIDER)
    adapter.update_item.return_value = False
    await manager._push_local_changes(adapter, [task], {1: mapping}, result)
    adapter.create_item.assert_not_awaited()
    assert result.errors and result.items_created == 0
    await manager._push_local_changes(adapter, [], {1: mapping}, result)
    adapter.delete_item.assert_not_awaited()
    adapter.verify_item_exists.return_value = False
    await manager._pull_remote_changes(adapter, [], {1: mapping}, result)
    assert storage.get_todo(1).text == "Current"
    assert (await manager.mapping_store.get_mapping(1, PROVIDER)).external_id == "existing"


@pytest.mark.asyncio
async def test_sync_conflict_preserves_both_snapshots(exchange):
    manager, adapter, storage = exchange
    remote = sample_item()
    adapter.fetch_items.return_value = [remote]
    await manager._sync_provider_internal(PROVIDER)
    local = storage.get_todo(1)
    local.text = "My title"
    storage.update_todo(local)
    remote.title = "Their title"
    outcome = await manager._sync_provider_internal(PROVIDER)
    assert outcome.status == SyncStatus.CONFLICT
    conflicts = await manager.mapping_store.get_conflicts_for_provider(PROVIDER, resolved=False)
    assert len(conflicts) == 1
    assert (conflicts[0].local_todo.text, conflicts[0].remote_item.title) == ("My title", "Their title")
    assert storage.get_todo(1).text == "My title"
    adapter.update_item.assert_not_awaited()
    adapter.update_item.return_value = False
    with pytest.raises(ValueError, match="still open"):
        await manager.resolve_version(conflicts[0], True)
    assert len(await manager.mapping_store.get_conflicts_for_provider(PROVIDER, resolved=False)) == 1
    await manager.resolve_version(conflicts[0], False)
    assert storage.get_todo(1).text == "Their title"
    assert not await manager.mapping_store.get_conflicts_for_provider(PROVIDER, resolved=False)


@pytest.mark.asyncio
async def test_todoist_reads_all_pages_and_changes_are_mapped():
    paths = []
    due = "2027-11-23"

    def respond(request):
        paths.append(request.url.path)
        second = "cursor" in request.url.params
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "2" if second else "1",
                        "content": "Read",
                        "labels": ["proof"],
                        "due": {"date": due},
                        "checked": second,
                        "added_at": "2026-11-01T15:00:00Z",
                        "updated_at": "2026-11-02T10:00:00Z",
                    }
                ],
                "next_cursor": None if second else "more",
            },
        )

    api = TodoistAPI("test-only")
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        api.client = client
        items = await api.get_tasks()
    assert paths == ["/api/v1/tasks"] * 2
    assert [row["id"] for row in items] == ["1", "2"]
    adapter = TodoistAdapter(AppSyncConfig(provider=PROVIDER))
    item = adapter.map_external_to_todo(items[1])
    assert item.tags == ["proof"] and item.completed
    assert item.created_at.day == 1 and item.updated_at.day == 2
    assert item.due_date.date().isoformat() == due
    local = Todo(id=1, text="Next", description="A note", notes=["Local only"], tags=["proof"], due_date=item.due_date)
    mapped = adapter.map_todo_to_external(local)
    assert mapped["labels"] == ["proof"] and mapped["description"] == "A note"
    assert mapped["due_date"] == due


@pytest.mark.parametrize(
    "args",
    [
        ["sync"],
        ["sync", "todoist"],
        ["sync", "todoist", "--all"],
        ["setup", "--no-interactive"],
        ["setup", "notion", "--no-interactive"],
        ["setup", "todoist", "--timeout", "0", "--no-interactive"],
    ],
)
def test_app_sync_rejects_invalid_or_unconfigured_requests(args, monkeypatch, isolated_cli_config):
    from click.testing import CliRunner

    from todo_cli.cli import app_sync

    manager = AppSyncManager(Storage(load_config(isolated_cli_config[0])))
    monkeypatch.setattr(app_sync, "get_app_sync_manager", lambda: manager)
    result = CliRunner().invoke(app_sync.app_sync_group, args)
    assert result.exit_code in (1, 2), result.output
    assert "Error" in result.stderr and "Traceback" not in result.output


@pytest.mark.parametrize("args", [["sync", "todoist"], ["sync", "--all"]])
@pytest.mark.parametrize(
    "status,code",
    [(SyncStatus.ERROR, 1), (SyncStatus.CONFLICT, 1), (SyncStatus.SUCCESS, 0), (SyncStatus.NO_CHANGES, 0)],
)
def test_app_sync_result_is_reflected_in_exit_code(args, status, code, monkeypatch):
    from click.testing import CliRunner

    from todo_cli.cli import app_sync

    result = SyncResult(status, PROVIDER)
    manager = AsyncMock()
    manager.sync_all.return_value = {PROVIDER: result}
    manager.sync_provider.return_value = result
    monkeypatch.setattr(app_sync, "get_app_sync_manager", lambda: manager)
    response = CliRunner().invoke(app_sync.app_sync_group, args)
    assert response.exit_code == code, response.output
    if code:
        assert "Error" in response.stderr
        assert "Sync completed" not in response.output


def test_provider_settings_follow_current_profile(tmp_path, monkeypatch):
    import todo_cli.config as configuration
    from todo_cli.sync import app_sync_config

    monkeypatch.setattr(app_sync_config, "_config_manager", None)
    for name in ("first", "second"):
        profile = tmp_path / (name + ".yaml")
        profile.write_text(f"data_dir: {tmp_path / name}\n")
        configuration.load_config(profile)
        manager = app_sync_config.get_app_sync_config_manager()
        assert manager.config_dir == tmp_path / name
        assert manager.get_all_providers() == []
        manager.enable_provider(PROVIDER)


def test_credentials_are_not_written_during_status_or_logged_without_a_keyring(monkeypatch, caplog):
    from unittest.mock import Mock

    import keyring

    from todo_cli.credential_manager import CredentialManager

    write = Mock()
    monkeypatch.setattr(keyring, "set_password", write)
    manager = CredentialManager()
    write.assert_not_called()
    manager._keyring = None
    manager.store_credential(PROVIDER, "api_token", "test-value-only")
    assert "test-val" not in caplog.text


@pytest.mark.asyncio
async def test_bad_connection_never_overwrites_existing_credentials(monkeypatch):
    from unittest.mock import Mock

    from todo_cli.cli import app_sync

    monkeypatch.delenv("TODO_CLI_TODOIST_API_TOKEN", raising=False)
    credentials = Mock()
    credentials.is_keyring_available.return_value = True
    adapter = AsyncMock()
    adapter.authenticate.return_value = False
    monkeypatch.setattr(app_sync, "TodoistAdapter", lambda config: adapter)
    assert not await app_sync._setup_todoist(credentials, False, "dummy", False, "manual")
    credentials.store_credential.assert_not_called()


def test_configured_environment_token_is_also_used_when_syncing(monkeypatch):
    from unittest.mock import Mock

    from todo_cli.credential_manager import CredentialManager

    credentials = CredentialManager()
    credentials._keyring = Mock()
    credentials._keyring.get_password.return_value = "old"
    monkeypatch.setenv("TODO_CLI_TODOIST_API_TOKEN", "new")
    assert credentials.get_credential(PROVIDER, "api_token") == "new"
    credentials._keyring.get_password.assert_not_called()
