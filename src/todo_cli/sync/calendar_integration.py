"""Calendar Integration system for Todo CLI.

File-based calendars and macOS Calendar share a single reconciliation path.
"""

import json
import os
import sys
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..access import device_state
from ..config import get_config
from ..safe_files import PROJECT_BYTES, read_regular, require_regular
from ..core.errors import StorageError
from ..domain import Todo
from ..storage import Storage, write_text_atomic


class CalendarType(Enum):
    """Supported calendar types"""

    ICAL = "ical"
    GOOGLE_CALENDAR = "google_calendar"
    OUTLOOK = "outlook"
    APPLE_CALENDAR = "apple_calendar"
    LOCAL_FILE = "local_file"


class SyncDirection(Enum):
    """Sync directions"""

    IMPORT_ONLY = "import_only"  # Calendar → Todo CLI
    EXPORT_ONLY = "export_only"  # Todo CLI → Calendar
    BIDIRECTIONAL = "bidirectional"  # Two-way sync


class ConflictResolution(Enum):
    """Conflict resolution strategies"""

    TODO_WINS = "todo_wins"  # Todo CLI changes take precedence
    CALENDAR_WINS = "calendar_wins"  # Calendar changes take precedence
    MANUAL = "manual"  # User decides manually
    NEWEST_WINS = "newest_wins"  # Most recently modified wins


@dataclass
class CalendarEvent:
    """Calendar event representation"""

    uid: str
    title: str
    description: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    all_day: bool = False
    location: str = ""

    # Todo CLI specific fields
    todo_id: Optional[int] = None
    project: Optional[str] = None
    priority: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    # Metadata
    created: datetime = field(default_factory=datetime.now)
    modified: datetime = field(default_factory=datetime.now)
    calendar_source: Optional[str] = None

    def to_ical_event(self) -> str:
        """Convert to iCal event format"""
        lines = [
            "BEGIN:VEVENT",
            f"UID:{self.uid}",
            f"DTSTART:{self._format_datetime(self.start_time) if self.start_time else ''}",
            f"DTEND:{self._format_datetime(self.end_time) if self.end_time else ''}",
            f"SUMMARY:{self.title}",
            f"DESCRIPTION:{self.description}",
            f"DTSTAMP:{self._format_datetime(self.created)}",
            f"LAST-MODIFIED:{self._format_datetime(self.modified)}",
        ]

        if self.location:
            lines.append(f"LOCATION:{self.location}")

        if self.todo_id:
            lines.append(f"X-TODO-ID:{self.todo_id}")

        if self.project:
            lines.append(f"X-TODO-PROJECT:{self.project}")

        if self.priority:
            lines.append(f"X-TODO-PRIORITY:{self.priority}")

        if self.tags:
            lines.append(f"X-TODO-TAGS:{','.join(self.tags)}")

        lines.append("END:VEVENT")
        return "\n".join(lines)

    def _format_datetime(self, dt: datetime) -> str:
        """Format datetime for iCal"""
        if dt.tzinfo:
            return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        else:
            return dt.strftime("%Y%m%dT%H%M%S")

    @classmethod
    def from_todo(cls, todo: Todo) -> "CalendarEvent":
        """Create calendar event from todo"""
        # Generate unique UID based on todo ID and content
        uid_source = f"todo-{todo.id}-{todo.created.isoformat()}"
        uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uid_source))

        # Determine event time
        start_time = todo.due_date
        end_time = None

        if start_time and todo.time_estimate:
            end_time = start_time + timedelta(minutes=todo.time_estimate)
        elif start_time:
            # Default 1-hour duration for tasks without time estimates
            end_time = start_time + timedelta(hours=1)

        # Create description with todo details
        description_parts = []
        if todo.description:
            description_parts.append(todo.description)

        if todo.assignees:
            description_parts.append(f"Assigned to: {', '.join(todo.assignees)}")

        if todo.waiting_for:
            description_parts.append(f"Waiting for: {', '.join(todo.waiting_for)}")

        if todo.url:
            description_parts.append(f"URL: {todo.url}")

        description = "\n".join(description_parts)

        return cls(
            uid=uid,
            title=todo.text,
            description=description,
            start_time=start_time,
            end_time=end_time,
            todo_id=todo.id,
            project=todo.project,
            priority=todo.priority.value if todo.priority else None,
            tags=list(todo.tags) if todo.tags else [],
            created=todo.created,
            modified=todo.modified,
        )

    def to_todo_updates(self) -> Dict[str, Any]:
        """Get todo field updates from calendar event"""
        updates: dict[str, Any] = {}

        if self.title and self.title != "":
            updates["text"] = self.title

        if self.description:
            updates["description"] = self.description

        if self.start_time:
            updates["due_date"] = self.start_time

        if self.location:
            updates["location"] = self.location

        # Calculate time estimate from duration
        if self.start_time and self.end_time:
            duration = self.end_time - self.start_time
            updates["time_estimate"] = int(duration.total_seconds() / 60)

        return updates


@dataclass
class CalendarConfig:
    """Calendar configuration"""

    name: str
    calendar_type: CalendarType
    sync_direction: SyncDirection
    conflict_resolution: ConflictResolution

    # Calendar-specific settings
    file_path: Optional[str] = None  # For file-based calendars
    calendar_id: Optional[str] = None  # For API-based calendars
    auth_token: Optional[str] = None  # For authenticated calendars

    # Sync settings
    enabled: bool = True
    sync_completed_tasks: bool = False
    auto_sync_interval: int = 300  # seconds (5 minutes)

    # Filtering
    sync_projects: List[str] = field(default_factory=list)  # Empty = all projects
    sync_tags: List[str] = field(default_factory=list)  # Empty = all tags

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "calendar_type": self.calendar_type.value,
            "sync_direction": self.sync_direction.value,
            "conflict_resolution": self.conflict_resolution.value,
            "file_path": self.file_path,
            "calendar_id": self.calendar_id,
            "auth_token": self.auth_token,
            "enabled": self.enabled,
            "sync_completed_tasks": self.sync_completed_tasks,
            "auto_sync_interval": self.auto_sync_interval,
            "sync_projects": self.sync_projects,
            "sync_tags": self.sync_tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CalendarConfig":
        """Create from dictionary"""
        return cls(
            name=data["name"],
            calendar_type=CalendarType(data["calendar_type"]),
            sync_direction=SyncDirection(data["sync_direction"]),
            conflict_resolution=ConflictResolution(data["conflict_resolution"]),
            file_path=data.get("file_path"),
            calendar_id=data.get("calendar_id"),
            auth_token=data.get("auth_token"),
            enabled=data.get("enabled", True),
            sync_completed_tasks=data.get("sync_completed_tasks", False),
            auto_sync_interval=data.get("auto_sync_interval", 300),
            sync_projects=data.get("sync_projects", []),
            sync_tags=data.get("sync_tags", []),
        )


class CalendarAdapter:
    """Base class for calendar adapters"""

    def __init__(self, config: CalendarConfig):
        self.config = config

    def read_events(self) -> List[CalendarEvent]:
        """Read events from calendar"""
        raise NotImplementedError

    def write_events(self, events: List[CalendarEvent]) -> bool:
        """Write events to calendar"""
        raise NotImplementedError

    def delete_event(self, event_uid: str) -> bool:
        """Delete event from calendar"""
        raise NotImplementedError

    def is_available(self) -> bool:
        """Check if calendar is available"""
        raise NotImplementedError


class ICalAdapter(CalendarAdapter):
    """iCal file format adapter"""

    def read_events(self) -> List[CalendarEvent]:
        """Read events from iCal file"""
        if not self.config.file_path or not os.path.exists(self.config.file_path):
            return []

        try:
            with open(self.config.file_path, "r", encoding="utf-8") as f:
                content = f.read()

            return self._parse_ical_content(content)
        except Exception as e:
            print(f"Error reading iCal file: {e}")
            return []

    def write_events(self, events: List[CalendarEvent]) -> bool:
        """Write events to iCal file"""
        if not self.config.file_path:
            return False

        try:
            # Create iCal content
            lines = [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//Todo CLI//Calendar Integration//EN",
                "CALSCALE:GREGORIAN",
                "METHOD:PUBLISH",
                "",
            ]

            for event in events:
                lines.append(event.to_ical_event())
                lines.append("")

            lines.append("END:VCALENDAR")

            # Write to file
            os.makedirs(os.path.dirname(self.config.file_path), exist_ok=True)
            with open(self.config.file_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))

            return True
        except Exception as e:
            print(f"Error writing iCal file: {e}")
            return False

    def delete_event(self, event_uid: str) -> bool:
        """Delete event from iCal file"""
        events = self.read_events()
        filtered_events = [e for e in events if e.uid != event_uid]

        if len(filtered_events) != len(events):
            return self.write_events(filtered_events)

        return True  # Event didn't exist, so "deletion" successful

    def is_available(self) -> bool:
        """Check if iCal file is accessible"""
        if not self.config.file_path:
            return False

        # Check if file exists or if parent directory is writable
        if os.path.exists(self.config.file_path):
            return os.access(self.config.file_path, os.R_OK | os.W_OK)
        else:
            parent_dir = os.path.dirname(self.config.file_path)
            return os.path.exists(parent_dir) and os.access(parent_dir, os.W_OK)

    def _parse_ical_content(self, content: str) -> List[CalendarEvent]:
        """Parse iCal content into events"""
        events = []
        lines = content.strip().split("\n")
        current_event: dict[str, str] | None = None

        for line in lines:
            line = line.strip()

            if line == "BEGIN:VEVENT":
                current_event = {}
            elif line == "END:VEVENT":
                if current_event:
                    event = self._parse_event_dict(current_event)
                    if event:
                        events.append(event)
                current_event = None
            elif current_event is not None and ":" in line:
                key, value = line.split(":", 1)
                current_event[key] = value

        return events

    def _parse_event_dict(self, event_dict: Dict[str, str]) -> Optional[CalendarEvent]:
        """Parse event dictionary into CalendarEvent"""
        try:
            uid = event_dict.get("UID", str(uuid.uuid4()))
            title = event_dict.get("SUMMARY", "Untitled Event")
            description = event_dict.get("DESCRIPTION", "")

            # Parse dates
            start_time = self._parse_ical_datetime(event_dict.get("DTSTART"))
            end_time = self._parse_ical_datetime(event_dict.get("DTEND"))
            created = self._parse_ical_datetime(event_dict.get("DTSTAMP")) or datetime.now()
            modified = self._parse_ical_datetime(event_dict.get("LAST-MODIFIED")) or datetime.now()

            # Parse Todo CLI specific fields
            todo_id = None
            if "X-TODO-ID" in event_dict:
                try:
                    todo_id = int(event_dict["X-TODO-ID"])
                except ValueError:
                    pass

            project = event_dict.get("X-TODO-PROJECT")
            priority = event_dict.get("X-TODO-PRIORITY")
            tags = []
            if "X-TODO-TAGS" in event_dict:
                tags = event_dict["X-TODO-TAGS"].split(",")

            return CalendarEvent(
                uid=uid,
                title=title,
                description=description,
                start_time=start_time,
                end_time=end_time,
                location=event_dict.get("LOCATION", ""),
                todo_id=todo_id,
                project=project,
                priority=priority,
                tags=tags,
                created=created,
                modified=modified,
                calendar_source=self.config.name,
            )
        except Exception as e:
            print(f"Error parsing event: {e}")
            return None

    def _parse_ical_datetime(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse iCal datetime string"""
        if not date_str:
            return None

        try:
            # Handle different iCal datetime formats
            if date_str.endswith("Z"):
                # UTC time
                return datetime.strptime(date_str, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            elif "T" in date_str:
                # Local time
                return datetime.strptime(date_str, "%Y%m%dT%H%M%S")
            else:
                # Date only
                return datetime.strptime(date_str, "%Y%m%d")
        except ValueError:
            return None


class AppleCalendarAdapter(CalendarAdapter):
    """Native Calendar transport. Status and registration never launch Calendar."""

    def is_available(self) -> bool:
        return sys.platform == "darwin" and Path("/usr/bin/osascript").is_file()

    def exchange(self, command, changes=None):
        from .apple_calendar import exchange

        if not self.is_available():
            raise ValueError("Apple Calendar requires macOS. Use an .ics file on this platform.")
        return exchange(self.config.name, command, changes)

    def read_events(self):
        from .apple_calendar import as_calendar_event

        return [as_calendar_event(row) for row in self.exchange("read")]

    def write_events(self, events):
        from .apple_calendar import native_row

        rows = [native_row(event, None) for event in events]
        return len(self.exchange("write", rows)) == len(rows)

    def delete_event(self, event_uid: str) -> bool:
        # The native bridge deliberately has no deletion operation.
        return False


class CalendarSync:
    """Main calendar synchronization manager"""

    def __init__(self):
        self.config = get_config()
        self.calendars: Dict[str, CalendarAdapter] = {}
        self.sync_history_file = device_state(self.config) / "calendar_sync_history.json"
        self.sync_history = self._load_sync_history()

        try:
            for data in self.sync_history.get("calendars", []):
                config = CalendarConfig.from_dict(data)
                self.calendars[config.name] = self._adapter(config)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise StorageError(f"Cannot read calendar settings: {exc}") from exc

    @staticmethod
    def _adapter(config):
        if config.calendar_type in {CalendarType.ICAL, CalendarType.LOCAL_FILE}:
            return ICalAdapter(config)
        if config.calendar_type == CalendarType.APPLE_CALENDAR:
            return AppleCalendarAdapter(config)
        raise ValueError("Unsupported calendar type. Choose ical or local_file for an .ics file.")

    def _load_sync_history(self):
        path = self.sync_history_file
        if path.exists():
            try:
                history = json.loads(read_regular(path, PROJECT_BYTES)[0])
                if not isinstance(history["last_sync"], dict) or not isinstance(history["event_mappings"], dict):
                    raise ValueError("Invalid calendar history.")
                return history
            except (ValueError, KeyError, TypeError) as exc:
                raise StorageError(f"Cannot read {path}: {exc}") from exc
        return {"last_sync": {}, "event_mappings": {}}

    def _save_sync_history(self):
        configs = []
        for adapter in self.calendars.values():
            item = adapter.config.to_dict()
            item.pop("auth_token", None)
            configs.append(item)
        self.sync_history["calendars"] = configs
        write_text_atomic(self.sync_history_file, json.dumps(self.sync_history, indent=2))

    def add_calendar(self, config: CalendarConfig) -> bool:
        if not config.name.strip() or config.name in self.calendars:
            return False
        adapter = self._adapter(config)
        if isinstance(adapter, ICalAdapter):
            if not config.file_path:
                raise ValueError("Specify --path with an .ics file.")
            path = Path(config.file_path).expanduser().absolute()
            if path.suffix.lower() != ".ics" or path.is_symlink() or path.is_dir():
                raise ValueError("Choose a regular .ics file.")
            require_regular(path, missing=True)
            config.file_path = str(path)
        if not adapter.is_available():
            return False
        self.calendars[config.name] = adapter
        self._save_sync_history()
        return True

    def remove_calendar(self, name: str) -> bool:
        if not self.calendars.pop(name, None):
            return False
        self.sync_history["last_sync"].pop(name, None)
        self.sync_history["event_mappings"].pop(name, None)
        self._save_sync_history()
        return True

    def sync_calendar(
        self, calendar_name: str, todos: List[Todo], *, resolution: Optional[ConflictResolution] = None
    ) -> Tuple[int, int, List[str]]:
        """Sync todos with specified calendar

        Returns: (exported_count, imported_count, errors)
        """
        if calendar_name not in self.calendars:
            return 0, 0, [f"Calendar '{calendar_name}' not found"]

        adapter = self.calendars[calendar_name]
        config = adapter.config
        if not config.enabled:
            return 0, 0, ["This calendar is disabled."]
        if resolution is not None:
            if config.sync_direction != SyncDirection.BIDIRECTIONAL:
                return 0, 0, ["--prefer requires a bidirectional calendar."]
            config = replace(config, conflict_resolution=resolution)
            adapter = self._adapter(config)
        try:
            if isinstance(adapter, AppleCalendarAdapter):
                from .apple_calendar import sync_apple

                sync = sync_apple
                source: CalendarConfig | AppleCalendarAdapter = adapter
            else:
                from .file_calendar import sync_file

                sync = sync_file
                source = config
            storage = Storage(self.config)
            with storage.transaction():
                self.sync_history = self._load_sync_history()
                state = self.sync_history["event_mappings"].setdefault(calendar_name, {})
                exported, imported = sync(
                    storage, source, state, lambda rows: self._filter_todos_for_export(rows, config)
                )
                self.sync_history["last_sync"][calendar_name] = datetime.now(timezone.utc).isoformat()
                self._save_sync_history()
            return exported, imported, []
        except Exception as exc:
            return 0, 0, [f"Sync error: {exc}"]

    def _filter_todos_for_export(self, todos: List[Todo], config: CalendarConfig) -> List[Todo]:
        """Filter todos based on calendar config"""
        filtered = todos

        # Filter by completion status
        if not config.sync_completed_tasks:
            filtered = [t for t in filtered if t.is_open()]

        # Filter by projects
        if config.sync_projects:
            filtered = [t for t in filtered if t.project in config.sync_projects]

        # Filter by tags
        if config.sync_tags:
            filtered = [t for t in filtered if any(tag in config.sync_tags for tag in (t.tags or []))]

        return filtered

    def get_calendar_status(self, calendar_name: str) -> Dict[str, Any]:
        """Get status of a calendar"""
        if calendar_name not in self.calendars:
            return {"available": False, "error": "Calendar not found"}

        adapter = self.calendars[calendar_name]
        last_sync = self.sync_history["last_sync"].get(calendar_name)

        return {
            "available": adapter.is_available(),
            "type": adapter.config.calendar_type.value,
            "sync_direction": adapter.config.sync_direction.value,
            "enabled": adapter.config.enabled,
            "last_sync": last_sync,
        }

    def list_calendars(self) -> List[Dict[str, Any]]:
        """List all configured calendars"""
        return [{"name": name, **self.get_calendar_status(name)} for name in self.calendars.keys()]
