"""Todo CLI - A powerful command-line todo application with advanced features."""

__version__ = "0.4.0"
__author__ = "Todo CLI Team"

from .domain import (
    Priority,
    Project,
    Todo,
    TodoStatus,
)

__all__ = ["Todo", "TodoStatus", "Priority", "Project", "__version__"]
