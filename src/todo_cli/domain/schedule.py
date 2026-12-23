"""Shared Task Zen wall-clock times and reminder presets in Markdown custom_fields."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta, tzinfo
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
# Dictation can return words even where a numeric keyboard would give digits.
# Match them only inside a complete schedule. "Buy four plants" stays a title.
_SMALL = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_NUMBERS = {name: i for i, name in enumerate(_SMALL)}
for _i, _name in enumerate(_TENS, 2):
    _NUMBERS[_name] = 10 * _i
    for _unit in range(1, 10):
        _NUMBERS[f"{_name} {_SMALL[_unit]}"] = 10 * _i + _unit
_HOUR = "|".join(_SMALL[1:13])
_COUNT = rf"(?:{'|'.join(_SMALL)}|(?:{'|'.join(_TENS)})(?:[ -](?:{'|'.join(_SMALL[1:10])}))?)"
CLOCK = re.compile(
    r"(?<!\S)(?:(?:(?:by|at)\s+)?(noon|midnight|\d{1,2}(?::\d{2})?\s*[ap]\.?\s*m\.?|\d{1,2}:\d{2})"
    rf"|(?:by|at)\s+({_HOUR})(?:\s+(?:oh\s+)?({_COUNT}))?\s+([ap])\.?\s*m\.?)[,.!]?(?=\s|$)",
    re.IGNORECASE,
)
LEAD = re.compile(
    r"(?<!\S)(?:and\s+)?(?:(?:remind|alert)(?:\s+me)?\s+)?"
    rf"(?:on\s+time|(?:(\d+|a|an|the|{_COUNT})\s*)?(minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\s+"
    r"(?:ahead(?:\s+of\s+time)?|before|early))[,.!]?(?=\s|$)",
    re.IGNORECASE,
)


DELAY = re.compile(
    rf"(?<!\S)(?:due\s+)?in\s+(\d{{1,4}}|{_COUNT})\s+(minutes?|mins?|hours?|hrs?|days?|weeks?)[,.!]?(?=\s|$)",
    re.IGNORECASE,
)
TONIGHT = re.compile(r"(?<!\S)tonight[,.!]?(?=\s|$)", re.IGNORECASE)
WEEKDAY = r"(?:next\s+)?(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
DATE = r"\d{4}-\d{2}-\d{2}"
DAY = rf"(?:(?:the )?day after tomorrow|today|yesterday|tomorrow|tmrw?|{WEEKDAY}|next\s+(?:week|month)|{DATE})"
DAY_PART = re.compile(rf"(?<!\S)({DAY}|this)\s+(morning|afternoon|evening)[,.!]?(?=\s|$)", re.IGNORECASE)
NAMED_DAY = re.compile(rf"(?<!\S)(?:{DAY}|tonight)[,.!]?(?=\s|$)", re.IGNORECASE)


def _number(value: str) -> int:
    if value.isdigit():
        return int(value)
    return _NUMBERS[value.lower().replace("-", " ")]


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
    # Leave ordinary titles like "Arrive at the station on time" alone.
    if alarm and (
        alarm[2]
        or re.search(r"\b(?:remind|alert)\b", alarm[0], re.IGNORECASE)
        or CLOCK.search(text)
        or NAMED_DAY.search(text)
        or DAY_PART.search(text)
        or DELAY.search(text)
    ):
        amount = 1 if not alarm[1] or alarm[1].lower() in {"a", "an", "the"} else _number(alarm[1])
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
        raw = match[1]
        if raw is None:
            minute = _number(match[3]) if match[3] else 0
            raw = f"{_number(match[2])}:{minute:02d} {match[4]}m"
        clock = parse_clock(raw)
        text = text[: match.start()] + text[match.end() :]
    text = re.sub(r"^\s*remind me to\s+", "", text, flags=re.IGNORECASE).strip().strip(",")
    return text, clock, minutes or 0


def extract_deadline(text: str, now: datetime | None = None) -> tuple[str, datetime | None, str | None, int | None]:
    """Pull out a timed deadline before interpreting the remaining calendar words."""
    explicit_clock = CLOCK.search(text) is not None
    text, clock, lead = extract_schedule(text)
    delay = DELAY.search(text)
    day = None
    if delay and not re.search(r"\b(?:starts?|scheduled?)\s*$", text[: delay.start()], re.IGNORECASE):
        amount = _number(delay[1])
        unit = delay[2][0].lower()
        if unit in ("m", "h"):
            if explicit_clock:
                raise ValueError("Choose a clock time or a delay in minutes.")
            # Delays measure elapsed seconds even when the local UTC offset changes.
            instant = (now or datetime.now()).timestamp() + amount * (60 if unit == "m" else 3600)
            deadline = (
                datetime.fromtimestamp(instant, now.tzinfo) if now else datetime.fromtimestamp(instant).astimezone()
            )
            clock = deadline.strftime("%H:%M")
        else:
            deadline = (now or datetime.now().astimezone()) + timedelta(days=amount * (7 if unit == "w" else 1))
        day = deadline.replace(hour=0, minute=0, second=0, microsecond=0)
        text = text[: delay.start()] + text[delay.end() :]
    if day is None:
        if not explicit_clock and TONIGHT.search(text):
            clock = "19:00"
        elif part := DAY_PART.search(text):
            # An explicit time wins, but "Friday morning at 8" still
            # describes a single date. Leave "buy morning coffee" intact.
            if not explicit_clock:
                clock = {"morning": "09:00", "afternoon": "14:00", "evening": "18:00"}[part[2].lower()]
            anchor = "today" if part[1].lower() == "this" else part[1]
            text = text[: part.start()] + anchor + text[part.end() :]
    if clock is not None:
        lead = lead or 0
    return text.strip(), day, clock, lead


def next_due(clock: str, now: datetime | None = None) -> datetime:
    now = now or datetime.now().astimezone()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=clock <= now.strftime("%H:%M"))


def local_instant(wall: datetime, zone: tzinfo | None = None) -> datetime:
    """Map a local clock reading to UTC. Keep the first occurrence of a repeated time."""
    if wall.tzinfo is not None:
        raise ValueError("Expected a local calendar reading.")
    first = wall.replace(tzinfo=zone, fold=0).astimezone(UTC)
    if first.astimezone(zone).replace(tzinfo=None) == wall:
        return first
    # A missing wall time has two interpretations on opposite sides of the
    # gap. Find the first real minute, including transitions at :30 or :45.
    second = wall.replace(tzinfo=zone, fold=1).astimezone(UTC)
    left, right = sorted((first, second))
    left = left.replace(second=0, microsecond=0)
    right = right.replace(second=0, microsecond=0)
    minute = timedelta(minutes=1)
    while right - left > minute:
        middle = left + minute * ((right - left) // minute // 2)
        if middle.astimezone(zone).replace(tzinfo=None) < wall:
            left = middle
        else:
            right = middle
    resolved = right.astimezone(zone).replace(tzinfo=None)
    if resolved.date() != wall.date() or resolved < wall:
        raise ValueError("Choose a valid local calendar day.")
    return right


def alarm_instant(due: datetime, minutes: int, zone: tzinfo | None = None) -> datetime:
    """Day presets keep the local clock. Shorter alerts count elapsed minutes."""
    if minutes < 1440:
        return due.astimezone(UTC) - timedelta(minutes=minutes)
    wall = due.astimezone(zone).replace(tzinfo=None) - timedelta(days=minutes // 1440)
    return local_instant(wall, zone)


def alarm_lead(due: datetime, alarm: datetime, zone: tzinfo | None = None) -> int | None:
    """Recognize both calendar-day reminders and older fixed-duration offsets."""
    at, fire = due.astimezone(UTC), alarm.astimezone(UTC)
    minutes, remainder = divmod(at - fire, timedelta(minutes=1))
    if not remainder and minutes in PRESETS.values():
        return minutes
    days = (at.astimezone(zone).date() - fire.astimezone(zone).date()).days
    if days in (1, 2, 7) and alarm_instant(at, days * 1440, zone) == fire:
        return days * 1440
    return None


def read_schedule(task: Todo) -> tuple[str | None, int | None]:
    time = task.custom_fields.get(TIME)
    minutes = task.custom_fields.get(ALERT)
    if not task.due_date or not isinstance(time, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time):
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
    if minutes is not None and (type(minutes) is not int or minutes not in PRESETS.values()):
        raise ValueError("Choose a supported reminder offset.")
    task.custom_fields[TIME] = parse_clock(time)
    if minutes is None:
        task.custom_fields.pop(ALERT, None)
    else:
        task.custom_fields[ALERT] = minutes
