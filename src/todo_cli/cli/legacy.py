"""Compatibility imports for the former standalone Click entry point.

All writes go through the same profile, ID allocation and undo implementation.
"""

from .tasks import (
    add,
    dashboard,
    done,
    format_todo_for_display,
    get_storage,
    info,
    main,
    pin,
    projects,
)
from .tasks import list_todos as list

__all__ = [
    "add",
    "dashboard",
    "done",
    "format_todo_for_display",
    "get_storage",
    "info",
    "list",
    "main",
    "pin",
    "projects",
]

if __name__ == "__main__":
    main()
