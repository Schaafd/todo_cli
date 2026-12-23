"""Apple Reminders adapter for app synchronization.

This module provides integration with Apple Reminders app for bidirectional
synchronization of todo items, lists, due dates, and completion status.

Uses AppleScript for macOS system integration.
"""

import subprocess
import logging
import json
from datetime import datetime, timezone, timedelta
from inspect import isawaitable
from typing import Dict, List, Optional, Any, Union
from urllib.parse import quote

from ..app_sync_adapter import SyncAdapter, AuthenticationError, NetworkError, ValidationError
from ..app_sync_models import (
    AppSyncProvider,
    AppSyncConfig,
    ExternalTodoItem,
    SyncDirection
)
from ...domain import Todo, Priority, TodoStatus
from ...domain.schedule import PRESETS, alarm_instant, alarm_lead, local_instant, read_schedule, set_schedule
from ...utils.datetime import ensure_aware, now_utc


class AppleRemindersExternalTodoItem(ExternalTodoItem):
    """Custom ExternalTodoItem for Apple Reminders with proper priority handling."""
    
    def to_todo(self, todo_id: Optional[int] = None) -> Todo:
        """Convert external item to Todo object with Apple Reminders priority mapping."""
        # Use the stored Priority enum value if available, otherwise fall back to generic mapping
        priority_enum_value = self.raw_data.get('priority_enum_value')
        if priority_enum_value:
            # Reconstruct Priority enum from stored value
            try:
                priority_enum = Priority(priority_enum_value)
            except ValueError:
                # Fallback to generic mapping if value is invalid
                priority_enum = self._map_priority_from_external()
        else:
            # Fallback to generic mapping if priority_enum_value not available
            priority_enum = self._map_priority_from_external()
        
        task = Todo(
            id=todo_id or 0,
            text=self.title,
            project=self.project or "default",
            tags=self.tags,
            due_date=self.due_date,
            priority=priority_enum,
            status=TodoStatus.COMPLETED if self.completed else TodoStatus.PENDING,
            completed_date=self.completed_at if self.completed else None,
            created=self.created_at or now_utc(),
            modified=self.updated_at or now_utc(),
            description=self.description or ""
        )
        set_schedule(task, self.raw_data.get("clock"), self.raw_data.get("lead"))
        return task


logger = logging.getLogger(__name__)


class AppleScriptError(Exception):
    """Exception raised when AppleScript execution fails."""
    pass


def _script_text(value: str) -> str:
    """Escape text before embedding it in an AppleScript string literal."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "\\r").replace("\n", "\\n")


_JSON_ROWS = """
use framework "Foundation"
use scripting additions
on encodeRows(rowsIn)
    set blob to current application's NSJSONSerialization's dataWithJSONObject:rowsIn options:0 |error|:(missing value)
    if blob is missing value then error "Unexpected Reminders response."
    return (current application's NSString's alloc()'s initWithData:blob encoding:(current application's NSUTF8StringEncoding)) as text
end encodeRows
on dateParts(stamp, includeClock)
    if stamp is missing value then return {}
    set partsList to {year of stamp, (month of stamp as integer), day of stamp}
    if includeClock then set partsList to partsList & {hours of stamp, minutes of stamp, seconds of stamp}
    return partsList
end dateParts
"""


def _rows(value: str, columns: int) -> list[list[Any]]:
    try:
        records = json.loads(value)
        if not isinstance(records, list) or not all(isinstance(r, list) and len(r) == columns for r in records):
            raise ValueError
        return records
    except (ValueError, RecursionError):
        raise AppleScriptError("Incomplete Reminders response. Try again before syncing.") from None


def _date(parts: Any, *, calendar_day: bool = False) -> Optional[datetime]:
    if parts == []:
        return None
    if (not isinstance(parts, list) or len(parts) not in ((3, 6) if calendar_day else (6,))
            or not all(type(n) is int for n in parts)):
        raise ValueError
    stamp = datetime(*parts)
    if calendar_day:
        return stamp.replace(hour=0, minute=0, second=0, tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def _date_commands(name: str, moment: datetime) -> list[str]:
    return [
        f"set {name} to current date", f"set day of {name} to 1", f"set time of {name} to 43200",
        f"set year of {name} to {moment.year}", f"set month of {name} to {moment.month}",
        f"set day of {name} to {moment.day}",
        f"set time of {name} to {moment.hour * 3600 + moment.minute * 60 + moment.second}",
    ]


def _clock_commands(due: Optional[datetime], clock: Optional[str], lead: Optional[int],
                    *, clear: bool = False) -> tuple[list[str], list[str]]:
    """Build dates from integer components without relying on the Mac's language."""
    if due is None:
        return [], ["due date:missing value", "remind me date:missing value"] if clear else []
    timed = clock is not None or due.time() != datetime.min.time()
    moment = due.replace(tzinfo=None, microsecond=0)
    if clock is not None:
        moment = datetime.combine(due.date(), datetime.strptime(clock, "%H:%M").time())
    if not timed:
        moment = moment.replace(hour=12)
    if lead is not None and (not timed or type(lead) is not int or lead not in PRESETS.values()):
        raise AppleScriptError("Choose a valid reminder offset.")
    try:
        instant = local_instant(moment)
        if instant.astimezone().replace(tzinfo=None) != moment:
            raise ValueError("Missing local time")
        alarm = alarm_instant(instant, lead).astimezone() if lead is not None else None
        # Reminders' AppleScript dictionary accepts calendar fields with no
        # way to distinguish the two occurrences of the same local minute.
        if alarm is not None and local_instant(alarm.replace(tzinfo=None)) != alarm:
            raise AppleScriptError("This alert falls in the second part of a repeated hour. "
                                   "Choose another alert or use the Task Zen app.")
    except (ValueError, OverflowError, OSError) as exc:
        raise AppleScriptError("Choose a valid local time for this date.") from exc
    commands = _date_commands("zenDue", moment)
    fields = ["due date:zenDue" if timed else "allday due date:zenDue"]
    if alarm is not None:
        # AppleScript date subtraction can count wall hours instead of elapsed
        # minutes across a clock change. Supply both sets of date components.
        commands.extend(_date_commands("zenAlarm", alarm))
        fields.append("remind me date:zenAlarm")
    elif clear:
        fields.append("remind me date:missing value")
    return commands, fields


def _select_list(name: str) -> str:
    if not name.strip():
        raise AppleScriptError("Choose a list.")
    return f'''set zenMatches to (every list whose name is "{_script_text(name)}")
    if (count of zenMatches) is not 1 then error "Choose one unique Reminders list."
    set zenList to item 1 of zenMatches'''


class AppleScriptInterface:
    """Use the system interpreter and a structured wire format for local Reminders."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def run_script(self, script: str) -> str:
        # Titles, notes and list names never go in process arguments or diagnostics.
        try:
            result = subprocess.run(
                ["/usr/bin/osascript", "-"], input=script, capture_output=True, text=True, timeout=60
            )
        except subprocess.TimeoutExpired:
            raise AppleScriptError("AppleScript timed out.") from None
        except (OSError, ValueError):
            raise AppleScriptError("Cannot run the system Reminders bridge.") from None
        if result.returncode:
            raise AppleScriptError("Reminders did not finish. Check access and the selected list.")
        return result.stdout.strip()

    def get_reminders_lists(self) -> List[Dict[str, Any]]:
        message = self.run_script(_JSON_ROWS + '''
        tell application "Reminders"
            set zenRows to {}
            repeat with lst in lists
                set end of zenRows to {name of lst, id of lst}
            end repeat
        end tell
        return my encodeRows(zenRows)
        ''')
        lists = []
        seen: set[str] = set()
        for name, key in _rows(message, 2):
            if not isinstance(name, str) or not isinstance(key, str) or not name.strip() or not key:
                raise AppleScriptError("Incomplete Reminders list information.")
            if name.casefold() in seen:
                raise AppleScriptError("Two Reminders lists have the same name. Use distinct names before syncing.")
            seen.add(name.casefold())
            lists.append({"id": key, "name": name})
        return lists

    def get_reminders_in_list(self, list_name: str) -> List[Dict[str, Any]]:
        script = _JSON_ROWS + f'''
        tell application "Reminders"
            {_select_list(list_name)}
            set zenRows to {{}}
            repeat with remItem in reminders of zenList
                set zenBody to body of remItem
                if zenBody is missing value then set zenBody to ""
                set zenDue to due date of remItem
                if zenDue is missing value then
                    set zenParts to my dateParts(allday due date of remItem, false)
                else
                    set zenParts to my dateParts(zenDue, true)
                end if
                set zenAlarm to my dateParts(remind me date of remItem, true)
                set zenCompleted to my dateParts(completion date of remItem, true)
                set zenCreated to my dateParts(creation date of remItem, true)
                set zenUpdated to my dateParts(modification date of remItem, true)
                set end of zenRows to {{name of remItem, completed of remItem, id of remItem, zenParts, zenBody, priority of remItem, zenAlarm, zenCompleted, zenCreated, zenUpdated}}
            end repeat
        end tell
        return my encodeRows(zenRows)
        '''
        records = _rows(self.run_script(script), 10)
        result = []
        seen: set[str] = set()
        try:
            for title, done, key, stamp, body, priority, alarm, completed, created, changed in records:
                if (not isinstance(key, str) or not key or key in seen or not isinstance(title, str)
                        or not isinstance(body, str) or type(done) is not bool
                        or type(priority) is not int or not 0 <= priority <= 9):
                    raise ValueError
                seen.add(key)
                day = _date(stamp, calendar_day=True)
                clock, lead = None, None
                if len(stamp) == 6:
                    clock = f"{stamp[3]:02d}:{stamp[4]:02d}"
                    actual = _date(stamp)
                    remind = _date(alarm)
                    if actual and remind:
                        lead = alarm_lead(actual, remind)
                result.append({"id": key, "name": title, "body": body, "list_name": list_name,
                               "completed": done, "priority": priority, "due_date": day, "clock": clock,
                               "lead": lead, "completed_at": _date(completed), "created_at": _date(created),
                               "updated_at": _date(changed)})
        except (ValueError, TypeError, OverflowError, OSError):
            raise AppleScriptError("Check the reminder dates and fields before syncing.") from None
        return result

    def create_reminder(self, list_name: str, name: str, body: str = "",
                        due_date: Optional[datetime] = None, priority: int = 5, completed: bool = False,
                        clock: Optional[str] = None, lead: Optional[int] = None) -> str:
        setup, fields = _clock_commands(due_date, clock, lead)
        fields += [f'name:"{_script_text(name)}"', f'body:"{_script_text(body)}"', f"priority:{int(priority)}",
                   f"completed:{'true' if completed else 'false'}"]
        script = "\n".join([*setup, 'tell application "Reminders"', _select_list(list_name),
                            'set zenItem to make new reminder at end of reminders of zenList with properties {'
                            + ", ".join(fields) + "}", "return id of zenItem", "end tell"])
        key = self.run_script(script)
        if not key:
            raise AppleScriptError("Reminders returned no ID. Check the list before retrying.")
        return key

    def update_reminder(self, reminder_id: str, name: Optional[str] = None,
                        body: Optional[str] = None, due_date: Optional[datetime] = None,
                        priority: Optional[int] = None, completed: Optional[bool] = None,
                        clock: Optional[str] = None, lead: Optional[int] = None,
                        replace_schedule: bool = False) -> bool:
        setup, fields = _clock_commands(due_date, clock, lead, clear=replace_schedule)
        if name is not None:
            fields.append(f'name:"{_script_text(name)}"')
        if body is not None:
            fields.append(f'body:"{_script_text(body)}"')
        if priority is not None:
            fields.append(f"priority:{int(priority)}")
        if completed is not None:
            fields.append(f"completed:{'true' if completed else 'false'}")
        if not fields:
            return True
        script = "\n".join([*setup, 'tell application "Reminders"',
                            f'set zenItem to reminder id "{_script_text(reminder_id)}"',
                            "set properties of zenItem to {" + ", ".join(fields) + "}", "end tell"])
        self.run_script(script)
        return True

    def delete_reminder(self, reminder_id: str) -> bool:
        self.run_script(f'tell application "Reminders" to delete reminder id "{_script_text(reminder_id)}"')
        return True

    def reminder_exists(self, reminder_id: str) -> bool:
        answer = self.run_script(
            f'tell application "Reminders" to return (exists reminder id "{_script_text(reminder_id)}")'
        )
        if answer not in ("true", "false"):
            raise AppleScriptError("Reminders did not confirm whether this item exists.")
        return answer == "true"

    def _parse_apple_date(self, date_str: str) -> Optional[datetime]:
        """Parse Apple date string to datetime.

        Args:
            date_str: Date string from AppleScript

        Returns:
            Parsed datetime or None
        """
        if not date_str or date_str.strip() == "":
            return None

        # Apple returns dates like: "Friday, January 1, 2025 at 9:00:00 AM"
        # Or sometimes just: "January 15, 2025 at 3:30:00 PM" (without weekday)
        try:
            # Check if the string starts with a weekday prefix by looking for " at " marker
            # and counting commas before it
            at_index = date_str.find(" at ")
            if at_index == -1:
                return None

            date_part = date_str[:at_index]
            time_part = date_str[at_index + 4:]  # Skip " at "

            # Count commas in date part
            # Format with weekday: "Friday, January 1, 2025" (2 commas)
            # Format without weekday: "January 15, 2025" (1 comma)
            comma_count = date_part.count(',')

            if comma_count == 2:
                # Has weekday, remove it
                # Split by first comma to remove weekday
                parts = date_part.split(", ", 1)
                date_without_day = parts[1] if len(parts) > 1 else date_part
            else:
                # No weekday prefix
                date_without_day = date_part

            # Reconstruct full date string
            full_date_str = f"{date_without_day} at {time_part}"

            # Parse the date using datetime.strptime
            # Format: "January 1, 2025 at 9:00:00 AM"
            parsed_date = datetime.strptime(full_date_str, "%B %d, %Y at %I:%M:%S %p")

            # Make timezone-aware (assume local timezone, then convert to UTC)
            # Since AppleScript returns dates in local time, we need to handle this
            import time
            if time.daylight:
                utc_offset_hours = -time.altzone / 3600
            else:
                utc_offset_hours = -time.timezone / 3600

            # Apply the local timezone offset
            local_tz = timezone(timedelta(hours=utc_offset_hours))
            parsed_date = parsed_date.replace(tzinfo=local_tz)

            # Convert to UTC
            return parsed_date.astimezone(timezone.utc)

        except Exception:
            self.logger.warning("Unrecognized Reminders date.")
            return None


class AppleRemindersAdapter(SyncAdapter):
    """Apple Reminders adapter for app synchronization."""
    
    def __init__(self, config: AppSyncConfig):
        """Initialize Apple Reminders adapter.
        
        Args:
            config: App sync configuration
        """
        super().__init__(config)
        self.apple_script = AppleScriptInterface()
        self._lists_cache: Dict[str, str] = {}  # name -> id
        
        # Apple Reminders specific settings
        self.default_list_name = config.get_setting("default_list_name", "Reminders")
        self._seen_lists: dict[str, str] | None = None
        self.sync_completed_reminders = config.sync_completed_tasks
    
    def get_required_credentials(self) -> List[str]:
        """Get required credentials for Apple Reminders."""
        return []  # No credentials required for local system access
    
    def get_supported_features(self) -> List[str]:
        """Get features supported by Apple Reminders adapter."""
        return [
            "create", "read", "update", "delete",
            "lists", "due_dates", "priorities", 
            "descriptions", "completion_status"
        ]
    
    async def authenticate(self) -> bool:
        """Authenticate with Apple Reminders (check system access)."""
        try:
            # Test if we can access Reminders app
            lists = self.apple_script.get_reminders_lists()
            self.logger.info(f"Apple Reminders access confirmed - found {len(lists)} lists")
            return True
        except Exception:
            self.logger.error("Apple Reminders access failed.")
            raise AuthenticationError("Cannot access Apple Reminders. Check Automation permission and list names.") from None
    
    async def test_connection(self) -> bool:
        """Test connection to Apple Reminders."""
        try:
            return await self.authenticate()
        except Exception:
            return False
    
    def should_sync_todo(self, todo: Todo) -> bool:
        if not super().should_sync_todo(todo):
            return False
        if self.config.project_mappings:
            return todo.project in self.config.project_mappings
        return todo.project.casefold() in {"inbox", self.default_list_name.casefold()}

    def _allowed(self, external_id: str, project: Optional[str] = None) -> bool:
        if self._seen_lists is None:
            return not self.config.project_mappings
        origin = self._seen_lists.get(external_id)
        return bool(origin and (project is None or self._get_list_name(project).casefold() == origin.casefold()))

    async def fetch_items(self, since: Optional[datetime] = None) -> List[ExternalTodoItem]:
        """List only selected pairs. An interrupted read cannot authorize a push."""
        await self.ensure_authenticated()
        self._seen_lists = {}
        if not self._lists_cache:
            await self._refresh_lists_cache()
        folders = self.config.project_mappings
        targets = list(folders.values()) or [self.default_list_name]
        known = {k.casefold(): k for k in self._lists_cache if k.strip()}
        if len(set(k.casefold() for k in targets)) != len(targets):
            raise ValidationError("Choose a different Reminders list for each project.")
        if any(k.casefold() not in known for k in targets):
            raise ValidationError("The paired Reminders list is missing. Check project mapping before syncing.")
        external_items: list[ExternalTodoItem] = []
        checked: dict[str, str] = {}
        try:
            for target in targets:
                list_name = known[target.casefold()]
                for reminder in self.apple_script.get_reminders_in_list(list_name):
                    if not self._should_include_reminder(reminder):
                        continue
                    external = self.map_external_to_todo({**reminder, "list_name": list_name})
                    if external.external_id in checked:
                        raise AppleScriptError("Duplicate Reminders ID.")
                    checked[external.external_id] = list_name
                    external_items.append(external)
        except Exception:
            raise NetworkError("Reminders could not read a selected list. No changes were sent.") from None
        self._seen_lists = checked
        self.logger.info("Fetched %d reminders from selected lists.", len(external_items))
        return external_items

    async def create_item(self, todo: Todo) -> str:
        """Create a new reminder in Apple Reminders."""
        await self.ensure_authenticated()
        
        try:
            if self.config.project_mappings and todo.project not in self.config.project_mappings:
                raise ValidationError("Pair this project before creating reminders.")
            # Determine target list
            list_name = self._get_list_name(todo.project)
            
            # Map priority
            apple_priority = self._map_priority_to_apple(todo.priority)
            
            # Create reminder
            reminder_id = self.apple_script.create_reminder(
                list_name=list_name,
                name=todo.text,
                body=todo.description or "",
                due_date=todo.due_date,
                priority=apple_priority,
                completed=todo.completed,
                clock=read_schedule(todo)[0],
                lead=read_schedule(todo)[1],
            )
            
            if self._seen_lists is not None:
                self._seen_lists[reminder_id] = list_name
            self.log_sync_operation("create")
            return reminder_id
            
        except Exception:
            self.logger.error("Failed to create Apple reminder.")
            raise NetworkError("Failed to create in Apple Reminders.") from None
    
    async def update_item(self, external_id: str, todo: Todo) -> bool:
        """Update an existing reminder in Apple Reminders."""
        await self.ensure_authenticated()
        
        try:
            if not self._allowed(external_id, todo.project):
                return False
            # Check if reminder still exists
            if not self.apple_script.reminder_exists(external_id):
                self.logger.warning("The reminder is no longer available.")
                return False
            
            # Map priority
            apple_priority = self._map_priority_to_apple(todo.priority)
            
            # Update reminder
            success = self.apple_script.update_reminder(
                reminder_id=external_id,
                name=todo.text,
                body=todo.description or "",
                due_date=todo.due_date,
                priority=apple_priority,
                completed=todo.completed,
                clock=read_schedule(todo)[0],
                lead=read_schedule(todo)[1],
                replace_schedule=True,
            )
            
            if success:
                self.log_sync_operation("update")
            
            return success
            
        except Exception:
            self.logger.error("Failed to update Apple reminder.")
            return False
    
    async def delete_item(self, external_id: str) -> bool:
        """Delete a reminder from Apple Reminders."""
        await self.ensure_authenticated()
        
        try:
            if not self._allowed(external_id):
                return False
            success = self.apple_script.delete_reminder(external_id)
            if success:
                self.log_sync_operation("delete")
            return success
            
        except Exception:
            self.logger.error("Failed to delete Apple reminder.")
            return False
    
    async def verify_item_exists(self, external_id: str) -> bool:
        """Verify if a reminder still exists in Apple Reminders.
        
        Args:
            external_id: The Apple Reminders ID to check
            
        Returns:
            True if the reminder exists, False otherwise
        """
        await self.ensure_authenticated()
        
        if not self._allowed(external_id):
            raise NetworkError("This reminder is outside the selected lists. Check the pairing.")
        try:
            return self.apple_script.reminder_exists(external_id)
        except Exception:
            raise NetworkError("Reminders did not confirm this item. The previous link was retained.") from None
    
    async def fetch_projects(self) -> Dict[str, str]:
        """Fetch available lists from Apple Reminders."""
        await self.ensure_authenticated()
        
        try:
            lists = self.apple_script.get_reminders_lists()
            return {lst["name"]: lst["id"] for lst in lists}
        except Exception:
            self.logger.error("Failed to fetch Apple Reminders lists.")
            return {}
    
    def map_todo_to_external(self, todo: Todo) -> Dict[str, Any]:
        """Map a local Todo to Apple Reminders format."""
        return {
            "name": todo.text,
            "body": todo.description or "",
            "due_date": todo.due_date,
            "clock": read_schedule(todo)[0],
            "lead": read_schedule(todo)[1],
            "priority": self._map_priority_to_apple(todo.priority),
            "completed": todo.completed,
            "list_name": self._get_list_name(todo.project)
        }
    
    def map_external_to_todo(self, external_data: Dict[str, Any]) -> ExternalTodoItem:
        """Map Apple Reminders data to ExternalTodoItem."""
        reminder = external_data
        
        # Parse due date - use existing _parse_apple_date method for robustness
        due_date = reminder.get("due_date")
        if due_date:
            if isinstance(due_date, datetime):
                # Already a datetime object
                pass
            elif isinstance(due_date, str):
                # Parse Apple date string using our robust parser
                due_date = self.apple_script._parse_apple_date(due_date)
            else:
                # Unknown format, log and set to None
                self.logger.warning("Unrecognized Reminders date format.")
                due_date = None
        
        # Map priority from Apple's 1-9 scale to Priority enum
        apple_priority = reminder.get("priority", 5)
        priority_level = self._map_priority_from_apple(apple_priority)
        priority_enum = self._priority_level_to_enum(priority_level)
        
        # Get list name
        list_name = reminder.get("list_name", self.default_list_name)
        
        # Never synthesize a changing completion date on every fetch.
        created_at = reminder.get("created_at")
        updated_at = reminder.get("updated_at") or created_at
        completed = reminder.get("completed", False)
        completed_at = (reminder.get("completed_at") or updated_at) if completed else None

        # Create a custom ExternalTodoItem that directly stores the Priority enum
        external_item = AppleRemindersExternalTodoItem(
            external_id=str(reminder["id"]),
            provider=AppSyncProvider.APPLE_REMINDERS,
            title=reminder["name"],
            description=reminder.get("body", ""),
            due_date=ensure_aware(due_date) if due_date else None,
            priority=apple_priority,  # Store original Apple priority for later use
            tags=[],  # Apple Reminders doesn't have tags
            project=next((project for project, mapped in self.config.project_mappings.items()
                          if mapped.casefold() == list_name.casefold()), list_name),
            project_id=self._lists_cache.get(list_name),
            completed=completed,
            completed_at=ensure_aware(completed_at) if completed_at else None,
            created_at=ensure_aware(created_at) if created_at else None,
            updated_at=ensure_aware(updated_at) if updated_at else None,
            raw_data=reminder.copy()
        )
        
        # Store the mapped Priority enum value in raw_data for to_todo() method
        # Store as string value to avoid JSON serialization issues
        external_item.raw_data['priority_enum_value'] = priority_enum.value
        
        return external_item
    
    async def _refresh_lists_cache(self):
        """Refresh the lists cache."""
        try:
            lists = self.apple_script.get_reminders_lists()
            # Filter out empty list names
            self._lists_cache = {
                lst["name"]: lst["id"] for lst in lists 
                if lst.get("name") and lst["name"].strip()
            }
            self.logger.debug(f"Refreshed lists cache: {len(self._lists_cache)} lists")
        except Exception:
            raise NetworkError("Cannot verify the Reminders lists. Check access and list names.") from None
    
    def _get_list_name(self, project_name: Optional[str]) -> str:
        """Get Apple Reminders list name from project name."""
        if not project_name or not str(project_name).strip():
            return self.default_list_name

        project_name_str = str(project_name).strip()

        mapped_project = self.config.project_mappings.get(project_name_str)
        if mapped_project and str(mapped_project).strip():
            return str(mapped_project)

        known_lists = {self.default_list_name.lower(), "work", "personal"}
        known_lists.update(name.lower() for name in self._lists_cache.keys())
        known_lists.update(str(value).lower() for value in self.config.project_mappings.values())

        if project_name_str.lower() in known_lists:
            return project_name_str

        return self.default_list_name
    
    def _map_priority_to_apple(self, priority: Priority) -> int:
        """Map Todo priority to Apple Reminders priority (1-9)."""
        if not priority:
            return 5  # Medium
        
        priority_map = {
            Priority.LOW: 7,
            Priority.MEDIUM: 5,
            Priority.HIGH: 3,
            Priority.CRITICAL: 1
        }
        return priority_map.get(priority, 5)
    
    def _map_priority_from_apple(self, apple_priority: int) -> int:
        """Map Apple Reminders priority to Todo CLI priority scale (1-4)."""
        if apple_priority <= 2:
            return 4
        if apple_priority <= 4:
            return 3
        if apple_priority <= 6:
            return 2
        return 1

    def _priority_level_to_enum(self, level: int) -> Priority:
        """Convert numeric priority level to Priority enum."""
        mapping = {
            4: Priority.CRITICAL,
            3: Priority.HIGH,
            2: Priority.MEDIUM,
            1: Priority.LOW,
        }
        return mapping.get(level, Priority.MEDIUM)
    
    def _should_include_reminder(self, reminder: Dict[str, Any]) -> bool:
        """Check if a reminder should be included in sync."""
        # Skip completed reminders if not configured to sync them
        if reminder.get("completed", False) and not self.sync_completed_reminders:
            return False
        
        return True
    
    async def cleanup_stale_mappings(self, mapping_store) -> int:
        """Clean up sync mappings for reminders that no longer exist in Apple Reminders.
        
        Args:
            mapping_store: The sync mapping store instance
            
        Returns:
            Number of stale mappings cleaned up
        """
        await self.ensure_authenticated()
        cleaned_count = 0
        
        try:
            # Get all mappings for this provider
            mappings_result = mapping_store.get_mappings_for_provider(self.provider)
            mappings = await mappings_result if isawaitable(mappings_result) else mappings_result or []
            
            for mapping in mappings:
                try:
                    # Use the verify method for consistency
                    exists = await self.verify_item_exists(mapping.external_id)
                    if not exists:
                        # Reminder doesn't exist, remove the mapping
                        self.logger.info("Cleaning up stale mapping for reminder.")
                        delete_result = mapping_store.delete_mapping(mapping.todo_id, self.provider)
                        if isawaitable(delete_result):
                            await delete_result
                        cleaned_count += 1
                except Exception:
                    self.logger.warning("Error checking reminder.")
            
            if cleaned_count > 0:
                self.logger.info(f"Cleaned up {cleaned_count} stale Apple Reminders mappings")
            
            return cleaned_count
            
        except Exception:
            self.logger.error("Failed to cleanup stale mappings.")
            return 0
