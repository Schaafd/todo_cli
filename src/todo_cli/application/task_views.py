"""The dashboard and a shell summary share the same twelve list definitions."""

from datetime import date, timedelta

from ..domain import Todo, TodoStatus

VIEWS = {
    "open": "All open",
    "today": "Today",
    "overdue": "Overdue",
    "pinned": "Pinned",
    "upcoming": "Next 7 days",
    "backlog": "No date",
    "in_progress": "In progress",
    "blocked": "Blocked",
    "done": "Completed",
}
ALL_VIEWS = {**VIEWS, "archived": "Archived", "cancelled": "Cancelled", "all": "All tasks"}

# External names follow the Apple deep links. Keep the original dashboard
# keys for keyboard shortcuts and existing user settings.
_EXTERNAL = {"backlog": "undated", "in_progress": "progress"}
LIST_KEYS = {_EXTERNAL.get(key, key): key for key in ALL_VIEWS}


def build_views(tasks: list[Todo], keep_today: bool = False):
    views: dict[str, list[Todo]] = {key: [] for key in ALL_VIEWS}
    today = date.today()
    end = today + timedelta(days=7)
    for task in tasks:
        views["all"].append(task)
        if task.archived:
            views["archived"].append(task)
            continue
        if task.status == TodoStatus.CANCELLED:
            views["cancelled"].append(task)
        if task.completed:
            views["done"].append(task)
            if keep_today and task.completed_date and task.completed_date.astimezone().date() == today:
                views["today"].append(task)
        if not task.is_open():
            continue
        views["open"].append(task)
        if task.pinned:
            views["pinned"].append(task)
        if task.status in (TodoStatus.BLOCKED, TodoStatus.IN_PROGRESS):
            views[task.status.value].append(task)
        if not task.due_date:
            views["backlog"].append(task)
        else:
            due = task.due_date.date()
            if due < today:
                views["overdue"].append(task)
            elif due == today:
                views["today"].append(task)
            elif due <= end:
                views["upcoming"].append(task)
    return views
