"""Theming system for Todo CLI - Backward Compatibility Layer.

This module provides backward compatibility for the legacy theming system
while delegating to the new ThemeEngine for all functionality.
"""

import logging
import os
from datetime import date

from rich.console import Console
from rich.theme import Theme

from .config import get_config
from .domain import Todo

logger = logging.getLogger(__name__)


# Legacy City Lights colors for fallback
CITY_LIGHTS_COLORS = {
    "background": "#1D252C",
    "surface": "#2D3B47",
    "surface_light": "#41505E",
    "primary": "#68D5F3",
    "secondary": "#5CCFE6",
    "accent": "#B7C5D3",
    "success": "#8BD649",
    "warning": "#FFD93D",
    "error": "#F78C6C",
    "critical": "#FF5370",
    "text_primary": "#B7C5D3",
    "text_secondary": "#718CA1",
    "text_muted": "#94A8BC",
    "text_bright": "#FFFFFF",
    "keyword": "#5CCFE6",
    "string": "#8BD649",
    "number": "#F78C6C",
    "comment": "#4F5B66",
}

# Legacy Rich theme for fallback
_LEGACY_THEME = Theme(
    {
        "default": f"{CITY_LIGHTS_COLORS['text_primary']}",
        "muted": f"{CITY_LIGHTS_COLORS['text_muted']}",
        "bright": f"{CITY_LIGHTS_COLORS['text_bright']} bold",
        "success": f"{CITY_LIGHTS_COLORS['success']} bold",
        "warning": f"{CITY_LIGHTS_COLORS['warning']} bold",
        "error": f"{CITY_LIGHTS_COLORS['error']} bold",
        "critical": f"{CITY_LIGHTS_COLORS['critical']} bold",
        "priority_critical": f"{CITY_LIGHTS_COLORS['critical']} bold",
        "priority_high": f"{CITY_LIGHTS_COLORS['warning']}",
        "priority_medium": f"{CITY_LIGHTS_COLORS['text_primary']}",
        "priority_low": f"{CITY_LIGHTS_COLORS['text_muted']}",
        "primary": f"{CITY_LIGHTS_COLORS['primary']} bold",
        "secondary": f"{CITY_LIGHTS_COLORS['secondary']}",
        "accent": f"{CITY_LIGHTS_COLORS['accent']}",
        "todo_pending": f"{CITY_LIGHTS_COLORS['primary']}",
        "todo_completed": f"{CITY_LIGHTS_COLORS['success']}",
        "todo_pinned": f"{CITY_LIGHTS_COLORS['warning']}",
        "todo_overdue": f"{CITY_LIGHTS_COLORS['critical']}",
        "tag": f"{CITY_LIGHTS_COLORS['secondary']}",
        "assignee": f"{CITY_LIGHTS_COLORS['success']}",
        "due_date": f"{CITY_LIGHTS_COLORS['primary']}",
        "due_date_overdue": f"{CITY_LIGHTS_COLORS['critical']}",
        "header": f"{CITY_LIGHTS_COLORS['text_bright']} bold",
        "subheader": f"{CITY_LIGHTS_COLORS['accent']} bold",
        "border": f"{CITY_LIGHTS_COLORS['surface_light']}",
    }
)

_theme_engine = None
_engine_dir = None


def _get_theme_engine(config=None):
    global _theme_engine, _engine_dir
    from .theme_engine import ThemeEngine

    config = config or get_config()
    if _theme_engine is None or _engine_dir != config.data_dir:
        _theme_engine = ThemeEngine.from_config(config)
        _engine_dir = config.data_dir
    return _theme_engine


def clear_theme_cache():
    global _theme_engine
    _theme_engine = None


def terminal_palette(config):
    """Resolve the selected preset once. Keep the default path free of theme engine imports."""
    if (
        config.theme_name == "city_lights"
        and not config.theme_variant
        and not config.theme_high_contrast
        and not config.theme_colorblind_safe
    ):
        return None
    from .presentation import IRIS, MINT, MUTED, PEACH, ROSE, RULE, SKY
    from .theme_engine.utils import readable_color

    try:
        compiled = _get_theme_engine(config).load_theme(
            config.theme_name,
            config.theme_variant,
            high_contrast=config.theme_high_contrast,
            colorblind_safe=config.theme_colorblind_safe,
        )
    except (ValueError, OSError) as error:
        logger.warning("Cannot load theme %s: %s", config.theme_name, error)
        return None
    palette = compiled.definition.palette
    base = palette.background

    # Preset "muted" shades are often intended for separators. Text must remain legible.
    def readable(color):
        return readable_color(color, base, 7.0 if config.theme_high_contrast else 4.5)

    mapping = {
        MINT: readable(palette.primary),
        SKY: readable(palette.secondary),
        IRIS: readable(palette.accent),
        MUTED: readable(palette.text_secondary),
        ROSE: readable(palette.critical),
        PEACH: readable(palette.warning),
        RULE: palette.surface_light,
    }
    return compiled, mapping


def get_productivity_ninja_theme() -> Theme:
    selected = terminal_palette(get_config())
    if selected is None:
        return _LEGACY_THEME
    compiled, colors = selected
    # Rich resolves named styles at render time, including styles on shared agenda rows.
    styles = {**compiled.resolved_semantic, **compiled.resolved_components}
    for original, mapped in colors.items():
        styles[original] = mapped
        styles[f"bold {original}"] = f"bold {mapped}"
    return Theme(styles)


PRODUCTIVITY_NINJA_THEME = _LEGACY_THEME


def get_compact_ascii_title() -> str:
    from .presentation import MARK

    return "\n".join(MARK)


get_ascii_title = get_compact_ascii_title


def get_themed_console() -> Console:
    """Build a console once per command and respect monochrome terminals."""
    import click

    ctx = click.get_current_context(silent=True)
    if ctx and "console" in ctx.meta:
        return ctx.meta["console"]
    config = get_config()
    no_color = (
        (ctx is not None and ctx.meta.get("no_color", False))
        or config.no_color
        or "NO_COLOR" in os.environ
        or os.environ.get("TERM") == "dumb"
    )
    console = Console(
        theme=get_productivity_ninja_theme(), color_system=None if no_color else "auto", highlight=False, emoji=False
    )
    if ctx:
        ctx.meta["console"] = console
    return console


def show_startup_banner(console: Console) -> None:
    from .presentation import wordmark

    console.print(wordmark() if console.width >= 36 else "Productivity Ninja")


show_dashboard_banner = show_startup_banner


def show_quick_help(console: Console) -> None:
    console.print("todo add   todo list   todo tui   todo --help")


def get_priority_style(priority_str: str) -> str:
    """Get the style name for a priority level."""
    priority_map = {
        "critical": "priority_critical",
        "high": "priority_high",
        "medium": "priority_medium",
        "low": "priority_low",
    }
    return priority_map.get(priority_str.lower(), "priority_medium")


def get_status_emoji(status: str, pinned: bool = False) -> str:
    """Get emoji for todo status with theming consideration."""
    status_emojis = {"pending": "⏳", "in_progress": "🔄", "completed": "✅", "cancelled": "❌", "blocked": "🚫"}

    emoji = status_emojis.get(status, "⏳")

    # Add star for pinned items
    if pinned:
        emoji = f"⭐ {emoji}"

    return emoji


def organize_todos_by_date(todos, sort_by_priority: bool = False):
    """Organize todos into date-based views: Today, Tomorrow, Upcoming, Backlog.

    Args:
        todos: List of Todo objects
        sort_by_priority: If True, sort by priority (high to low), otherwise by ID

    Returns:
        Dict with keys: 'today', 'tomorrow', 'upcoming', 'backlog'
    """
    from datetime import timedelta

    today = date.today()
    tomorrow = today + timedelta(days=1)

    views: dict[str, list[Todo]] = {"today": [], "tomorrow": [], "upcoming": [], "backlog": []}

    for todo in todos:
        if todo.completed:
            continue  # Skip completed todos

        if todo.due_date:
            due_date = todo.due_date.date()
            if due_date == today:
                views["today"].append(todo)
            elif due_date == tomorrow:
                views["tomorrow"].append(todo)
            elif due_date > tomorrow:
                views["upcoming"].append(todo)
        else:
            views["backlog"].append(todo)

    # Sort each view
    for view_todos in views.values():
        if sort_by_priority:
            # Sort by priority (critical=0, high=1, medium=2, low=3), then by ID
            priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
            view_todos.sort(key=lambda t: (priority_order.get(t.priority.value, 2), t.id))
        else:
            # Sort by ID only
            view_todos.sort(key=lambda t: t.id)

    return views


def get_view_header(view_name: str, count: int) -> str:
    """Get a styled header for a task view.

    Args:
        view_name: Name of the view (today, tomorrow, upcoming, backlog)
        count: Number of tasks in the view

    Returns:
        Formatted header string with styling
    """
    view_icons = {"today": "📅", "tomorrow": "🕰", "upcoming": "📆", "backlog": "📋"}

    view_titles = {"today": "Today", "tomorrow": "Tomorrow", "upcoming": "Upcoming", "backlog": "Backlog"}

    icon = view_icons.get(view_name, "📋")
    title = view_titles.get(view_name, view_name.title())

    if count == 0:
        return f"[muted]{icon} {title}[/muted]"
    elif view_name == "today":
        return f"[critical]{icon} {title} ({count})[/critical]"
    elif view_name == "tomorrow":
        return f"[warning]{icon} {title} ({count})[/warning]"
    elif view_name == "upcoming":
        return f"[primary]{icon} {title} ({count})[/primary]"
    else:  # backlog
        return f"[accent]{icon} {title} ({count})[/accent]"


def get_theme() -> Theme:
    """Get the default theme for the application.

    Returns:
        Rich Theme instance with current theme styling
    """
    return PRODUCTIVITY_NINJA_THEME


# Theme configuration for export
THEME_CONFIG = {
    "name": "productivity_ninja",
    "colors": CITY_LIGHTS_COLORS,
    "theme": PRODUCTIVITY_NINJA_THEME,
}
