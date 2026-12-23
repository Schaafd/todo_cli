"""Test bidirectional sync functionality including deletion handling.

This module tests the enhanced sync manager that handles deletions and conflicts
between local and remote todo items.
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import pytest

from todo_cli.domain import Todo
from todo_cli.storage import Storage
from todo_cli.sync.app_sync_manager import AppSyncManager
from todo_cli.sync.app_sync_models import AppSyncProvider, ExternalTodoItem, SyncMapping, SyncResult, SyncStatus


@pytest.fixture
def mock_storage():
    """Mock storage for testing."""
    storage = Mock(spec=Storage)
    storage.get_all_todos.return_value = []
    storage.get_todo.return_value = None
    storage.add_todo.return_value = 1
    storage.update_todo.return_value = None
    storage.delete_todo.return_value = None
    return storage


@pytest.fixture
def sync_manager(mock_storage):
    """Create sync manager with mocked dependencies."""
    manager = AppSyncManager(mock_storage)

    # Mock the lazy-loaded dependencies
    manager._mapping_store = Mock()
    manager._mapping_store.get_mappings_for_provider.return_value = []
    manager._mapping_store.save_mapping = AsyncMock()
    manager._mapping_store.delete_mapping = AsyncMock()
    manager._mapping_store.save_conflict = AsyncMock()
    manager._mapping_store.get_conflicts_for_provider = AsyncMock(return_value=[])
    manager._mapping_store.delete_conflict = AsyncMock()

    return manager


@pytest.fixture
def mock_adapter():
    """Mock sync adapter for testing."""
    adapter = Mock()
    adapter.provider = AppSyncProvider.TODOIST
    adapter.ensure_authenticated = AsyncMock()
    adapter.fetch_items = AsyncMock(return_value=[])
    adapter.create_item = AsyncMock(return_value="ext123")
    adapter.update_item = AsyncMock(return_value=True)
    adapter.delete_item = AsyncMock(return_value=True)
    adapter.verify_item_exists = AsyncMock(return_value=True)
    adapter.should_sync_todo = Mock(return_value=True)
    return adapter


@pytest.mark.asyncio
class TestBidirectionalSync:
    """Test bidirectional sync functionality."""

    async def test_empty_remote_page_preserves_local_task_and_link(self, sync_manager, mock_adapter):
        """Closed, filtered or out-of-scope tasks can disappear from an incremental page."""
        # Setup: Local todo with mapping, but not in remote fetch
        local_todo = Todo(id=1, text="Test todo", project="test", created=datetime.now(timezone.utc))
        original_local_hash = sync_manager._compute_todo_hash(local_todo)
        mapping = SyncMapping(
            todo_id=1,
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            last_synced=datetime.now(timezone.utc),
            sync_hash=original_local_hash,
            local_hash=original_local_hash,
            remote_hash="remote123",
        )

        # Mock storage to return the todo
        sync_manager.storage.get_todo.return_value = local_todo
        sync_manager.storage.get_all_todos.return_value = [local_todo]

        # Mock mapping store to return the mapping
        sync_manager._mapping_store.get_mappings_for_provider.return_value = [mapping]

        # Mock adapter to return empty list (simulating remote deletion)
        mock_adapter.fetch_items.return_value = []
        mock_adapter.verify_item_exists.return_value = False  # A 404 alone does not establish the reason.

        # Register adapter
        sync_manager.register_adapter(AppSyncProvider.TODOIST, mock_adapter)

        # Run sync
        result = await sync_manager._sync_provider_internal(AppSyncProvider.TODOIST, strategy=None)

        assert result.items_deleted == 0 and not result.errors
        sync_manager.storage.delete_todo.assert_not_called()
        sync_manager._mapping_store.delete_mapping.assert_not_awaited()
        mock_adapter.create_item.assert_not_awaited()

    async def test_empty_local_list_preserves_remote_task_and_link(self, sync_manager, mock_adapter):
        """A changed filter can make the local list empty."""
        # Setup: Mapping exists but no local todo (simulating local deletion)
        mapping = SyncMapping(
            todo_id=1,
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            last_synced=datetime.now(timezone.utc),
            sync_hash="hash123",
        )

        # Mock storage to return empty list (local todo deleted)
        sync_manager.storage.get_all_todos.return_value = []
        sync_manager._mapping_store.get_mappings_for_provider.return_value = [mapping]

        # Mock adapter fetch returns empty (no remote items to process)
        mock_adapter.fetch_items.return_value = []

        # Register adapter
        sync_manager.register_adapter(AppSyncProvider.TODOIST, mock_adapter)

        # Run sync
        result = await sync_manager._sync_provider_internal(AppSyncProvider.TODOIST, strategy=None)

        assert result.items_deleted == 0 and not result.errors
        mock_adapter.delete_item.assert_not_awaited()
        sync_manager._mapping_store.delete_mapping.assert_not_awaited()

    async def test_deletion_conflict_detection(self, sync_manager, mock_adapter):
        """Test detection of deletion conflicts."""
        # Setup: Local todo modified, remote todo deleted
        local_todo = Todo(id=1, text="Test todo", project="test", created=datetime.now(timezone.utc))
        original_local_hash = sync_manager._compute_todo_hash(local_todo)
        # Simulate local modification after last sync
        local_todo.text = "Modified locally"
        local_todo.modified = datetime.now(timezone.utc)
        mapping = SyncMapping(
            todo_id=1,
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            last_synced=datetime.now(timezone.utc),
            sync_hash="hash123",
            local_hash=original_local_hash,
            remote_hash="remote123",
        )

        # Mock storage
        sync_manager.storage.get_todo.return_value = local_todo
        sync_manager.storage.get_all_todos.return_value = [local_todo]
        sync_manager._mapping_store.get_mappings_for_provider.return_value = [mapping]

        # Mock adapter: remote item deleted (not in fetch) but verify confirms deletion
        mock_adapter.fetch_items.return_value = []
        mock_adapter.verify_item_exists.return_value = False

        # Register adapter
        sync_manager.register_adapter(AppSyncProvider.TODOIST, mock_adapter)

        # Run sync
        result = await sync_manager._sync_provider_internal(AppSyncProvider.TODOIST, strategy=None)

        # Verify conflict was detected (not auto-resolved because of local changes)
        assert result.conflicts_detected >= 1
        sync_manager._mapping_store.save_conflict.assert_called()

    async def test_update_conflict_detection(self, sync_manager, mock_adapter):
        """Test detection of update conflicts."""
        # Setup: Both local and remote modified
        local_todo = Todo(id=1, text="Original local", project="test", created=datetime.now(timezone.utc))
        original_local_hash = sync_manager._compute_todo_hash(local_todo)
        # Simulate local modification after last sync
        local_todo.text = "Modified locally"
        local_todo.modified = datetime.now(timezone.utc)

        original_remote_item = ExternalTodoItem(
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            title="Original remote",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        original_remote_hash = original_remote_item.compute_hash()

        remote_item = ExternalTodoItem(
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            title="Modified remotely",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mapping = SyncMapping(
            todo_id=1,
            external_id="ext123",
            provider=AppSyncProvider.TODOIST,
            last_synced=datetime.now(timezone.utc),
            sync_hash="old_hash",
            local_hash=original_local_hash,
            remote_hash=original_remote_hash,
        )

        # Mock storage and mapping
        sync_manager.storage.get_todo.return_value = local_todo
        sync_manager.storage.get_all_todos.return_value = [local_todo]
        sync_manager._mapping_store.get_mappings_for_provider.return_value = [mapping]

        # Mock adapter to return modified remote item
        mock_adapter.fetch_items.return_value = [remote_item]

        # Register adapter
        sync_manager.register_adapter(AppSyncProvider.TODOIST, mock_adapter)

        # Run sync
        result = await sync_manager._sync_provider_internal(AppSyncProvider.TODOIST, strategy=None)

        # Verify conflict was detected
        assert result.conflicts_detected >= 1
        sync_manager._mapping_store.save_conflict.assert_called()


@pytest.mark.asyncio
class TestSyncMethods:
    """Test individual sync methods."""

    async def test_remote_edit_and_missing_local_need_review(self, sync_manager, mock_adapter):
        mapping = SyncMapping(1, "ext123", AppSyncProvider.TODOIST, datetime.now(timezone.utc), "old")
        item = ExternalTodoItem("ext123", AppSyncProvider.TODOIST, "Remote change")
        result = SyncResult(status=SyncStatus.SUCCESS, provider=AppSyncProvider.TODOIST)
        await sync_manager._pull_remote_changes(mock_adapter, [item], {1: mapping}, result)
        assert result.conflicts_detected == 1
        assert result.items_created == result.items_deleted == 0
        assert not result.errors
        conflict = sync_manager._mapping_store.save_conflict.await_args.args[0]
        assert conflict.local_todo is None and conflict.remote_item == item
        sync_manager.storage.add_todo.assert_not_called()
        sync_manager._mapping_store.delete_mapping.assert_not_awaited()

    async def test_locally_filtered_item_is_never_deleted_remotely(self, sync_manager, mock_adapter):
        mapping = SyncMapping(1, "ext123", AppSyncProvider.TODOIST, datetime.now(timezone.utc), "old")
        task = Todo(id=1, text="Closed", project="test")
        task.complete()
        sync_manager.storage.get_all_todos.return_value = [task]
        sync_manager._mapping_store.get_mappings_for_provider.return_value = [mapping]
        mock_adapter.should_sync_todo.return_value = False
        sync_manager.register_adapter(AppSyncProvider.TODOIST, mock_adapter)
        result = await sync_manager._sync_provider_internal(AppSyncProvider.TODOIST)
        assert not result.errors
        assert result.items_deleted == 0
        mock_adapter.should_sync_todo.assert_called_with(task)
        mock_adapter.delete_item.assert_not_awaited()
        sync_manager._mapping_store.delete_mapping.assert_not_awaited()


def test_reminder_import_preserves_local_fields_and_advances_a_timed_repeat(tmp_path, monkeypatch):
    from todo_cli.config import ConfigModel
    from todo_cli.domain import Project
    from todo_cli.domain.schedule import read_schedule, set_schedule

    monkeypatch.setenv("HOME", str(tmp_path))
    storage = Storage(ConfigModel(data_dir=str(tmp_path / "test"), backup_dir=str(tmp_path / "safe")))
    manager = AppSyncManager(storage)
    day = datetime(2027, 1, 1, tzinfo=timezone.utc)
    local = Todo(1, "Work", tags=["retain"], due_date=day, recurrence="daily",
                 custom_fields={"zenManagedRepeat": True})
    storage.save_project(Project("inbox"), [local])
    incoming = Todo(1, "Renamed", completed=True, due_date=day)
    set_schedule(incoming, "15:30", 30)
    first = manager._compute_todo_hash(incoming)
    set_schedule(incoming, "15:30", 60)
    assert manager._compute_todo_hash(incoming) != first
    manager._apply_incoming(storage.get_todo(1), incoming, AppSyncProvider.APPLE_REMINDERS)
    old, new = sorted(storage.get_all_todos(), key=lambda task: task.id)
    assert old.completed and not new.completed and old.tags == new.tags == ["retain"]
    assert read_schedule(old) == read_schedule(new) == ("15:30", 60)
    assert new.due_date.date().isoformat() == "2027-01-02"
