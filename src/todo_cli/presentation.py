"""Shared, cell-width-aware terminal typography and agenda ordering."""

from datetime import date, timedelta
from typing import Literal

from rich.text import Text

from . import __version__
from .domain import Priority, Todo, TodoStatus
from .domain.schedule import read_schedule, schedule_label

MINT = "#63e6cb"
SKY = "#7dcfff"
IRIS = "#b4a3ff"
PEACH = "#ffbb77"
ROSE = "#ff849d"
MUTED = "#99abc4"
RULE = "#48607b"
INK = "#111b2c"

# An original three-line mask and wordmark. All glyphs are one terminal cell.
MARK = (
    " ▄█████▄   ▀▀█▀▀  █▀▀█  █▀▀▄  █▀▀█",
    "▐█ ▀ ▀ █▌    █    █  █  █  █  █  █",
    " ▀█████▀     ▀    ▀▀▀▀  ▀▄▄▀  ▀▀▀▀",
)
ZEN_MARK = (
    "▀█▀ ▄▀▄ █▀▀ █▄▀   ▀▀█ █▀▀ █▄ █",
    " █  █▀█ ▀▀█ █▀▄    █  █▀▀ █ ▀█",
    " ▀  ▀ ▀ ▀▀▀ ▀ ▀   ▀▀▀ ▀▀▀ ▀  ▀",
)
PRIORITIES = {
    Priority.CRITICAL: ("P1", ROSE),
    Priority.HIGH: ("P2", PEACH),
    Priority.MEDIUM: ("P3", SKY),
    Priority.LOW: ("P4", MUTED),
}
STATUS = {
    TodoStatus.PENDING: "○",
    TodoStatus.COMPLETED: "✓",
    TodoStatus.BLOCKED: "!",
    TodoStatus.IN_PROGRESS: "◐",
    TodoStatus.CANCELLED: "×",
}


def fit(text: Text, width: int, align: Literal["left", "right", "center"] = "left") -> Text:
    """Clip by terminal cells, including for emoji and CJK characters."""
    width = max(0, width)
    text.truncate(width, overflow="ellipsis")
    text.align(align, width)
    return text


def wordmark(zen: bool = False) -> Text:
    result = Text(no_wrap=True)
    for i, (line, color) in enumerate(zip(ZEN_MARK if zen else MARK, (MINT, SKY, IRIS))):
        if i:
            result.append("\n")
        result.append(line[:9], color)
        result.append(line[9:], f"bold {color}")
    return result


def progress(done: int, total: int, width: int = 12) -> Text:
    length = round(width * done / total) if total else 0
    return Text.assemble(("━" * length, MINT), ("─" * (width - length), RULE), (f"  {done}/{total} done", MUTED))


def summary(tasks: list[Todo]) -> tuple[int, int, int, int]:
    opened = sum(t.is_open() for t in tasks)
    late = sum(t.is_overdue() for t in tasks)
    today = date.today()
    due = sum(t.is_open() and t.due_date is not None and t.due_date.date() == today for t in tasks)
    done = sum(t.completed and not t.archived for t in tasks)
    return opened, late, due, done


def banner(width: int, tasks: list[Todo], compact: bool = False) -> Text:
    opened, late, today, done = summary(tasks)
    stamp = date.today().strftime("%a %d %b")
    if width < 64 or compact:
        heading = Text.assemble(("Productivity Ninja", f"bold {MINT}"), ("  " + stamp, MUTED))
        return fit(heading, width)
    lines = wordmark().split("\n")
    heading = Text.assemble(("PRODUCTIVITY NINJA", "bold"), (f"   v{__version__}", MUTED))
    right = width - 40
    if right >= 39:
        heading.append(" " * (right - heading.cell_len - len(stamp)) + stamp, SKY)
    counts = Text.assemble(
        (str(opened), f"bold {SKY}"),
        " open   ",
        (str(late), f"bold {ROSE}"),
        " late   ",
        (str(today), f"bold {PEACH}"),
        " today",
    )
    info = (heading, counts, progress(done, opened + done, max(5, min(24, right - 19))))
    rows = [Text.assemble(" ", fit(line, 35), (" │  ", RULE), fit(item, right)) for line, item in zip(lines, info)]
    return Text("\n").join(rows)


def priority_key(todo: Todo):
    return PRIORITIES[todo.priority][0], todo.id


def due_key(todo: Todo):
    return todo.due_date.date() if todo.due_date else date.max


def agenda_key(todo: Todo):
    return (not todo.pinned, due_key(todo), read_schedule(todo)[0] or "~", *priority_key(todo))


def due_label(task: Todo) -> tuple[str, str]:
    if not task.due_date:
        return "", MUTED
    due = task.due_date.date()
    delta = (due - date.today()).days
    if task.is_overdue():
        return f"{-delta}d late", ROSE
    if delta in (0, 1):
        return ("Today", PEACH) if not delta else ("Tomorrow", SKY)
    return due.strftime("%d %b" if due.year == date.today().year else "%Y-%m-%d"), MUTED


def task_line(todo: Todo, width: int, *, selected: bool = False, id_width: int = 3) -> Text:
    """A single stable row for both the shell and virtualized task list."""
    code, color = PRIORITIES[todo.priority]
    state = STATUS[todo.status]
    line = Text("▌" if selected else " ", style=f"bold {MINT}" if selected else "")
    line.append(f" {todo.id:>{id_width}} ", MUTED)
    line.append(state + " ", MINT if todo.completed else ROSE if todo.status == TodoStatus.BLOCKED else SKY)
    if width >= 31:
        line.append(code + "  ", color)
    if todo.pinned:
        line.append("◆ ", PEACH)
    name = Text(todo.text, style="strike" if todo.completed else "bold" if selected else "")
    if todo.parent_id:
        name = Text.assemble(("↳ ", MUTED), name)
    if width >= 65:
        labels = " ".join([*("@" + s for s in todo.tags), *("ctx:" + s for s in todo.context)])
        if labels and name.cell_len + len(labels) + line.cell_len + 17 + min(18, width // 5) <= width:
            name.append("  " + labels, IRIS)
    tail = Text()
    if width >= 66:
        tail.append("  ")
        tail.append_text(fit(Text("#" + todo.project, style=MUTED), min(18, width // 5)))
    if width >= 40:
        label, style = due_label(todo)
        clock, lead = read_schedule(todo)
        if clock:
            mark = "*" if lead is not None else ""
            label = (f"{label} " if width >= 56 else "") + clock + mark
        tail.append_text(fit(Text(label, style=style), 17 if width >= 56 and clock else 11, "right"))
    name_width = width - tail.cell_len - line.cell_len
    line.append_text(fit(name, name_width))
    line.append_text(tail)
    return fit(line, width)


def plain_task(todo: Todo) -> str:
    parts = [str(todo.id), todo.status.value, todo.priority.value, todo.text, "#" + todo.project]
    if todo.pinned:
        parts.append("pinned")
    parts.extend("@" + tag for tag in todo.tags)
    parts.extend("ctx:" + name for name in todo.context)
    parts.extend("+" + person for person in todo.assignees)
    if todo.due_date:
        parts.append("due " + todo.due_date.date().isoformat() + schedule_label(todo))
    return "  ".join(parts)


def section_for(todo: Todo) -> str:
    if todo.pinned:
        return "pinned"
    if not todo.due_date:
        return "backlog"
    today = date.today()
    due = todo.due_date.date()
    if due < today:
        return "overdue"
    if due == today:
        return "today"
    return "upcoming" if due <= today + timedelta(days=7) else "later"
