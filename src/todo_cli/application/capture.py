"""Reviewable multiple capture and steps. Each row uses the single-task parser."""
import re

from ..core.errors import ValidationError
from ..domain import Todo
from .task_tools import WorkspaceTasks

VERBS = (
    "add|ask|book|bring|buy|call|cancel|check|clean|collect|confirm|create|do|draft|drop|email|file|find|finish|fix|get|"
    "go|invite|make|meet|order|pack|pay|pick|plan|post|prepare|print|read|remind|renew|reply|review|run|schedule|send|"
    "share|ship|start|submit|take|test|text|update|visit|walk|wash|write"
)
ALERT = (r"(?:remind|alert)(?: +me)? +(?:on +time|(?:(?:\d+|a|an|one|the) *)?"
         r"(?:minutes?|mins?|m|hours?|hrs?|h|days?|weeks?) +(?:before|early|ahead))")
SEPARATOR = rf"(?:, *(?:and +)?| +and +)(?! *(?:and +)?{ALERT})"
CLAUSE = re.compile(
    rf"(?:,? +(?:and +)?then +|[;•\r] *|\. +(?=(?:next,? +)?(?:{VERBS})\b)|{SEPARATOR}(?=(?:{VERBS})\b))",
    re.IGNORECASE,
)
BULLET = re.compile(r"^(?:[-*]\s+(?:\[[ x]\]\s+)?|\d+[.)]\s+|next,\s+)", re.IGNORECASE)


def split(text: str, *, steps: bool = False) -> list[str]:
    if len(text) > 64_000:
        raise ValidationError("Choose a passage of at most 64,000 characters.")
    # Collapse horizontal whitespace to keep separator matching linear for pasted text.
    cleaned = re.sub(r"[ \t]+", " ", text.replace("\r\n", "\n").strip())
    cleaned = "\n".join(BULLET.sub("", line.strip()) for line in cleaned.splitlines())
    if steps:
        cleaned = re.sub(r"^([^\n]*?)(?:: +| +[-–—] +)", r"\1\n", cleaned, count=1)
    lines = CLAUSE.sub("\n", cleaned).splitlines()
    if steps and lines:
        first = lines[:1] if len(lines) > 1 else []
        # Keep each newline/semicolon boundary when splitting step lists.
        lines = first + [part for row in lines[len(first):] for part in re.split(SEPARATOR, row, flags=re.IGNORECASE)]
    result = [part for line in lines if (part := BULLET.sub("", line.strip()).strip())]
    validate(result, steps)
    return result


def validate(lines: list[str], steps: bool) -> None:
    if not 1 <= len(lines) <= 100 or any(not line.strip() for line in lines):
        raise ValidationError("Enter 1–100 nonempty tasks.")
    if steps and len(lines) < 2:
        raise ValidationError("Put a parent task on the first line and at least one step below.")


def prepare(data: WorkspaceTasks, lines: list[str], *, steps: bool = False, project: str | None = None) -> list[Todo]:
    validate(lines, steps)
    parent = data.capture(lines[0], project)
    rows = [parent]
    for line in lines[1:]:
        rows.append(data.capture(line, parent.project if steps else project, parent.id if steps else None))
    return rows


def preview(rows: list[Todo]) -> list[dict[str, object]]:
    from ..domain.schedule import read_schedule

    return [
        {"title": row.text, "project": row.project, "due": row.due_date.date().isoformat() if row.due_date else None,
         "time": read_schedule(row)[0], "reminder_minutes": read_schedule(row)[1], "step": row.parent_id is not None}
        for row in rows
    ]
