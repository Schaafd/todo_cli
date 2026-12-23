"""Main orchestration class for managing multiple app sync adapters.

This module provides the central AppSyncManager class that coordinates
synchronization across multiple external applications and services.
"""

import asyncio
import logging
from copy import deepcopy
from datetime import datetime, timezone
from inspect import isawaitable
from typing import TYPE_CHECKING, Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, field

from .app_sync_models import (
    AppSyncProvider,
    AppSyncConfig,
    SyncDirection,
    SyncResult,
    SyncStatus,
    ConflictStrategy,
    SyncMapping,
    SyncConflict,
    ExternalTodoItem,
    ConflictType,
)
from .app_sync_adapter import AppSyncAdapter, AppSyncError
from ..domain import Todo
from ..storage import Storage

if TYPE_CHECKING:
    from ..credential_manager import CredentialManager
    from .sync_mapping_store import SyncMappingStore


logger = logging.getLogger(__name__)


@dataclass
class SyncOperation:
    """Represents a sync operation in progress."""
    provider: AppSyncProvider
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    result: Optional[SyncResult] = None
    cancelled: bool = False
    
    def is_complete(self) -> bool:
        return self.completed_at is not None or self.cancelled
    
    def duration_seconds(self) -> float:
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return 0.0


class _AsyncMappingStoreProxy:
    """Wrap mapping store to accept sync or async implementations."""

    def __init__(self, target):
        self._target = target

    @property
    def target(self):
        return self._target

    def __getattr__(self, name):
        attr = getattr(self._target, name)
        if not callable(attr):
            return attr

        async def async_wrapper(*args, **kwargs):
            result = attr(*args, **kwargs)
            if isawaitable(result):
                return await result
            return result

        return async_wrapper


class AppSyncManager:
    """Main orchestration class for managing multiple app sync adapters.
    
    This class provides a unified interface for:
    - Registering and managing multiple sync adapters
    - Coordinating sync operations across providers
    - Handling conflicts and error scenarios
    - Providing sync status and history
    """
    
    def __init__(self, storage: Storage):
        """Initialize the sync manager.
        
        Args:
            storage: Todo storage instance
        """
        self.storage = storage
        self.adapters: Dict[AppSyncProvider, AppSyncAdapter] = {}
        self.configs: Dict[AppSyncProvider, AppSyncConfig] = {}
        self.active_operations: Dict[AppSyncProvider, SyncOperation] = {}
        self.sync_history: List[SyncResult] = []
        self.max_history_entries = 100
        self.logger = logging.getLogger(__name__)
        
        # Will be initialized when first needed
        self._mapping_store: Optional["SyncMappingStore"] = None
        self._mapping_store_wrapper: Optional[_AsyncMappingStoreProxy] = None
        self._credential_manager: Optional["CredentialManager"] = None
    
    @property
    def mapping_store(self):
        """Lazy-load the mapping store."""
        if self._mapping_store is None:
            from .sync_mapping_store import SyncMappingStore
            self._mapping_store = SyncMappingStore()
        if (self._mapping_store_wrapper is None or
                getattr(self._mapping_store_wrapper, "target", None) is not self._mapping_store):
            self._mapping_store_wrapper = _AsyncMappingStoreProxy(self._mapping_store)
        return self._mapping_store_wrapper
    
    @property
    def credential_manager(self):
        """Lazy-load the credential manager."""
        if self._credential_manager is None:
            from ..credential_manager import CredentialManager
            self._credential_manager = CredentialManager()
        return self._credential_manager
    
    # Adapter Management
    
    def register_adapter(self, provider: AppSyncProvider, adapter: AppSyncAdapter):
        """Register a sync adapter for a provider.
        
        Args:
            provider: The sync provider
            adapter: The adapter instance
        """
        config = getattr(adapter, "config", None)
        if isinstance(config, AppSyncConfig):
            resolved_config = config
        else:
            resolved_config = AppSyncConfig(provider=provider)
            setattr(adapter, "config", resolved_config)

        self.adapters[provider] = adapter
        self.configs[provider] = resolved_config
        self.logger.info(f"Registered adapter for {provider.value}")
    
    def unregister_adapter(self, provider: AppSyncProvider):
        """Unregister a sync adapter.
        
        Args:
            provider: The sync provider to unregister
        """
        if provider in self.adapters:
            del self.adapters[provider]
            del self.configs[provider]
            self.logger.info(f"Unregistered adapter for {provider.value}")
    
    def get_adapter(self, provider: AppSyncProvider) -> Optional[AppSyncAdapter]:
        """Get registered adapter for a provider.
        
        Args:
            provider: The sync provider
            
        Returns:
            The adapter instance or None if not registered
        """
        return self.adapters.get(provider)
    
    def get_registered_providers(self) -> List[AppSyncProvider]:
        """Get list of registered providers.
        
        Returns:
            List of registered provider enums
        """
        return list(self.adapters.keys())
    
    def get_enabled_providers(self) -> List[AppSyncProvider]:
        """Get list of enabled providers.
        
        Returns:
            List of enabled provider enums
        """
        return [
            provider for provider, config in self.configs.items()
            if config.enabled
        ]
    
    # Sync Operations
    
    async def sync_all(self, strategy: Optional[ConflictStrategy] = None) -> Dict[AppSyncProvider, SyncResult]:
        """Sync all enabled providers.
        
        Args:
            strategy: Optional conflict resolution strategy override
            
        Returns:
            Dictionary mapping providers to their sync results
        """
        enabled_providers = self.get_enabled_providers()
        
        if not enabled_providers:
            self.logger.warning("No enabled providers to sync")
            return {}
        
        self.logger.info(f"Starting sync for {len(enabled_providers)} providers: {[p.value for p in enabled_providers]}")
        
        # Create sync operations for all providers
        operations = {}
        for provider in enabled_providers:
            operation = SyncOperation(provider=provider)
            self.active_operations[provider] = operation
            operations[provider] = operation
        
        # Run syncs concurrently
        tasks = []
        for provider in enabled_providers:
            task = asyncio.create_task(self._sync_provider_internal(provider, strategy))
            tasks.append(task)
        
        # Wait for all to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        sync_results = {}
        for i, provider in enumerate(enabled_providers):
            result = results[i]
            operation = operations[provider]
            
            if isinstance(result, BaseException):
                if not isinstance(result, Exception):
                    raise result
                # Handle exception
                sync_result = SyncResult(
                    status=SyncStatus.ERROR,
                    provider=provider
                )
                sync_result.add_error(f"Sync failed: {str(result)}")
                sync_result.complete()
            else:
                sync_result = result
            
            operation.result = sync_result
            operation.completed_at = datetime.now(timezone.utc)
            sync_results[provider] = sync_result
            
            # Remove from active operations
            if provider in self.active_operations:
                del self.active_operations[provider]
            
            # Add to history
            self.sync_history.append(sync_result)
        
        # Trim history
        self._trim_sync_history()
        
        self.logger.info(f"Sync completed for {len(enabled_providers)} providers")
        return sync_results
    
    async def sync_provider(self, provider: AppSyncProvider, strategy: Optional[ConflictStrategy] = None) -> SyncResult:
        """Sync a specific provider.
        
        Args:
            provider: The provider to sync
            strategy: Optional conflict resolution strategy override
            
        Returns:
            Sync result
        """
        if provider not in self.adapters:
            raise ValueError(f"No adapter registered for {provider.value}")
        
        if not self.configs[provider].enabled:
            raise ValueError(f"Provider {provider.value} is not enabled")
        
        # Create sync operation
        operation = SyncOperation(provider=provider)
        self.active_operations[provider] = operation
        
        try:
            result = await self._sync_provider_internal(provider, strategy)
            operation.result = result
            operation.completed_at = datetime.now(timezone.utc)
            
            # Add to history
            self.sync_history.append(result)
            self._trim_sync_history()
            
            return result
            
        finally:
            # Clean up active operation
            if provider in self.active_operations:
                del self.active_operations[provider]
    
    async def _sync_provider_internal(self, provider: AppSyncProvider, strategy: Optional[ConflictStrategy] = None) -> SyncResult:
        """Internal sync implementation for a provider.
        
        Args:
            provider: The provider to sync
            strategy: Optional conflict resolution strategy override
            
        Returns:
            Sync result
        """
        adapter = self.adapters[provider]
        config = self.configs[provider]
        effective_strategy = strategy or config.conflict_strategy
        
        result = SyncResult(status=SyncStatus.SUCCESS, provider=provider)
        
        try:
            self.logger.info(f"Starting sync for {provider.value}")
            
            # Ensure authentication
            await adapter.ensure_authenticated()
            
            # Get last sync time for incremental sync
            last_sync_time = await self._get_last_sync_time(provider)
            
            # Fetch remote items
            remote_items = await adapter.fetch_items(since=last_sync_time)
            self.logger.info(f"Fetched {len(remote_items)} remote items from {provider.value}")
            
            # Get local todos that should be synced
            local_todos = await self._get_local_todos_for_sync(provider)
            self.logger.info(f"Found {len(local_todos)} local todos for sync")
            
            # Get existing mappings
            mappings = await self.mapping_store.get_mappings_for_provider(provider)
            mapping_dict = {m.todo_id: m for m in mappings}
            
            if config.sync_direction.value in ['bidirectional', 'pull_only']:
                await self._pull_remote_changes(adapter, remote_items, mapping_dict, result)
            
            # Always attempt bidirectional sync - conflicts shouldn't block new item creation
            if config.sync_direction in (SyncDirection.BIDIRECTIONAL, SyncDirection.PUSH_ONLY):
                if config.sync_direction == SyncDirection.BIDIRECTIONAL:
                    # Pull can change both files and mappings. Never push stale rows.
                    local_todos = await self._get_local_todos_for_sync(provider)
                    mappings = await self.mapping_store.get_mappings_for_provider(provider)
                    mapping_dict = {m.todo_id: m for m in mappings}
                if not result.errors:
                    await self._push_local_changes(adapter, local_todos, mapping_dict, result)
            
            # Handle conflicts if any were detected (after both pull and push operations)
            if result.conflicts_detected > 0:
                await self._resolve_conflicts(provider, effective_strategy, result)
            
            # Update last sync time
            if not result.errors and result.conflicts_detected > result.conflicts_resolved:
                result.status = SyncStatus.CONFLICT
            result.items_synced = result.items_created + result.items_updated + result.items_deleted
            if result.status == SyncStatus.SUCCESS:
                await self._update_last_sync_time(provider)
            
            result.complete()
            self.logger.info(f"Sync completed for {provider.value}: {result.items_synced} items synced")
            
        except Exception as e:
            result.add_error(f"Sync failed: {str(e)}")
            result.complete()
            self.logger.error(f"Sync failed for {provider.value}: {e}")
        
        return result
    
    async def _push_local_changes(self, adapter: AppSyncAdapter, local_todos: List[Todo], 
                                  mapping_dict: Dict[int, SyncMapping], result: SyncResult):
        """Push local changes to remote service."""
        # Get list of todo_ids that have pending conflicts to avoid pushing them
        conflicts = await self.mapping_store.get_conflicts_for_provider(adapter.provider, resolved=False)
        conflicted_todo_ids = {conflict.todo_id for conflict in conflicts}
        
        # Track which local todos we've seen (for deletion detection)
        
        for todo in local_todos:
            try:
                
                # Skip todos that have pending conflicts - they'll be handled in conflict resolution
                if todo.id in conflicted_todo_ids:
                    self.logger.debug(f"Skipping todo {todo.id} during push - has pending conflict")
                    continue
                
                existing_mapping = mapping_dict.get(todo.id)
                
                if existing_mapping:
                    # Check if this is actually a conflict
                    local_hash = self._compute_todo_hash(todo)
                    if (existing_mapping.local_hash and 
                        existing_mapping.local_hash != local_hash):
                        # Ensure remote item still exists before attempting update
                        remote_exists = True
                        if hasattr(adapter, 'verify_item_exists'):
                            remote_exists = await adapter.verify_item_exists(existing_mapping.external_id)
                        if not remote_exists:
                            await self._handle_deletion_conflict(existing_mapping, todo, None, result)
                            continue
                        
                        # Local has changes, push them
                        success = await adapter.update_item(existing_mapping.external_id, todo)
                        if success:
                            result.items_updated += 1
                            # Update mapping - remote hash will be updated during pull
                            existing_mapping.update_sync(local_hash, "")
                            await self.mapping_store.save_mapping(existing_mapping)
                        else:
                            result.add_error(f"Could not update task {todo.id}. Original link retained.")
                else:
                    # Create new item
                    external_id = await adapter.create_item(todo)
                    result.items_created += 1
                    
                    # Create new mapping
                    local_hash = self._compute_todo_hash(todo)
                    new_mapping = SyncMapping(
                        todo_id=todo.id,
                        external_id=external_id,
                        provider=adapter.provider,
                        last_synced=datetime.now(timezone.utc),
                        sync_hash=local_hash,
                        local_hash=local_hash
                    )
                    await self.mapping_store.save_mapping(new_mapping)
                    
            except Exception as e:
                result.add_error(f"Failed to push todo {todo.id}: {str(e)}")
        
        # Detect local deletions: mappings that exist but weren't seen in local todos

    def _apply_incoming(self, local: Todo, incoming: Todo, provider: Optional[AppSyncProvider] = None) -> Todo:
        """Change only portable fields, leaving the original identity and local metadata intact."""
        updated = deepcopy(local)
        for field_name in ("text", "description", "tags", "priority", "due_date", "project"):
            setattr(updated, field_name, getattr(incoming, field_name))
        if provider == AppSyncProvider.APPLE_REMINDERS:
            from ..domain.schedule import read_schedule, set_schedule

            # This bridge cannot represent local tags. A remote title edit
            # must never erase them or leave a stale due clock behind.
            updated.tags = local.tags.copy()
            set_schedule(updated, *read_schedule(incoming))
        if incoming.completed != updated.completed:
            if incoming.completed:
                updated.complete()
                updated.completed_date = incoming.completed_date
            else:
                updated.reopen()
        updated.modified = incoming.modified
        with self.storage.transaction():
            if self.storage.get_todo(local.id) != local:
                raise ValueError("Task changed during sync. Pull again before applying.")
            if updated.project != local.project and (local.parent_id is not None or local.children):
                raise ValueError("Move a parent and its children together before syncing.")
            if not self.storage.update_todo(updated):
                raise ValueError("Task no longer exists.")
        return updated

    async def _pull_remote_changes(self, adapter: AppSyncAdapter, remote_items: List[ExternalTodoItem],
                                   mapping_dict: Dict[int, SyncMapping], result: SyncResult):
        """Absence in an incremental or filtered listing never proves deletion."""
        external = {mapping.external_id: mapping for mapping in mapping_dict.values()}
        seen: set[str] = set()
        for item in remote_items:
            try:
                if not item.external_id or item.external_id in seen:
                    raise ValueError("Expected one item per external ID.")
                seen.add(item.external_id)
                mapping = external.get(item.external_id)
                remote_hash = item.compute_hash()
                incoming = item.to_todo(mapping.todo_id if mapping else None)
                if mapping is None:
                    if not item.project:
                        incoming.project = self.storage.config.default_project
                    new_id = self.storage.add_todo(incoming)
                    result.items_created += 1
                    mapping = SyncMapping(
                        todo_id=new_id, external_id=item.external_id,
                        provider=adapter.provider, last_synced=datetime.now(timezone.utc),
                        sync_hash=remote_hash, remote_hash=remote_hash,
                        local_hash=self._compute_todo_hash(incoming),
                    )
                    await self.mapping_store.save_mapping(mapping)
                    continue
                local = self.storage.get_todo(mapping.todo_id)
                if local is None:
                    await self._handle_deletion_conflict(mapping, None, item, result)
                    continue
                local_hash = self._compute_todo_hash(local)
                if mapping.remote_hash == remote_hash:
                    continue
                if not item.project:
                    incoming.project = local.project
                if local_hash != self._compute_todo_hash(incoming):
                    if mapping.local_hash and mapping.local_hash != local_hash:
                        await self._handle_sync_conflict(mapping, local, item, result)
                        continue
                    updated = self._apply_incoming(local, incoming, item.provider)
                    local_hash = self._compute_todo_hash(updated)
                    result.items_updated += 1
                mapping.update_sync(local_hash, remote_hash)
                await self.mapping_store.save_mapping(mapping)
            except Exception as exc:
                result.add_error(f"Failed to pull remote item {item.external_id}: {exc}")

    async def _resolve_conflicts(self, provider: AppSyncProvider, strategy: ConflictStrategy, result: SyncResult):
        """Resolve sync conflicts based on strategy."""
        # Get pending conflicts for this provider
        conflicts = await self.mapping_store.get_conflicts_for_provider(provider, resolved=False)
        
        for conflict in conflicts:
            try:
                if not conflict.local_todo or not conflict.remote_item:
                    # A missing record needs a separate, deliberate decision.
                    continue
                if strategy == ConflictStrategy.LOCAL_WINS:
                    # Keep local version, push to remote
                    await self._resolve_conflict_local_wins(conflict, result)
                elif strategy == ConflictStrategy.REMOTE_WINS:
                    # Keep remote version, update local
                    await self._resolve_conflict_remote_wins(conflict, result)
                elif strategy == ConflictStrategy.NEWEST_WINS:
                    # Keep version with latest timestamp
                    await self._resolve_conflict_newest_wins(conflict, result)
                elif strategy in (ConflictStrategy.MANUAL, ConflictStrategy.MERGE):
                    # Leave for manual resolution
                    continue
                elif strategy == ConflictStrategy.SKIP:
                    # Skip this conflict
                    conflict.resolve("skipped")
                    await self.mapping_store.save_conflict(conflict)
                
                result.conflicts_resolved += 1
                
            except Exception as e:
                result.add_error(f"Failed to resolve conflict for todo {conflict.todo_id}: {str(e)}")
    
    async def resolve_version(self, conflict: SyncConflict, prefer_local: bool) -> None:
        """Persist a decision only after the selected version has been applied."""
        if not conflict.local_todo or not conflict.remote_item:
            raise ValueError("A task is missing. Review both sources and the link before syncing.")
        current = self.storage.get_todo(conflict.todo_id)
        if current != conflict.local_todo:
            raise ValueError("Local task changed since the conflict. Sync again before resolving.")
        mapping = await self.mapping_store.get_mapping(conflict.todo_id, conflict.provider)
        if not mapping or mapping.external_id != conflict.external_id:
            raise ValueError("Task link changed. Sync again before resolving.")
        if prefer_local:
            adapter = self.adapters[conflict.provider]
            if not await adapter.update_item(mapping.external_id, current):
                raise ValueError("Remote update failed. Conflict is still open.")
            mapping.update_sync(self._compute_todo_hash(current), "")
        else:
            item = conflict.remote_item
            incoming = item.to_todo(conflict.todo_id)
            if not item.project:
                incoming.project = current.project
            updated = self._apply_incoming(current, incoming, item.provider)
            mapping.update_sync(self._compute_todo_hash(updated), item.compute_hash())
        await self.mapping_store.save_mapping(mapping)
        conflict.resolve("local_wins" if prefer_local else "remote_wins")
        await self.mapping_store.save_conflict(conflict)

    async def _resolve_conflict_local_wins(self, conflict: SyncConflict, result: SyncResult):
        await self.resolve_version(conflict, True)
        result.items_updated += 1

    async def _resolve_conflict_remote_wins(self, conflict: SyncConflict, result: SyncResult):
        await self.resolve_version(conflict, False)
        result.items_updated += 1

    def _get_last_modified_timestamp(self, obj) -> Optional[datetime]:
        """Safely retrieve and normalize timestamps for both local and external items.
        
        For Todo objects: uses 'modified' field with fallback to 'created'
        For ExternalTodoItem: prefers 'updated_at' with fallbacks to other timestamp fields
        
        Returns timezone-aware UTC datetime or None if no timestamp found.
        """
        from datetime import datetime, timezone
        
        ts = None
        
        # Define search order based on object type
        if hasattr(obj, 'modified'):  # Todo objects
            attr_order: tuple[str, ...] = ("modified", "created", "updated_at", "created_at")
        else:  # ExternalTodoItem and other objects
            attr_order = ("updated_at", "modified_at", "last_modified", "updated", "created_at", "created")
        
        # Find the first available timestamp
        for attr in attr_order:
            if hasattr(obj, attr):
                ts = getattr(obj, attr)
                if ts is not None:
                    break
        
        # Special handling for Todo objects - attempt fallback to storage file mtime
        if ts is None and hasattr(obj, 'modified') and hasattr(obj, 'id'):
            # This is likely a Todo object missing modified timestamp
            try:
                # Try to get file modification time from storage layer
                file_mtime = self._get_todo_file_mtime(obj.id)
                if file_mtime:
                    ts = file_mtime
                    self.logger.info(f"Used file mtime for Todo {obj.id} missing modified timestamp: {ts}")
            except Exception as e:
                self.logger.debug(f"Could not get file mtime for Todo {obj.id}: {e}")
        
        if ts is None:
            self.logger.debug(f"No timestamp found for object {type(obj).__name__}")
            return None
        
        # Handle string timestamps (ISO-8601 format)
        if isinstance(ts, str):
            try:
                # Support ISO-8601 with optional Z
                ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except ValueError as e:
                self.logger.warning(f"Failed to parse timestamp string '{ts}': {e}")
                return None
        
        # Ensure timezone-aware and convert to UTC
        if isinstance(ts, datetime):
            if ts.tzinfo is None:
                # Assume naive timestamps are UTC
                ts = ts.replace(tzinfo=timezone.utc)
            else:
                # Convert to UTC
                ts = ts.astimezone(timezone.utc)
            return ts
        
        self.logger.warning(f"Unexpected timestamp type {type(ts)} for value {ts}")
        return None
    
    def _get_todo_file_mtime(self, todo_id: int) -> Optional[datetime]:
        """Get file modification time for a todo as fallback timestamp.
        
        Args:
            todo_id: Local todo ID
            
        Returns:
            File modification time as timezone-aware UTC datetime or None
        """
        try:
            if hasattr(self.storage, 'get_todo_file_path'):
                # If storage provides file path access
                file_path = self.storage.get_todo_file_path(todo_id)
                if file_path and hasattr(file_path, 'stat'):
                    mtime = file_path.stat().st_mtime
                    return datetime.fromtimestamp(mtime, tz=timezone.utc)
            elif hasattr(self.storage, 'storage_path'):
                # Try to construct path based on storage location
                from pathlib import Path
                storage_path = Path(self.storage.storage_path)
                if storage_path.exists():
                    # Look for todo file patterns
                    todo_files = list(storage_path.glob(f"*{todo_id}*.md")) or list(storage_path.glob(f"todo_{todo_id}.*"))
                    if todo_files:
                        mtime = todo_files[0].stat().st_mtime
                        return datetime.fromtimestamp(mtime, tz=timezone.utc)
        except Exception as e:
            self.logger.debug(f"Failed to get file mtime for todo {todo_id}: {e}")
        
        return None
    
    async def _resolve_conflict_newest_wins(self, conflict: SyncConflict, result: SyncResult):
        """Resolve conflict by keeping newest version."""
        local_newer = False
        
        if conflict.local_todo and conflict.remote_item:
            local_time = self._get_last_modified_timestamp(conflict.local_todo)
            remote_time = self._get_last_modified_timestamp(conflict.remote_item)
            
            # Determine which is newer with proper fallback handling
            if local_time and remote_time:
                local_newer = local_time > remote_time
            elif local_time and not remote_time:
                # Only local has timestamp - prefer local
                local_newer = True
            elif remote_time and not local_time:
                # Only remote has timestamp - prefer remote
                local_newer = False
            else:
                # Neither has timestamp - default to local wins
                local_newer = True
                self.logger.warning(f"No timestamps available for conflict {conflict.todo_id}, defaulting to local wins")
            
            self.logger.info(f"Conflict resolution for todo {conflict.todo_id} (external_id={conflict.external_id}): "
                           f"local_time={local_time}, remote_time={remote_time}, "
                           f"choosing={'local' if local_newer else 'remote'}")
        else:
            # Fallback if objects are missing
            local_newer = True
            self.logger.warning(f"Missing objects for conflict {conflict.todo_id}, defaulting to local wins")
        
        if local_newer:
            await self._resolve_conflict_local_wins(conflict, result)
        else:
            await self._resolve_conflict_remote_wins(conflict, result)
    
    async def _handle_sync_conflict(self, mapping: SyncMapping, local_todo: Todo, 
                                   remote_item: ExternalTodoItem, result: SyncResult):
        """Handle sync conflicts between local and remote changes."""
        # Create conflict record for resolution
        conflict = SyncConflict(
            todo_id=local_todo.id,
            external_id=mapping.external_id,
            provider=mapping.provider,
            conflict_type=ConflictType.MODIFIED_BOTH,
            local_todo=local_todo,
            remote_item=remote_item,
            detected_at=datetime.now(timezone.utc)
        )
        
        await self.mapping_store.save_conflict(conflict)
        result.conflicts_detected += 1
        self.logger.warning(f"Sync conflict detected for todo {local_todo.id}")
    
    async def _handle_deletion_conflict(self, mapping: SyncMapping, local_todo: Optional[Todo], 
                                       remote_item: Optional[ExternalTodoItem], result: SyncResult):
        """Handle conflicts involving deletions."""
        if local_todo and not remote_item:
            conflict_type = ConflictType.DELETED_REMOTE
        elif not local_todo and remote_item:
            conflict_type = ConflictType.DELETED_LOCAL
        elif not local_todo and not remote_item:
            conflict_type = ConflictType.DELETED_LOCAL
        else:
            conflict_type = ConflictType.MODIFIED_BOTH
        
        conflict = SyncConflict(
            todo_id=mapping.todo_id,
            external_id=mapping.external_id,
            provider=mapping.provider,
            conflict_type=conflict_type,
            local_todo=local_todo,
            remote_item=remote_item,
            detected_at=datetime.now(timezone.utc)
        )
        
        both_deleted = not local_todo and not remote_item

        if both_deleted:
            await self.mapping_store.delete_mapping(mapping.todo_id, mapping.provider)
            conflict.resolve("both_deleted_cleanup")
            await self.mapping_store.save_conflict(conflict)
            result.conflicts_resolved += 1
        else:
            await self.mapping_store.save_conflict(conflict)
            result.conflicts_detected += 1
            self.logger.warning(
                f"Deletion conflict detected: {conflict_type.value} for todo {mapping.todo_id}"
            )
    
    # Utility Methods
    
    async def _get_local_todos_for_sync(self, provider: AppSyncProvider) -> List[Todo]:
        """Get local todos that should be synced for a provider."""
        all_todos = self.storage.get_all_todos()
        if len({task.id for task in all_todos}) != len(all_todos):
            raise ValueError("Resolve duplicate local task IDs before syncing.")
        adapter = self.adapters[provider]
        
        # Filter todos based on sync criteria
        syncable_todos = []
        for todo in all_todos:
            if adapter.should_sync_todo(todo):
                syncable_todos.append(todo)
        
        return syncable_todos
    
    async def _get_last_sync_time(self, provider: AppSyncProvider) -> Optional[datetime]:
        """Get the last successful sync time for a provider."""
        # Look through sync history for the last successful sync
        for result in reversed(self.sync_history):
            if result.provider == provider and result.status == SyncStatus.SUCCESS:
                return result.started_at
        return None
    
    async def _update_last_sync_time(self, provider: AppSyncProvider):
        """Update the last sync time for a provider."""
        # This is automatically handled by adding results to sync history
        pass
    
    def _compute_todo_hash(self, todo: Todo) -> str:
        """Compute hash for a todo for change detection."""
        # Create an external todo item to use its hash function
        external_item = ExternalTodoItem(
            external_id="",
            provider=AppSyncProvider.TODOIST,  # Doesn't matter for hashing
            title=todo.text,
            description=todo.description,
            due_date=todo.due_date,
            priority=todo.priority.value if todo.priority else None,
            tags=todo.tags,
            project=todo.project,
            completed=todo.completed,
            completed_at=todo.completed_date if todo.completed else None
        )
        from ..domain.schedule import read_schedule

        clock, lead = read_schedule(todo)
        if clock:
            external_item.raw_data.update(clock=clock, lead=lead)
        return external_item.compute_hash()
    
    def _trim_sync_history(self):
        """Trim sync history to maximum entries."""
        if len(self.sync_history) > self.max_history_entries:
            self.sync_history = self.sync_history[-self.max_history_entries:]
    
    # Status and Information Methods
    
    def get_sync_status(self) -> Dict[str, Any]:
        """Get current sync status for all providers.
        
        Returns:
            Dictionary with sync status information
        """
        status: dict[str, Any] = {
            'providers': {},
            'active_operations': len(self.active_operations),
            'total_registered': len(self.adapters),
            'total_enabled': len(self.get_enabled_providers())
        }
        
        for provider in self.adapters:
            config = self.configs[provider]
            adapter = self.adapters[provider]
            
            # Find last sync result
            last_result = None
            for result in reversed(self.sync_history):
                if result.provider == provider:
                    last_result = result
                    break
            
            provider_status = {
                'enabled': config.enabled,
                'provider_name': adapter.provider_name,
                'auto_sync': config.auto_sync,
                'sync_direction': config.sync_direction.value,
                'conflict_strategy': config.conflict_strategy.value,
                'last_sync': last_result.started_at.isoformat() if last_result else None,
                'last_sync_status': last_result.status.value if last_result else None,
                'last_sync_duration': last_result.duration_seconds if last_result else None,
                'is_syncing': provider in self.active_operations,
                'supported_features': adapter.get_supported_features()
            }
            
            if last_result:
                provider_status.update({
                    'items_synced': last_result.items_synced,
                    'conflicts_detected': last_result.conflicts_detected,
                    'errors': len(last_result.errors)
                })
            
            status['providers'][provider.value] = provider_status
        
        return status
    
    def get_sync_history(self, limit: Optional[int] = None) -> List[SyncResult]:
        """Get sync history.
        
        Args:
            limit: Optional limit on number of results
            
        Returns:
            List of sync results, newest first
        """
        history = list(reversed(self.sync_history))
        if limit:
            history = history[:limit]
        return history
    
    def cancel_sync(self, provider: AppSyncProvider) -> bool:
        """Cancel an active sync operation.
        
        Args:
            provider: Provider to cancel sync for
            
        Returns:
            True if sync was cancelled, False if no active sync
        """
        if provider in self.active_operations:
            operation = self.active_operations[provider]
            operation.cancelled = True
            operation.completed_at = datetime.now(timezone.utc)
            del self.active_operations[provider]
            
            self.logger.info(f"Cancelled sync for {provider.value}")
            return True
        
        return False
    
    def cancel_all_syncs(self) -> int:
        """Cancel all active sync operations.
        
        Returns:
            Number of syncs that were cancelled
        """
        count = len(self.active_operations)
        
        for provider in list(self.active_operations.keys()):
            self.cancel_sync(provider)
        
        self.logger.info(f"Cancelled {count} active sync operations")
        return count