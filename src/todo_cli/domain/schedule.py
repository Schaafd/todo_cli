"""Shared Task Zen wall-clock times and reminder presets in Markdown custom_fields."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .todo import Todo

TIME = "zenDueTime"
ALERT = "zenAlertMinutes"
PRESETS = {
    "on-time": 0,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "2h": 120,
    "1d": 1440,
    "2d": 2880,
    "1w": 10080,
}
CLOCK = re.compile(
    r"(?<!\S)(?:(?:by|at)\s+)?(noon|midnight|\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?|\d{1,2}:\d{2})[,.!]?(?=\s|$)",
    re.I,
)
LEAD = re.compile(
    r"(?<!\S)(?:and\s+)?(?:(?:remind|alert)(?:\s+me)?\s+)?"
    r"(?:on\s+time|(?:(\d+|a|an|one|the)\s*)?(minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\s+"
    r"(?:ahead(?:\s+of\s+time)?|before|early))[,.!]?(?=\s|$)",
    re.I,
)


def parse_clock(text: str) -> str:
    value = text.lower().replace(".", "").replace(" ", "")
    if value in {"noon", "midnight"}:
        return "12:00" if value == "noon" else "00:00"
    match = re.fullmatch(r"([0-9]{1,2})(?::([0-9]{2}))?(am|pm)?", value)
    error = "Use a time like 4 pm, 9:30 am or 16:00."
    if not match:
        raise ValueError(error)
    hour, minute = int(match[1]), int(match[2] or 0)
    if match[3]:
        if not 1 <= hour <= 12:
            raise ValueError(error)
        hour = hour % 12 + (12 if match[3] == "pm" else 0)
    elif not match[2]:
        raise ValueError(error)
    if hour > 23 or minute > 59:
        raise ValueError(error)
    return f"{hour:02}:{minute:02}"


def extract_schedule(text: str) -> tuple[str, str | None, int | None]:
    """Strip a time before the legacy parser interprets 'at' as a scheduled day."""
    alarm = LEAD.search(text)
    minutes = None
    if alarm and (alarm[2] or re.search(r"\b(?:remind|alert)\b", text, re.I) or CLOCK.search(text)):
        amount = int(alarm[1]) if alarm[1] and alarm[1].isdigit() else 1
        minutes = 0 if not alarm[2] else amount * {"m": 1, "h": 60, "d": 1440, "w": 10080}[alarm[2][0].lower()]
        if minutes not in PRESETS.values():
            raise ValueError("Use 5, 15 or 30 minutes, 1 or 2 hours, 1 or 2 days or a week before.")
        text = text[: alarm.start()] + text[alarm.end() :]
    match = CLOCK.search(text)
    if not match and minutes is None:
        return text, None, None
    clock = "09:00"
    if match:
        if CLOCK.search(text, match.end()):
            raise ValueError("Use one due time per task.")
        clock = parse_clock(match[1])
        text = text[: match.start()] + text[match.end() :]
    text = re.sub(r"^\s*remind me to\s+", "", text, flags=re.I).strip().strip(",")
    return text, clock, minutes or 0


def next_due(clock: str, now: datetime | None = None) -> datetime:
    now = now or datetime.now().astimezone()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=clock <= now.strftime("%H:%M"))


def read_schedule(task: Todo) -> tuple[str | None, int | None]:
    time = task.custom_fields.get(TIME)
    minutes = task.custom_fields.get(ALERT)
    if not task.due_date or not isinstance(time, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time):
        return None, None
    return time, minutes if type(minutes) is int and minutes in PRESETS.values() else None


def schedule_label(task: Todo) -> str:
    time, minutes = read_schedule(task)
    if not time:
        return ""
    lead = next((k for k, v in PRESETS.items() if minutes == v), None)
    return f" {time}" + (f" · remind {lead}" if lead else "")


def set_schedule(task: Todo, time: str | None, minutes: int | None) -> None:
    if not task.due_date or not time:
        task.custom_fields.pop(TIME, None)
        task.custom_fields.pop(ALERT, None)
        return
    task.custom_fields[TIME] = parse_clock(time)
    if minutes is None:
        task.custom_fields.pop(ALERT, None)
    else:
        if minutes not in PRESETS.values():
            raise ValueError("Choose a supported reminder offset.")
        task.custom_fields[ALERT] = minutes
