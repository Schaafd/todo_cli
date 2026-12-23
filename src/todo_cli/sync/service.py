"""Multi-device synchronization system for Todo CLI.

Provides cloud storage sync, conflict resolution, and offline mode support
for seamless multi-device todo management.
"""

import json
import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import access
from ..config import get_config
from ..safe_files import WORKSPACE_BYTES, read_regular, require_directory, require_regular
from ..core.errors import StorageError
from ..domain import Todo
from ..storage import Storage, write_text_atomic
from ..validation import validate_project_name, validate_task_text, validate_todo_id


class SyncProvider(Enum):
    """Supported sync providers"""

    DROPBOX = "dropbox"
    GOOGLE_DRIVE = "google_drive"
    ICLOUD = "icloud"
    ONEDRIVE = "onedrive"
    WEBDAV = "webdav"
    GIT = "git"
    LOCAL_FILE = "local_file"


class ConflictStrategy(Enum):
    """Conflict resolution strategies"""

    LOCAL_WINS = "local_wins"
    REMOTE_WINS = "remote_wins"
    NEWEST_WINS = "newest_wins"
    MANUAL = "manual"
    MERGE = "merge"


class SyncStatus(Enum):
    """Sync operation status"""

    SUCCESS = "success"
    CONFLICT = "conflict"
    ERROR = "error"
    NO_CHANGES = "no_changes"


@dataclass
class SyncEvent:
    """Sync event record"""

    timestamp: datetime
    event_type: str  # "push", "pull", "conflict", "merge"
    status: SyncStatus
    changes_count: int = 0
    conflicts_count: int = 0
    error_message: Optional[str] = None
    device_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type,
            "status": self.status.value,
            "changes_count": self.changes_count,
            "conflicts_count": self.conflicts_count,
            "error_message": self.error_message,
            "device_id": self.device_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SyncEvent":
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            event_type=data["event_type"],
            status=SyncStatus(data["status"]),
            changes_count=data.get("changes_count", 0),
            conflicts_count=data.get("conflicts_count", 0),
            error_message=data.get("error_message"),
            device_id=data.get("device_id", ""),
        )


@dataclass
class TodoConflict:
    """Todo item conflict representation"""

    todo_id: int
    local_todo: Optional[Todo]
    remote_todo: Optional[Todo]
    conflict_type: str  # "modified", "deleted_local", "deleted_remote", "created_both"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "todo_id": self.todo_id,
            "local_todo": self.local_todo.to_dict() if self.local_todo else None,
            "remote_todo": self.remote_todo.to_dict() if self.remote_todo else None,
            "conflict_type": self.conflict_type,
        }


@dataclass
class SyncConfig:
    """Synchronization configuration"""

    provider: SyncProvider
    enabled: bool = True
    auto_sync: bool = True
    sync_interval: int = 300  # seconds (5 minutes)
    conflict_strategy: ConflictStrategy = ConflictStrategy.NEWEST_WINS

    # Provider-specific settings
    sync_path: Optional[str] = None  # File path or URL
    auth_token: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None

    # Sync settings
    sync_completed_tasks: bool = True
    sync_archived_tasks: bool = False
    max_history_days: int = 30
    compression_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider.value,
            "enabled": self.enabled,
            "auto_sync": self.auto_sync,
            "sync_interval": self.sync_interval,
            "conflict_strategy": self.conflict_strategy.value,
            "sync_path": self.sync_path,
            "auth_token": self.auth_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "sync_completed_tasks": self.sync_completed_tasks,
            "sync_archived_tasks": self.sync_archived_tasks,
            "max_history_days": self.max_history_days,
            "compression_enabled": self.compression_enabled,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SyncConfig":
        return cls(
            provider=SyncProvider(data["provider"]),
            enabled=data.get("enabled", True),
            auto_sync=data.get("auto_sync", True),
            sync_interval=data.get("sync_interval", 300),
            conflict_strategy=ConflictStrategy(data.get("conflict_strategy", "newest_wins")),
            sync_path=data.get("sync_path"),
            auth_token=data.get("auth_token"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            sync_completed_tasks=data.get("sync_completed_tasks", True),
            sync_archived_tasks=data.get("sync_archived_tasks", False),
            max_history_days=data.get("max_history_days", 30),
            compression_enabled=data.get("compression_enabled", True),
        )


class SyncAdapter:
    """Base class for sync adapters"""

    def __init__(self, config: SyncConfig):
        self.config = config

    def is_available(self) -> bool:
        """Check if sync provider is available"""
        raise NotImplementedError

    def upload_data(self, data: str, filename: str) -> bool:
        """Upload data to sync provider"""
        raise NotImplementedError

    def download_data(self, filename: str) -> Optional[str]:
        """Download data from sync provider"""
        raise NotImplementedError

    def list_files(self) -> List[str]:
        """List available files"""
        raise NotImplementedError

    def delete_file(self, filename: str) -> bool:
        """Delete file from sync provider"""
        raise NotImplementedError


class LocalFileAdapter(SyncAdapter):
    """Local file system sync adapter"""

    def is_available(self) -> bool:
        """Check if local sync path is accessible"""
        if not self.config.sync_path:
            return False

        sync_dir = self.directory
        return sync_dir.is_dir() or (not sync_dir.exists() and sync_dir.parent.is_dir())

    @property
    def directory(self) -> Path:
        if not self.config.sync_path:
            raise ValueError("No sync folder configured.")
        folder = Path(self.config.sync_path)
        access.check_workspace_path(folder)
        require_directory(folder)
        return folder

    def _file(self, filename: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.json", filename):
            raise StorageError("Expected a task snapshot filename.")
        path = self.directory / filename
        require_regular(path, missing=True)
        return path

    def upload_data(self, data: str, filename: str) -> bool:
        """Save data to local file"""
        try:
            sync_path = self.directory
            sync_path.mkdir(parents=True, exist_ok=True)

            file_path = self._file(filename)
            if len(data.encode()) > WORKSPACE_BYTES:
                raise StorageError("The snapshot is too large to sync safely.")
            write_text_atomic(file_path, data)

            return True
        except Exception as e:
            print(f"Error uploading to local file: {e}")
            return False

    def download_data(self, filename: str) -> Optional[str]:
        """Read data from local file"""
        try:
            file_path = self._file(filename)
            if file_path.exists():
                return read_regular(file_path, WORKSPACE_BYTES)[0].decode("utf-8")
            return None
        except Exception as e:
            print(f"Error downloading from local file: {e}")
            return None

    def list_files(self) -> List[str]:
        """List files in sync directory"""
        try:
            sync_path = self.directory
            if sync_path.exists():
                return [f.name for f in sync_path.iterdir() if f.is_file()]
            return []
        except Exception as e:
            raise StorageError(f"Cannot list sync files: {e}") from e

    def delete_file(self, filename: str) -> bool:
        """Delete file from sync directory"""
        try:
            file_path = self._file(filename)
            if file_path.exists():
                file_path.unlink()
            return True
        except Exception as e:
            print(f"Error deleting file: {e}")
            return False


class GitAdapter(LocalFileAdapter):
    """Sync one device file in a dedicated, existing tracking checkout."""

    def _git(self, *args):
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
             "-C", str(self.directory), *args],
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
        if result.returncode:
            # A failing remote can put credentials in stderr. Leave those out of CLI errors.
            raise StorageError(f"Git {args[0]} failed. Check the tracking checkout and upstream.")
        return result.stdout.strip()

    def is_available(self) -> bool:
        if not self.config.sync_path or not (Path(self.config.sync_path) / ".git").exists():
            return False
        try:
            return self._git("rev-parse", "--is-inside-work-tree") == "true"
        except (StorageError, OSError, subprocess.TimeoutExpired):
            return False

    def list_files(self) -> list[str]:
        # Update even if no device files exist locally yet. Never create a merge commit.
        self._git("pull", "--ff-only")
        return self._git("ls-files", "--", "todos_*.json").splitlines()

    def _publish(self, filename: str, data: str | None) -> bool:
        if not re.fullmatch(r"todos_[A-Za-z0-9_-]+\.json", filename):
            raise StorageError("Expected a task snapshot filename.")
        branch = self._git("symbolic-ref", "--short", "HEAD")
        remote = self._git("config", "--get", f"branch.{branch}.remote")
        target = self._git("config", "--get", f"branch.{branch}.merge")
        if not target.startswith("refs/heads/") or self._git("rev-list", "--count", "@{upstream}..HEAD") != "0":
            raise StorageError("Resolve unpublished commits in the sync checkout first.")
        if self._git("status", "--porcelain", "--", filename):
            raise StorageError(f"Review unsaved changes to {filename} before syncing.")
        if data is None:
            self._git("rm", "--", filename)
        else:
            if not super().upload_data(data, filename):
                return False
            self._git("add", "--", filename)
        if self._git("diff", "--cached", "--name-only", "--", filename):
            self._git("commit", "--only", "-m", f"Sync {filename}", "--", filename)
            self._git("push", "--no-follow-tags", "--", remote, f"HEAD:{target}")
        return True

    def upload_data(self, data: str, filename: str) -> bool:
        return self._publish(filename, data)

    def delete_file(self, filename: str) -> bool:
        return self._publish(filename, None)


class SyncManager:
    """Main synchronization manager"""

    def __init__(self, todo_manager=None):
        self.todo_manager = todo_manager
        self.config_obj = get_config()
        self.sync_config: Optional[SyncConfig] = None
        self.adapter: Optional[SyncAdapter] = None

        # Sync state files
        access.check_workspace_path(Path(self.config_obj.data_dir))
        self.sync_dir = access.device_state(self.config_obj) / "sync"
        require_directory(self.sync_dir)
        self.sync_dir.mkdir(parents=True, exist_ok=True)

        self.sync_history_file = self.sync_dir / "sync_history.json"
        self.conflicts_file = self.sync_dir / "conflicts.json"
        self.device_id_file = self.sync_dir / "device_id.txt"

        # Load or generate device ID
        self.device_id = self._load_or_create_device_id()

        # Load sync history
        self.sync_history = self._load_sync_history()

        # Load pending conflicts
        self.pending_conflicts = self._load_conflicts()

    def _load_or_create_device_id(self) -> str:
        """Fail closed if the file is damaged instead of creating a second identity."""
        if require_regular(self.device_id_file, missing=True):
            device_id = read_regular(self.device_id_file, 4096)[0].decode("utf-8").strip()
            if not device_id or not all(c.isalnum() or c in "-_" for c in device_id):
                raise StorageError(f"Invalid device ID in {self.device_id_file}.")
            return device_id
        device_id = str(uuid.uuid4())
        write_text_atomic(self.device_id_file, device_id)
        return device_id

    def _load_sync_history(self) -> List[SyncEvent]:
        """Load sync history from file"""
        if self.sync_history_file.exists():
            try:
                data = json.loads(read_regular(self.sync_history_file, WORKSPACE_BYTES)[0])
                return [SyncEvent.from_dict(event) for event in data]
            except (ValueError, KeyError, TypeError) as exc:
                raise StorageError(f"Cannot read {self.sync_history_file}: {exc}") from exc
        return []

    def _save_sync_history(self):
        data = [event.to_dict() for event in self.sync_history]
        write_text_atomic(self.sync_history_file, json.dumps(data, indent=2))

    def _load_conflicts(self) -> List[TodoConflict]:
        """Load pending conflicts from file"""
        if self.conflicts_file.exists():
            try:
                data = json.loads(read_regular(self.conflicts_file, WORKSPACE_BYTES)[0])
                conflicts = []
                for conflict_data in data:
                    local_todo = None
                    remote_todo = None

                    if conflict_data.get("local_todo"):
                        local_todo = Todo.from_dict(conflict_data["local_todo"])
                    if conflict_data.get("remote_todo"):
                        remote_todo = Todo.from_dict(conflict_data["remote_todo"])

                    conflicts.append(
                        TodoConflict(
                            todo_id=conflict_data["todo_id"],
                            local_todo=local_todo,
                            remote_todo=remote_todo,
                            conflict_type=conflict_data["conflict_type"],
                        )
                    )
                return conflicts
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise StorageError(f"Cannot read {self.conflicts_file}: {exc}") from exc
        return []

    def _save_conflicts(self):
        data = [conflict.to_dict() for conflict in self.pending_conflicts]
        write_text_atomic(self.conflicts_file, json.dumps(data, indent=2))

    def configure_sync(self, sync_config: SyncConfig) -> bool:
        """Configure synchronization settings"""
        if sync_config.sync_path:
            access.check_workspace_path(Path(sync_config.sync_path))
        self.sync_config = sync_config

        # Create appropriate adapter
        if sync_config.provider == SyncProvider.LOCAL_FILE:
            self.adapter = LocalFileAdapter(sync_config)
        elif sync_config.provider == SyncProvider.GIT:
            self.adapter = GitAdapter(sync_config)
        else:
            print(f"Sync provider {sync_config.provider} not yet implemented")
            return False

        return self.adapter.is_available()

    def sync_up(self) -> SyncStatus:
        """Push local changes to remote"""
        if not self._check_sync_ready() or not self.adapter or not self.sync_config:
            return SyncStatus.ERROR

        try:
            # Get all todos
            todos = (
                self.todo_manager.get_all_todos()
                if isinstance(self.todo_manager, Storage)
                else self.todo_manager.get_todos()
            )

            # Filter todos based on config
            filtered_todos = self._filter_todos_for_sync(todos)

            # Create sync data
            sync_data = {
                "device_id": self.device_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "todos": [todo.to_dict() for todo in filtered_todos],
                "version": "1.0",
            }

            # Serialize and upload
            data_json = json.dumps(sync_data, indent=2)
            filename = f"todos_{self.device_id}.json"

            if self.adapter.upload_data(data_json, filename):
                # Record sync event
                event = SyncEvent(
                    timestamp=datetime.now(timezone.utc),
                    event_type="push",
                    status=SyncStatus.SUCCESS,
                    changes_count=len(filtered_todos),
                    device_id=self.device_id,
                )
                self.sync_history.append(event)
                self._save_sync_history()

                return SyncStatus.SUCCESS
            else:
                return SyncStatus.ERROR

        except Exception as e:
            print(f"Sync up error: {e}")
            return SyncStatus.ERROR

    def _incoming_tasks(self, filenames: List[str]) -> list[Todo]:
        """Validate every device before applying anything. File order has no meaning."""
        if not self.adapter:
            raise ValueError("No sync provider configured.")
        latest: dict[int, Todo] = {}
        for filename in filenames:
            if filename == f"todos_{self.device_id}.json":
                continue
            data = self.adapter.download_data(filename)
            if not data:
                raise ValueError(f"Unreadable or empty device file: {filename}.")
            payload = json.loads(data)
            if not isinstance(payload, dict) or not isinstance(payload.get("todos"), list):
                raise ValueError(f"Invalid device file: {filename}.")
            seen = set()
            for row in payload["todos"]:
                if not isinstance(row, dict) or not row.get("created") or not row.get("modified"):
                    raise ValueError(f"Missing timestamps in {filename}.")
                for key in ("created", "modified"):
                    datetime.fromisoformat(row[key])
                task = Todo.from_dict(row)
                validate_todo_id(task.id)
                validate_task_text(task.text)
                validate_project_name(task.project)
                if task.id in seen:
                    raise ValueError(f"Duplicate ID {task.id} in {filename}.")
                seen.add(task.id)
                other = latest.get(task.id)
                if other and (
                    other.created != task.created
                    or (other.modified == task.modified and self._todos_conflict(other, task))
                ):
                    raise ValueError(f"Device copies disagree on task {task.id}. Reconcile the source files first.")
                if not other or task.modified > other.modified:
                    latest[task.id] = task
        return list(latest.values())

    def sync_down(self) -> SyncStatus:
        """Pull remote changes and merge"""
        if not self._check_sync_ready() or not self.adapter or not self.sync_config:
            return SyncStatus.ERROR

        try:
            # List available files
            files = self.adapter.list_files()
            todo_files = [f for f in files if f.startswith("todos_") and f.endswith(".json")]

            incoming = self._incoming_tasks(todo_files)
            conflicts, total_changes = self._merge_remote_todos(incoming)
            reviewed = {task.id for task in incoming}
            before = len(self.pending_conflicts)
            self.pending_conflicts = [c for c in self.pending_conflicts if c.todo_id not in reviewed]
            if before != len(self.pending_conflicts) and not conflicts:
                self._save_conflicts()

            # Handle conflicts
            status = SyncStatus.SUCCESS
            if conflicts:
                self.pending_conflicts.extend(conflicts)
                self._save_conflicts()

                if self.sync_config.conflict_strategy == ConflictStrategy.MANUAL:
                    status = SyncStatus.CONFLICT
                else:
                    # Auto-resolve conflicts
                    resolved = self._auto_resolve_conflicts(conflicts)
                    if not resolved:
                        status = SyncStatus.CONFLICT

            if self.pending_conflicts:
                status = SyncStatus.CONFLICT
            event = SyncEvent(
                timestamp=datetime.now(timezone.utc),
                event_type="pull",
                status=status,
                changes_count=total_changes,
                conflicts_count=len(conflicts),
                device_id=self.device_id,
            )
            self.sync_history.append(event)
            self._save_sync_history()

            return status

        except Exception as e:
            print(f"Sync down error: {e}")
            return SyncStatus.ERROR

    def full_sync(self) -> SyncStatus:
        """Perform full bidirectional sync"""
        if not self._check_sync_ready() or not self.adapter or not self.sync_config:
            return SyncStatus.ERROR

        # First pull remote changes
        down_status = self.sync_down()

        if down_status in (SyncStatus.ERROR, SyncStatus.CONFLICT):
            return down_status
        up_status = self.sync_up()

        # Return worst status
        if down_status == SyncStatus.ERROR or up_status == SyncStatus.ERROR:
            return SyncStatus.ERROR
        elif down_status == SyncStatus.CONFLICT or up_status == SyncStatus.CONFLICT:
            return SyncStatus.CONFLICT
        else:
            return SyncStatus.SUCCESS

    def _check_sync_ready(self) -> bool:
        """Check if sync is properly configured and available"""
        if not self.sync_config or not self.adapter:
            print("Sync not configured")
            return False

        access.check_workspace_path(Path(self.config_obj.data_dir))
        if self.sync_config.sync_path:
            access.check_workspace_path(Path(self.sync_config.sync_path))
        if not self.sync_config.enabled:
            print("Sync is disabled")
            return False

        if not self.adapter.is_available():
            print("Sync provider not available")
            return False

        return True

    def _filter_todos_for_sync(self, todos: List[Todo]) -> List[Todo]:
        """Filter todos based on sync configuration"""
        if self.sync_config is None:
            raise ValueError("No sync provider configured.")
        filtered = todos

        # Filter by completion status
        if not self.sync_config.sync_completed_tasks:
            filtered = [t for t in filtered if not t.completed]

        # Filter by archive status
        if not self.sync_config.sync_archived_tasks:
            filtered = [t for t in filtered if not getattr(t, "archived", False)]

        # Filter by age
        if self.sync_config.max_history_days > 0:
            cutoff = datetime.now(timezone.utc) - timedelta(days=self.sync_config.max_history_days)
            # Handle timezone-aware comparison
            filtered_by_age = []
            for t in filtered:
                if t.created:
                    # Make created datetime timezone-aware if it isn't already
                    created_dt = t.created
                    if created_dt.tzinfo is None:
                        created_dt = created_dt.replace(tzinfo=timezone.utc)
                    if created_dt >= cutoff:
                        filtered_by_age.append(t)
                else:
                    filtered_by_age.append(t)  # Include todos with no creation date
            filtered = filtered_by_age

        return filtered

    def _merge_remote_todos(self, remote_todos: list[Todo]) -> Tuple[List[TodoConflict], int]:
        """Merge at most one version of each task."""
        conflicts = []
        changes_count = 0
        storage = self.todo_manager if isinstance(self.todo_manager, Storage) else None
        local_todos = storage.get_all_todos() if storage else self.todo_manager.get_todos()
        incoming: dict[str, list[Todo]] = {}

        # Create lookup for local todos
        local_by_id = {todo.id: todo for todo in local_todos}
        if len(local_by_id) != len(local_todos):
            raise ValueError("Resolve duplicate local IDs before syncing.")

        # Process remote todos
        for remote_todo in remote_todos:
            local_todo = local_by_id.get(remote_todo.id)

            if local_todo is None:
                if storage:
                    incoming.setdefault(remote_todo.project, []).append(remote_todo)
                else:
                    self.todo_manager.add_todo(
                        remote_todo.text,
                        project=remote_todo.project,
                        priority=remote_todo.priority,
                        due_date=remote_todo.due_date,
                        tags=remote_todo.tags,
                        description=remote_todo.description,
                    )
                changes_count += 1
            else:
                # Check for conflicts
                if self._todos_conflict(local_todo, remote_todo):
                    conflict = TodoConflict(
                        todo_id=remote_todo.id,
                        local_todo=local_todo,
                        remote_todo=remote_todo,
                        conflict_type="created_both" if local_todo.created != remote_todo.created else "modified",
                    )
                    conflicts.append(conflict)
                elif remote_todo.modified > local_todo.modified:
                    # Remote is newer, update local
                    self._update_local_todo(local_todo.id, remote_todo)
                    changes_count += 1

        if storage:
            for project_name, received in incoming.items():
                project, existing = storage.load_project(project_name)
                storage.save_project(project, [*existing, *received])
        return conflicts, changes_count

    def _todos_conflict(self, local_todo: Todo, remote_todo: Todo) -> bool:
        """Check if two todos have conflicting changes"""
        local, remote = local_todo.to_dict(), remote_todo.to_dict()
        for item in (local, remote):
            item.pop("modified", None)
            item.pop("children", None)
        return local != remote

    def _update_local_todo(self, todo_id: int, remote_todo: Todo):
        """Update local todo with remote data"""
        if isinstance(self.todo_manager, Storage):
            if not self.todo_manager.update_todo(remote_todo):
                raise ValueError(f"Local task {todo_id} no longer exists.")
            return
        self.todo_manager.update_todo(
            todo_id,
            text=remote_todo.text,
            project=remote_todo.project,
            priority=remote_todo.priority,
            due_date=remote_todo.due_date,
            completed=remote_todo.completed,
            description=remote_todo.description,
            tags=remote_todo.tags,
        )

    def _auto_resolve_conflicts(self, conflicts: List[TodoConflict]) -> bool:
        """Auto-resolve conflicts based on strategy"""
        if self.sync_config is None:
            return False
        strategy = self.sync_config.conflict_strategy

        for conflict in conflicts:
            if (
                not conflict.local_todo
                or not conflict.remote_todo
                or conflict.conflict_type == "created_both"
                or strategy == ConflictStrategy.MERGE
                or (
                    strategy == ConflictStrategy.NEWEST_WINS
                    and conflict.local_todo.modified == conflict.remote_todo.modified
                )
            ):
                return False
            try:
                if strategy == ConflictStrategy.LOCAL_WINS:
                    # Keep local version, do nothing
                    pass
                elif strategy == ConflictStrategy.REMOTE_WINS:
                    # Use remote version
                    if conflict.remote_todo:
                        self._update_local_todo(conflict.todo_id, conflict.remote_todo)
                elif strategy == ConflictStrategy.NEWEST_WINS:
                    # Use whichever was modified more recently
                    if (
                        conflict.remote_todo
                        and conflict.local_todo
                        and conflict.remote_todo.modified > conflict.local_todo.modified
                    ):
                        self._update_local_todo(conflict.todo_id, conflict.remote_todo)

                # Remove from pending conflicts
                self.pending_conflicts = [c for c in self.pending_conflicts if c.todo_id != conflict.todo_id]
            except Exception as e:
                print(f"Error resolving conflict for todo {conflict.todo_id}: {e}")
                return False

        self._save_conflicts()
        return True

    def resolve_conflict_manually(self, todo_id: int, resolution: str) -> bool:
        """Manually resolve a specific conflict"""
        conflict = next((c for c in self.pending_conflicts if c.todo_id == todo_id), None)

        if not conflict:
            return False

        try:
            if isinstance(self.todo_manager, Storage):
                current = self.todo_manager.get_todo(todo_id)
                if current is None or not conflict.local_todo or current.to_dict() != conflict.local_todo.to_dict():
                    raise ValueError("Task changed since this conflict. Pull again before resolving.")
            if resolution == "local":
                # Keep local version
                pass
            elif resolution == "remote":
                # Use remote version
                if conflict.remote_todo:
                    self._update_local_todo(todo_id, conflict.remote_todo)
            else:
                return False

            # Remove from pending conflicts
            self.pending_conflicts = [c for c in self.pending_conflicts if c.todo_id != todo_id]
            self._save_conflicts()

            return True
        except Exception as e:
            print(f"Error resolving conflict manually: {e}")
            return False

    def get_sync_status(self) -> Dict[str, Any]:
        """Get current sync status"""
        last_sync = None
        if self.sync_history:
            last_sync = self.sync_history[-1].to_dict()

        return {
            "configured": self.sync_config is not None,
            "enabled": self.sync_config.enabled if self.sync_config else False,
            "provider": self.sync_config.provider.value if self.sync_config else None,
            "available": self.adapter.is_available() if self.adapter else False,
            "last_sync": last_sync,
            "pending_conflicts": len(self.pending_conflicts),
            "device_id": self.device_id,
        }

    def get_pending_conflicts(self) -> List[Dict[str, Any]]:
        """Get list of pending conflicts"""
        return [conflict.to_dict() for conflict in self.pending_conflicts]

    def get_sync_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get sync history"""
        recent_history = self.sync_history[-limit:] if len(self.sync_history) > limit else self.sync_history
        return [event.to_dict() for event in recent_history]
