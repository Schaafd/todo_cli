"""Enhanced Todo data model for the Todo CLI application."""

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from ..core.errors import ValidationError
from ..utils.datetime import ensure_aware, now_utc, to_iso_string


class Priority(Enum):
    """Task priority levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TodoStatus(Enum):
    """Task status states."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


@dataclass
class Todo:
    """Enhanced Todo model with comprehensive task management features."""

    # Core identification
    id: int
    text: str
    description: str = ""  # Extended description/notes

    # Status and completion
    status: TodoStatus = TodoStatus.PENDING
    completed: bool = False
    completed_date: Optional[datetime] = None
    completed_by: Optional[str] = None

    # Organization
    project: str = "inbox"
    tags: List[str] = field(default_factory=list)
    context: List[str] = field(default_factory=list)  # @contexts like @home, @work, @phone

    # Scheduling
    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    scheduled_date: Optional[datetime] = None  # When to work on it
    defer_until: Optional[datetime] = None  # Hide until this date

    # Priority and effort
    priority: Priority = Priority.MEDIUM
    effort: str = ""  # "2d", "4h", "large", "small", etc.
    energy_level: str = "medium"  # high, medium, low (mental energy required)

    # People and collaboration
    assignees: List[str] = field(default_factory=list)
    stakeholders: List[str] = field(default_factory=list)
    created_by: str = ""
    delegated_to: Optional[str] = None
    waiting_for: List[str] = field(default_factory=list)  # People/things you're waiting on

    # Metadata
    created: datetime = field(default_factory=now_utc)
    modified: datetime = field(default_factory=now_utc)
    pinned: bool = False
    archived: bool = False

    # Recurrence and templates
    recurrence: Optional[str] = None  # "daily", "weekly:friday", etc.
    parent_recurring_id: int | str | None = None  # Links to recurring template
    recurring_template: bool = False  # True if this is a template, not an instance
    next_due: Optional[datetime] = None  # For recurring tasks
    recurrence_count: int = 0  # How many times this has recurred

    # Dependencies and relationships
    depends_on: List[int] = field(default_factory=list)  # Other todo IDs
    blocks: List[int] = field(default_factory=list)  # Todo IDs this blocks
    parent_id: Optional[int] = None  # For subtasks
    children: List[int] = field(default_factory=list)  # Subtask IDs

    # Progress and tracking
    progress: float = 0.0  # 0.0 to 1.0 (percentage complete)
    time_spent: int = 0  # Minutes spent on this task
    time_estimate: Optional[int] = None  # Estimated minutes

    # Location and resources
    location: Optional[str] = None  # Where this needs to be done
    url: Optional[str] = None  # Related URL/link
    files: List[str] = field(default_factory=list)  # Related file paths

    # Custom fields and metadata
    custom_fields: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)  # Additional notes/comments

    def __post_init__(self):
        """Post-initialization validation and setup."""
        # Ensure all datetime fields are timezone-aware
        self.created = ensure_aware(self.created)
        self.modified = ensure_aware(self.modified)
        self.start_date = ensure_aware(self.start_date)
        self.due_date = ensure_aware(self.due_date)
        self.scheduled_date = ensure_aware(self.scheduled_date)
        self.defer_until = ensure_aware(self.defer_until)
        self.completed_date = ensure_aware(self.completed_date)
        self.next_due = ensure_aware(self.next_due)

        if self.completed and not self.completed_date:
            self.completed_date = now_utc()

        if self.status == TodoStatus.COMPLETED:
            self.completed = True

        self._normalize_state()

    def _normalize_state(self):
        """Normalize and enforce cross-field state invariants."""
        # Keep progress in valid bounds
        self.progress = max(0.0, min(1.0, float(self.progress)))

        # Completed status and completed flag must remain consistent
        if self.status == TodoStatus.COMPLETED:
            self.completed = True
        elif self.completed and self.status != TodoStatus.COMPLETED:
            self.status = TodoStatus.COMPLETED

        # Promote fully complete progress to completed state
        if self.progress >= 1.0 and not self.completed:
            self.completed = True
            self.status = TodoStatus.COMPLETED

        # Ensure completed tasks always have completion date and full progress
        if self.completed:
            if self.completed_date is None:
                self.completed_date = now_utc()
            self.progress = 1.0

        # If status is not completed, avoid stale completion metadata
        if self.status != TodoStatus.COMPLETED and not self.completed:
            self.completed_date = None
            self.completed_by = None

    def complete(self, completed_by: Optional[str] = None):
        """Mark the task as completed."""
        if self.completed:
            return
        self.completed = True
        self.status = TodoStatus.COMPLETED
        self.completed_date = now_utc()
        self.completed_by = completed_by
        self.modified = now_utc()
        self.progress = 1.0

    def reopen(self):
        """Reopen a completed task."""
        self.completed = False
        self.status = TodoStatus.PENDING
        self.completed_date = None
        self.completed_by = None
        self.modified = now_utc()
        if self.progress >= 1.0:
            self.progress = 0.0

    def start(self):
        """Mark the task as in progress."""
        if self.completed:
            self.reopen()
        self.status = TodoStatus.IN_PROGRESS
        if not self.start_date:
            self.start_date = now_utc()
        self.modified = now_utc()

    def set_blocked(self, blocked: bool) -> bool:
        """Change only the manual status. Never complete linked work or reopen closed tasks."""
        if not self.is_open():
            raise ValidationError("Choose an open task to change its blocked status.")
        if (self.status == TodoStatus.BLOCKED) == blocked:
            return False
        self.status = TodoStatus.BLOCKED if blocked else TodoStatus.PENDING
        self.modified = now_utc()
        return True

    def block(self, reason: Optional[str] = None):
        """Mark the task as blocked."""
        if self.completed:
            self.reopen()
        self.status = TodoStatus.BLOCKED
        self.modified = now_utc()
        if reason:
            self.notes.append(f"Blocked: {reason}")

    def cancel(self, reason: Optional[str] = None):
        """Cancel the task."""
        if self.completed:
            self.reopen()
        self.status = TodoStatus.CANCELLED
        self.modified = now_utc()
        if reason:
            self.notes.append(f"Cancelled: {reason}")

    def pin(self):
        """Pin the task to the top."""
        self.pinned = True
        self.modified = now_utc()

    def unpin(self):
        """Unpin the task."""
        self.pinned = False
        self.modified = now_utc()

    def add_time(self, minutes: int):
        """Add time spent on the task."""
        self.time_spent += minutes
        self.modified = now_utc()

    def update_progress(self, progress: float):
        """Update task progress (0.0 to 1.0)."""
        self.progress = max(0.0, min(1.0, progress))
        self.modified = now_utc()

        # Auto-complete if progress reaches 100%
        if self.progress >= 1.0 and not self.completed:
            self.complete()

    def is_overdue(self) -> bool:
        """Check if the task is overdue."""
        return self.is_open() and self.due_date is not None and self.due_date.date() < date.today()

    def is_open(self) -> bool:
        """Include blocked work, but exclude cancelled, closed and archived items."""
        return not self.completed and not self.archived and self.status != TodoStatus.CANCELLED

    def is_deferred(self) -> bool:
        """Check if the task is currently deferred."""
        if self.defer_until and not self.completed:
            return now_utc() < self.defer_until
        return False

    def is_active(self) -> bool:
        """Check if the task is active (not completed, cancelled, or deferred)."""
        return self.is_open() and self.status != TodoStatus.BLOCKED and not self.is_deferred()

    @property
    def is_completed(self) -> bool:
        """Alias for completed field for backward compatibility."""
        return self.completed

    # Defensive fallback: gracefully handle legacy attribute lookups
    def __getattr__(self, name: str):
        if name == "is_completed":
            # Some legacy code may access todo.is_completed (attr or method)
            return self.completed
        raise AttributeError(f"{self.__class__.__name__} object has no attribute '{name}'")

    def validate_datetimes(self, strict_mode: bool = False) -> Dict[str, Any]:
        """Validate all datetime fields are timezone-aware."""
        from ..utils.validation import validate_todo_datetimes

        return validate_todo_datetimes(self, strict_mode=strict_mode)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the Todo to a dictionary with timezone-aware ISO strings."""
        return {
            "id": self.id,
            "text": self.text,
            "description": self.description,
            "status": self.status.value,
            "completed": self.completed,
            "completed_date": to_iso_string(self.completed_date),
            "completed_by": self.completed_by,
            "project": self.project,
            "tags": self.tags.copy(),
            "context": self.context.copy(),
            "start_date": to_iso_string(self.start_date),
            "due_date": to_iso_string(self.due_date),
            "scheduled_date": to_iso_string(self.scheduled_date),
            "defer_until": to_iso_string(self.defer_until),
            "priority": self.priority.value,
            "effort": self.effort,
            "energy_level": self.energy_level,
            "assignees": self.assignees.copy(),
            "stakeholders": self.stakeholders.copy(),
            "created_by": self.created_by,
            "delegated_to": self.delegated_to,
            "waiting_for": self.waiting_for.copy(),
            "created": to_iso_string(self.created),
            "modified": to_iso_string(self.modified),
            "pinned": self.pinned,
            "archived": self.archived,
            "recurrence": self.recurrence,
            "parent_recurring_id": self.parent_recurring_id,
            "recurring_template": self.recurring_template,
            "next_due": to_iso_string(self.next_due),
            "recurrence_count": self.recurrence_count,
            "depends_on": self.depends_on.copy(),
            "blocks": self.blocks.copy(),
            "parent_id": self.parent_id,
            "children": self.children.copy(),
            "progress": self.progress,
            "time_spent": self.time_spent,
            "time_estimate": self.time_estimate,
            "location": self.location,
            "url": self.url,
            "files": self.files.copy(),
            "custom_fields": deepcopy(self.custom_fields),
            "notes": self.notes.copy(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Todo":
        """Create a Todo from a dictionary."""

        # Helper function to parse datetime strings with timezone awareness
        def parse_datetime(date_str: Optional[str]) -> Optional[datetime]:
            if date_str:
                try:
                    parsed = datetime.fromisoformat(date_str)
                    return ensure_aware(parsed)
                except ValueError:
                    return None
            return None

        return cls(
            id=data.get("id", 0),
            text=data.get("text", ""),
            description=data.get("description", ""),
            status=TodoStatus(data.get("status", "pending")),
            completed=data.get("completed", False),
            completed_date=parse_datetime(data.get("completed_date")),
            completed_by=data.get("completed_by"),
            project=data.get("project", "inbox"),
            tags=data.get("tags", []),
            context=data.get("context", []),
            start_date=parse_datetime(data.get("start_date")),
            due_date=parse_datetime(data.get("due_date")),
            scheduled_date=parse_datetime(data.get("scheduled_date")),
            defer_until=parse_datetime(data.get("defer_until")),
            priority=Priority(data.get("priority", "medium")),
            effort=data.get("effort", ""),
            energy_level=data.get("energy_level", "medium"),
            assignees=data.get("assignees", []),
            stakeholders=data.get("stakeholders", []),
            created_by=data.get("created_by", ""),
            delegated_to=data.get("delegated_to"),
            waiting_for=data.get("waiting_for", []),
            created=parse_datetime(data.get("created")) or now_utc(),
            modified=parse_datetime(data.get("modified")) or now_utc(),
            pinned=data.get("pinned", False),
            archived=data.get("archived", False),
            recurrence=data.get("recurrence"),
            parent_recurring_id=data.get("parent_recurring_id"),
            recurring_template=data.get("recurring_template", False),
            next_due=parse_datetime(data.get("next_due")),
            recurrence_count=data.get("recurrence_count", 0),
            depends_on=data.get("depends_on", []),
            blocks=data.get("blocks", []),
            parent_id=data.get("parent_id"),
            children=data.get("children", []),
            progress=data.get("progress", 0.0),
            time_spent=data.get("time_spent", 0),
            time_estimate=data.get("time_estimate"),
            location=data.get("location"),
            url=data.get("url"),
            files=data.get("files", []),
            custom_fields=data.get("custom_fields", {}),
            notes=data.get("notes", []),
        )
