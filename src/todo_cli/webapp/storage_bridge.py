"""
Storage Bridge Layer

Bridges the web application with the existing CLI storage system, providing:
- User-scoped access to projects and tasks
- Multi-user concurrent access safety
- Permission management
- Integration with existing markdown storage
"""

from pathlib import Path
from typing import List, Optional, Tuple, Dict, Set
from datetime import UTC, datetime
import json
import threading

from ..safe_files import read_regular, require_regular
from ..access import device_state
from ..storage import Storage, write_text_atomic
from ..application.task_schedule import SCHEDULE_FIELDS, update_schedule
from ..validation import validate_project_name, validate_task_text
from ..domain import Todo, Project, TodoStatus, Priority
from ..config import ConfigModel, get_config
from .database import DatabaseManager, User, get_db


# ============================================================================
# User Permissions
# ============================================================================

class UserPermissions:
    """Manages user permissions for projects"""
    
    def __init__(self, db: DatabaseManager, profile: Optional[Path] = None):
        self.db = db
        self.permissions_file = (profile or device_state(get_config())) / "web_permissions.json"
        self._lock = threading.Lock()
        self._ensure_permissions_file()
    
    def _ensure_permissions_file(self):
        """Ensure permissions file exists"""
        if not self.permissions_file.exists():
            self.permissions_file.parent.mkdir(parents=True, exist_ok=True)
            self._save_permissions({})
    
    def _load_permissions(self) -> Dict[str, Dict[str, List[str]]]:
        """Load permissions from file
        
        Returns:
            Dict mapping user_id -> {project_name: [permissions]}
        """
        try:
            permissions = json.loads(read_regular(self.permissions_file, 4 * 1024 * 1024)[0])
            if not isinstance(permissions, dict):
                return {}
            for rules in permissions.values():
                if not isinstance(rules, dict) or any(
                    not isinstance(actions, list) or not all(isinstance(a, str) for a in actions)
                    for actions in rules.values()
                ):
                    return {}
            return permissions
        except Exception:
            return {}
    
    def _save_permissions(self, permissions: Dict[str, Dict[str, List[str]]]):
        """Save permissions to file"""
        require_regular(self.permissions_file, missing=True)
        write_text_atomic(self.permissions_file, json.dumps(permissions, indent=2))
    
    def grant_project_access(
        self,
        user_id: str,
        project_name: str,
        permissions: Optional[List[str]] = None
    ):
        """Grant user access to a project
        
        Args:
            user_id: User ID
            project_name: Project name
            permissions: List of permissions (read, write, delete)
        """
        if permissions is None:
            permissions = ["read", "write"]
        
        with self._lock:
            perms = self._load_permissions()
            
            if user_id not in perms:
                perms[user_id] = {}
            
            perms[user_id][project_name] = permissions
            self._save_permissions(perms)
    
    def revoke_project_access(self, user_id: str, project_name: str):
        """Revoke user access to a project"""
        with self._lock:
            perms = self._load_permissions()
            
            if user_id in perms and project_name in perms[user_id]:
                del perms[user_id][project_name]
                self._save_permissions(perms)
    
    def get_user_projects(self, user_id: str) -> List[str]:
        """Get all projects a user has access to
        
        Args:
            user_id: User ID
            
        Returns:
            List of project names
        """
        perms = self._load_permissions()
        return list(perms.get(user_id, {}).keys())
    
    def has_permission(
        self,
        user_id: str,
        project_name: str,
        permission: str
    ) -> bool:
        """Check if user has permission for a project
        
        Args:
            user_id: User ID
            project_name: Project name
            permission: Permission to check (read, write, delete)
            
        Returns:
            True if user has permission
        """
        perms = self._load_permissions()
        
        if user_id not in perms or project_name not in perms[user_id]:
            return False
        
        return permission in perms[user_id][project_name]
    
    def get_project_permissions(
        self,
        user_id: str,
        project_name: str
    ) -> List[str]:
        """Get user's permissions for a project
        
        Args:
            user_id: User ID
            project_name: Project name
            
        Returns:
            List of permissions
        """
        perms = self._load_permissions()
        return perms.get(user_id, {}).get(project_name, [])


# ============================================================================
# Storage Bridge
# ============================================================================

class StorageBridge:
    """Bridges web app with CLI storage system"""
    
    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        config: Optional[ConfigModel] = None
    ):
        """Initialize storage bridge
        
        Args:
            db: Database manager instance
            config: Configuration model
        """
        self.db = db or get_db()
        self.config = config or get_config()
        self.storage = Storage(self.config)
        self.permissions = UserPermissions(self.db, device_state(self.config))
        self._lock = threading.Lock()
    
    # ========================================================================
    # Permission Helpers
    # ========================================================================
    
    def _check_permission(
        self,
        user_id: str,
        project_name: str,
        permission: str
    ):
        """Check permission and raise if denied
        
        Raises:
            PermissionError: If user doesn't have permission
        """
        if not self.permissions.has_permission(user_id, project_name, permission):
            raise PermissionError(
                f"User does not have '{permission}' permission for project '{project_name}'"
            )
    
    # ========================================================================
    # Project Operations
    # ========================================================================
    
    def create_project_for_user(
        self,
        user_id: str,
        project_name: str,
        description: Optional[str] = None,
        color: Optional[str] = None
    ) -> Project:
        """Create a new project for a user
        
        Args:
            user_id: User ID
            project_name: Project name
            description: Project description
            color: Project color
            
        Returns:
            Created Project object
        """
        # Create project
        project_name = validate_project_name(project_name)
        project = Project(
            name=project_name, display_name=project_name, description=description or "", color=color or "blue"
        )
        with self._lock, self.storage.transaction():
            if self.config.get_project_path(project_name).exists():
                raise ValueError(f"Project '{project_name}' already exists.")
            self.storage.save_project(project, [])
            self.permissions.grant_project_access(user_id, project_name, ["read", "write", "delete"])
        return project
    
    def get_user_projects(self, user_id: str) -> List[Project]:
        """Get all projects user has access to
        
        Args:
            user_id: User ID
            
        Returns:
            List of Project objects
        """
        project_names = self.permissions.get_user_projects(user_id)
        projects = []
        
        for project_name in project_names:
            project, _ = self.storage.load_project(project_name)
            if project:
                projects.append(project)
        
        return projects
    
    def get_project(
        self,
        user_id: str,
        project_name: str
    ) -> Optional[Project]:
        """Get a specific project
        
        Args:
            user_id: User ID
            project_name: Project name
            
        Returns:
            Project object or None
            
        Raises:
            PermissionError: If user doesn't have read permission
        """
        self._check_permission(user_id, project_name, "read")
        
        project, _ = self.storage.load_project(project_name)
        return project
    
    def update_project(
        self,
        user_id: str,
        project_name: str,
        description: Optional[str] = None,
        color: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> bool:
        """Update a project
        
        Args:
            user_id: User ID
            project_name: Project name
            description: New description
            color: New color
            
        Returns:
            True if updated successfully
            
        Raises:
            PermissionError: If user doesn't have write permission
        """
        self._check_permission(user_id, project_name, "write")
        
        with self._lock, self.storage.transaction():
            project, todos = self.storage.load_project(project_name)
            
            if not project:
                return False
            
            if display_name is not None:
                project.display_name = display_name
            if description is not None:
                project.description = description
            if color is not None:
                project.color = color
            
            return self.storage.save_project(project, todos)
    
    def delete_project(self, user_id: str, project_name: str, *, move_to: Optional[str] = None) -> bool:
        """Back up and remove a project, optionally keeping all tasks together in another project."""
        project_name = validate_project_name(project_name)
        self._check_permission(user_id, project_name, "delete")
        if move_to is not None:
            move_to = validate_project_name(move_to)
            if move_to.casefold() == project_name.casefold():
                raise ValueError("Choose a different project for the tasks.")
            self._check_permission(user_id, move_to, "write")
        with self._lock, self.storage.transaction():
            if not self.config.get_project_path(project_name).exists():
                return False
            _, tasks = self.storage.load_project(project_name)
            if tasks and move_to is None:
                raise ValueError("Move the tasks before deleting the project.")
            if move_to and tasks:
                target, destination = self.storage.load_project(move_to)
                for task in tasks:
                    task.project = move_to
                    task.modified = datetime.now(UTC)
                self.storage.save_project(target, [*destination, *tasks])
            if not self.storage.delete_project(project_name):
                raise ValueError("Project changed before removal.")
            self.permissions.revoke_project_access(user_id, project_name)
        return True

    # ========================================================================
    # Task Operations
    # ========================================================================
    
    def get_user_tasks(
        self,
        user_id: str,
        project_name: Optional[str] = None,
        status: Optional[TodoStatus] = None,
        priority: Optional[Priority] = None,
        tags: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> List[Todo]:
        """Get tasks for a user with optional filtering
        
        Args:
            user_id: User ID
            project_name: Filter by project
            status: Filter by status
            priority: Filter by priority
            tags: Filter by tags
            limit: Maximum number of tasks
            
        Returns:
            List of Todo objects
        """
        # Get accessible projects
        if project_name:
            # Check permission for specific project
            try:
                self._check_permission(user_id, project_name, "read")
                project_names = [project_name]
            except PermissionError:
                return []
        else:
            # Get all accessible projects
            project_names = self.permissions.get_user_projects(user_id)
        
        # Load tasks from all accessible projects
        all_tasks = []
        for pname in project_names:
            _, todos = self.storage.load_project(pname)
            all_tasks.extend(todos)
        
        # Apply filters
        filtered_tasks = all_tasks
        
        if status is not None:
            filtered_tasks = [t for t in filtered_tasks if t.status == status]
        
        if priority is not None:
            filtered_tasks = [t for t in filtered_tasks if t.priority == priority]
        
        if tags:
            filtered_tasks = [
                t for t in filtered_tasks
                if any(tag in t.tags for tag in tags)
            ]
        
        # Apply limit
        if limit:
            filtered_tasks = filtered_tasks[:limit]
        
        return filtered_tasks
    
    def get_task(
        self,
        user_id: str,
        task_id: int,
        project_name: Optional[str] = None
    ) -> Optional[Todo]:
        """Get a specific task
        
        Args:
            user_id: User ID
            task_id: Task ID
            project_name: Optional project hint
            
        Returns:
            Todo object or None
        """
        # If project specified, check that first
        if project_name:
            try:
                self._check_permission(user_id, project_name, "read")
                _, todos = self.storage.load_project(project_name)
                for todo in todos:
                    if todo.id == task_id:
                        return todo
            except PermissionError:
                pass
        
        # Otherwise search all accessible projects
        tasks = self.get_user_tasks(user_id)
        for task in tasks:
            if task.id == task_id:
                return task
        
        return None
    
    def create_task(
        self,
        user_id: str,
        project_name: str,
        text: str,
        **kwargs
    ) -> Todo:
        """Create a new task
        
        Args:
            user_id: User ID
            project_name: Project name
            text: Task text
            **kwargs: Additional task attributes
            
        Returns:
            Created Todo object
            
        Raises:
            PermissionError: If user doesn't have write permission
        """
        self._check_permission(user_id, project_name, "write")
        
        with self._lock, self.storage.transaction():
            # Load project
            project, todos = self.storage.load_project(project_name)
            
            if not project:
                raise ValueError(f"Project '{project_name}' not found")
            
            # Get next ID
            next_id = self.storage.get_next_todo_id(project_name)
            
            schedule = {key: kwargs.pop(key) for key in SCHEDULE_FIELDS if key in kwargs}
            todo = Todo(
                id=next_id,
                text=validate_task_text(text),
                project=project_name,
                **kwargs
            )
            
            update_schedule(todo, schedule)
            todos.append(todo)
            
            # Save
            self.storage.save_project(project, todos)
            
            return todo
    
    def update_task(
        self,
        user_id: str,
        task_id: int,
        project_name: Optional[str] = None,
        **updates
    ) -> Optional[Todo]:
        """Update a task
        
        Args:
            user_id: User ID
            task_id: Task ID
            project_name: Optional project hint
            **updates: Fields to update
            
        Returns:
            Updated Todo object or None
            
        Raises:
            PermissionError: If user doesn't have write permission
        """
        # Find task and its project
        task = self.get_task(user_id, task_id, project_name)
        if not task:
            return None
        
        task_project = task.project
        self._check_permission(user_id, task_project, "write")
        
        with self._lock, self.storage.transaction():
            # Load project
            project, todos = self.storage.load_project(task_project)
            
            # Find and update task
            for i, todo in enumerate(todos):
                if todo.id == task_id and todo != task:
                    raise ValueError("The task changed. Reload before saving.")
                if todo.id == task_id:
                    before = Todo.from_dict(todo.to_dict())
                    if "text" in updates:
                        updates["text"] = validate_task_text(updates["text"])
                    if "completed" in updates:
                        if updates["completed"]:
                            todo.complete()
                        else:
                            todo.reopen()
                    update_schedule(todo, updates)
                    for key, value in updates.items():
                        if key not in SCHEDULE_FIELDS | {"id", "project", "created", "completed"} and hasattr(todo, key):
                            setattr(todo, key, value)
                    todo.modified = datetime.now(UTC)
                    todos[i] = todo
                    if todo.completed and todo.recurrence and not before.completed:
                        from ..application.repetition import save_changes
                        from ..services.operation_history import OperationRecord

                        save_changes(self.storage, {project.name: (project, todos)}, [
                            OperationRecord.create("edit", todo_id=task_id, before=before, after=todo)
                        ])
                    else:
                        self.storage.save_project(project, todos)
                    return todo
        
        return None
    
    def delete_task(
        self,
        user_id: str,
        task_id: int,
        project_name: Optional[str] = None
    ) -> bool:
        """Delete a task
        
        Args:
            user_id: User ID
            task_id: Task ID
            project_name: Optional project hint
            
        Returns:
            True if deleted successfully
            
        Raises:
            PermissionError: If user doesn't have write permission
        """
        # Find task and its project
        task = self.get_task(user_id, task_id, project_name)
        if not task:
            return False
        
        task_project = task.project
        self._check_permission(user_id, task_project, "write")
        
        with self._lock:
            return self.storage.delete_todo(task_id, task_project)

    def toggle_task_completion(
        self,
        user_id: str,
        task_id: int,
        project_name: Optional[str] = None
    ) -> Optional[Todo]:
        """Toggle task completion status
        
        Args:
            user_id: User ID
            task_id: Task ID
            project_name: Optional project hint
            
        Returns:
            Updated Todo object or None
        """
        task = self.get_task(user_id, task_id, project_name)
        if not task:
            return None
        
        new_status = (
            TodoStatus.COMPLETED
            if task.status != TodoStatus.COMPLETED
            else TodoStatus.PENDING
        )
        
        return self.update_task(
            user_id,
            task_id,
            project_name,
            status=new_status,
            completed=(new_status == TodoStatus.COMPLETED),
            completed_date=datetime.now(UTC) if new_status == TodoStatus.COMPLETED else None
        )


# ============================================================================
# Singleton Instance
# ============================================================================

_storage_bridge: Optional[StorageBridge] = None


def get_storage_bridge() -> StorageBridge:
    """Get singleton storage bridge instance
    
    Returns:
        StorageBridge: Storage bridge instance
    """
    global _storage_bridge
    if (_storage_bridge is None or _storage_bridge.db is not get_db()
            or _storage_bridge.config is not get_config()):
        _storage_bridge = StorageBridge()
    return _storage_bridge


def reset_storage_bridge():
    """Reset storage bridge (useful for testing)"""
    global _storage_bridge
    _storage_bridge = None
