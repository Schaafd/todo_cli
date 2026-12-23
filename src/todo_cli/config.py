"""Configuration management for the Todo CLI application."""

import importlib
import importlib.util
import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .domain import Priority
from .safe_files import read_regular, require_directory, require_regular

_yaml_spec = importlib.util.find_spec("yaml")
yaml = importlib.import_module("yaml") if _yaml_spec is not None else None


@dataclass
class ConfigModel:
    """Global configuration model for Todo CLI."""

    # Default settings
    default_project: str = "inbox"
    default_priority: Priority = Priority.MEDIUM
    default_view: str = "dashboard"  # dashboard, list, pinned, etc.

    # Display preferences
    show_completed: bool = True
    show_archived: bool = False
    max_completed_days: int = 30  # Only show completed tasks from last N days

    # Date preferences
    date_format: str = "%Y-%m-%d"
    time_format: str = "%H:%M"
    first_day_of_week: int = 0  # 0=Monday, 6=Sunday

    # Behavior settings
    auto_archive_completed: bool = False
    auto_archive_days: int = 30
    confirm_deletion: bool = True

    # Integration settings
    sync_enabled: bool = False
    sync_provider: Optional[str] = None  # "github", "dropbox", etc.
    sync_config: Dict[str, Any] = field(default_factory=dict)

    # Custom fields and extensions
    current_context: str = "all"
    custom_contexts: List[str] = field(default_factory=list)  # Custom @contexts
    custom_priorities: List[str] = field(default_factory=list)  # Additional priorities
    plugins: List[str] = field(default_factory=list)  # Plugin names

    # File paths
    data_dir: str = "~/.todo"
    task_zen: bool = False  # Additional restrictions only. Never grants a purchase.
    backup_dir: str = ""

    # UI and accessibility
    no_color: bool = False
    use_emoji: bool = True
    table_style: str = "rich"  # rich, simple, ascii

    # Dashboard settings
    dashboard_default: str = "default"
    dashboard_auto_refresh: bool = False
    dashboard_refresh_interval: int = 300  # seconds
    dashboard_grid_columns: int = 2
    dashboard_grid_sections: List[str] = field(default_factory=lambda: ["pinned", "overdue", "today", "upcoming"])
    dashboard_grid_max_items: int = 5

    # Theme settings
    theme_name: str = "city_lights"
    theme_variant: Optional[str] = None
    theme_compact: bool = False
    theme_high_contrast: bool = False
    theme_colorblind_safe: bool = False

    # Voice input settings
    voice_provider: str = "local"  # "local" or "cloud"
    voice_language: str = "en-us"
    voice_model_path: Optional[str] = None  # Path to Vosk model
    voice_openai_api_key: Optional[str] = None
    voice_default_duration: float = 5.0

    # AI settings
    ai_provider: str = "openai"  # "openai" or "ollama"
    ai_model: str = "gpt-4o-mini"
    ai_ollama_model: str = "llama3.2"
    ai_ollama_host: str = "http://localhost:11434"
    ai_openai_api_key: Optional[str] = None  # exclude from YAML serialization

    # Slack integration
    slack_bot_token: Optional[str] = None
    slack_channel: Optional[str] = None
    slack_notify_on_complete: bool = True
    slack_notify_on_create: bool = False
    slack_daily_summary: bool = True

    # Pomodoro settings
    pomodoro_focus_minutes: int = 25
    pomodoro_short_break_minutes: int = 5
    pomodoro_long_break_minutes: int = 15
    pomodoro_sessions_before_long_break: int = 4
    pomodoro_auto_start_breaks: bool = True
    pomodoro_notify: bool = True

    # Collaboration settings
    collab_user_id: Optional[str] = None
    collab_username: Optional[str] = None
    collab_server_url: str = "http://localhost:8000"
    collab_auto_sync: bool = True

    # Reliability / diagnostics
    strict_validation: bool = False
    log_level: str = "INFO"

    def __post_init__(self):
        """Post-initialization setup."""
        self._extensions: dict[str, Any] = {}
        # Expand user paths
        self.data_dir = os.path.expanduser(self.data_dir)
        self.backup_dir = os.path.expanduser(self.backup_dir or os.path.join(self.data_dir, "backups"))

        # Reject redirects before creating folders in another workspace.
        folders = (Path(self.data_dir), Path(self.data_dir, "projects"), Path(self.backup_dir))
        for folder in folders:
            require_directory(folder)
        for folder in folders:
            if not folder.exists():
                from .access import check_workspace_path

                check_workspace_path(folder)
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def to_yaml(self) -> str:
        """Serialize config to YAML."""
        data = {
            "default_project": self.default_project,
            "default_priority": self.default_priority.value
            if isinstance(self.default_priority, Priority)
            else self.default_priority,
            "default_view": self.default_view,
            "show_completed": self.show_completed,
            "show_archived": self.show_archived,
            "max_completed_days": self.max_completed_days,
            "date_format": self.date_format,
            "time_format": self.time_format,
            "first_day_of_week": self.first_day_of_week,
            "auto_archive_completed": self.auto_archive_completed,
            "auto_archive_days": self.auto_archive_days,
            "confirm_deletion": self.confirm_deletion,
            "sync_enabled": self.sync_enabled,
            "sync_provider": self.sync_provider,
            "sync_config": self.sync_config,
            "current_context": self.current_context,
            "custom_contexts": self.custom_contexts,
            "custom_priorities": self.custom_priorities,
            "plugins": self.plugins,
            "data_dir": self.data_dir,
            "task_zen": self.task_zen,
            "backup_dir": self.backup_dir,
            "no_color": self.no_color,
            "use_emoji": self.use_emoji,
            "table_style": self.table_style,
            "dashboard_default": self.dashboard_default,
            "dashboard_auto_refresh": self.dashboard_auto_refresh,
            "dashboard_refresh_interval": self.dashboard_refresh_interval,
            "dashboard_grid_columns": self.dashboard_grid_columns,
            "dashboard_grid_sections": self.dashboard_grid_sections,
            "dashboard_grid_max_items": self.dashboard_grid_max_items,
            "theme_name": self.theme_name,
            "theme_variant": self.theme_variant,
            "theme_compact": self.theme_compact,
            "theme_high_contrast": self.theme_high_contrast,
            "theme_colorblind_safe": self.theme_colorblind_safe,
            "voice_provider": self.voice_provider,
            "voice_language": self.voice_language,
            "voice_model_path": self.voice_model_path,
            "voice_default_duration": self.voice_default_duration,
            # Note: voice_openai_api_key is intentionally omitted for security
            # AI settings (api key omitted for security)
            "ai_provider": self.ai_provider,
            "ai_model": self.ai_model,
            "ai_ollama_model": self.ai_ollama_model,
            "ai_ollama_host": self.ai_ollama_host,
            # Note: ai_openai_api_key is intentionally omitted for security
            # Slack integration (bot_token omitted for security)
            "slack_channel": self.slack_channel,
            "slack_notify_on_complete": self.slack_notify_on_complete,
            "slack_notify_on_create": self.slack_notify_on_create,
            "slack_daily_summary": self.slack_daily_summary,
            # Pomodoro settings
            "pomodoro_focus_minutes": self.pomodoro_focus_minutes,
            "pomodoro_short_break_minutes": self.pomodoro_short_break_minutes,
            "pomodoro_long_break_minutes": self.pomodoro_long_break_minutes,
            "pomodoro_sessions_before_long_break": self.pomodoro_sessions_before_long_break,
            "pomodoro_auto_start_breaks": self.pomodoro_auto_start_breaks,
            "pomodoro_notify": self.pomodoro_notify,
            # Collaboration settings
            "collab_user_id": self.collab_user_id,
            "collab_username": self.collab_username,
            "collab_server_url": self.collab_server_url,
            "collab_auto_sync": self.collab_auto_sync,
            "strict_validation": self.strict_validation,
            "log_level": self.log_level,
        }
        data.update(self._extensions)
        if yaml is not None:
            return yaml.dump(data, default_flow_style=False)
        return json.dumps(data, indent=2)

    @classmethod
    def from_yaml(cls, yaml_str: str) -> "ConfigModel":
        """Deserialize config from YAML."""
        if not yaml_str.strip():
            data = {}
        elif yaml is not None:
            data = yaml.safe_load(yaml_str)
            if data is None:
                data = {}
            if not isinstance(data, dict):
                raise ValueError("Expected a YAML mapping of settings.")
        else:
            data = json.loads(yaml_str)

        # Convert priority string back to enum if needed
        if "default_priority" in data and isinstance(data["default_priority"], str):
            try:
                data["default_priority"] = Priority(data["default_priority"])
            except ValueError:
                data["default_priority"] = Priority.MEDIUM

        # Filter to only known fields to handle old/extra config keys gracefully
        import dataclasses

        known_fields = {f.name for f in dataclasses.fields(cls)}
        filtered_data = {k: v for k, v in data.items() if k in known_fields}

        config = cls(**filtered_data)
        config._extensions = {key: value for key, value in data.items() if key not in known_fields}
        return config

    def get_project_path(self, project_name: str) -> Path:
        """Get the file path for a project."""
        return Path(self.data_dir) / "projects" / f"{project_name}.md"

    def get_config_path(self) -> Path:
        """Get the config file path."""
        from .access import device_state

        return device_state(self) / "config.yaml"

    def get_backup_path(self, timestamp: Optional[str] = None) -> Path:
        """Get backup directory path."""
        if timestamp:
            return Path(self.backup_dir) / timestamp
        return Path(self.backup_dir)


class Config:
    """Configuration manager for Todo CLI."""

    _instance: Optional[ConfigModel] = None

    _path: Optional[Path] = None

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> ConfigModel:
        """An explicit config always wins. Never redirect a broken profile to the default."""
        path = (config_path or Path("~/.todo/config.yaml")).expanduser()
        if require_regular(path, missing=True) is not None:
            config = ConfigModel.from_yaml(read_regular(path, 1024 * 1024)[0].decode("utf-8"))
        else:
            if config_path is not None:
                raise FileNotFoundError(f"Config file not found: {path}")
            config = ConfigModel()
            cls.save(config, path)
        cls._instance = config
        cls._path = path
        return config

    @classmethod
    def save(cls, config: ConfigModel, config_path: Optional[Path] = None) -> None:
        path = config_path or (cls._path if cls._instance is config else None) or config.get_config_path()
        require_directory(path.parent)
        require_regular(path, missing=True)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as output:
            tmp = Path(output.name)
            try:
                output.write(config.to_yaml())
                output.close()
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)

    @classmethod
    def get(cls) -> ConfigModel:
        """Get the current configuration instance."""
        if cls._instance is None:
            cls._instance = cls.load()
        return cls._instance

    @classmethod
    def reload(cls) -> ConfigModel:
        """Reload configuration from file."""
        cls._instance = None
        return cls.load(cls._path)


def get_config() -> ConfigModel:
    """Get the current configuration."""
    return Config.get()


def load_config(config_path: Optional[Path] = None) -> ConfigModel:
    """Load configuration from file."""
    return Config.load(config_path)


def save_config(config: ConfigModel, config_path: Optional[Path] = None) -> None:
    """Save configuration to file."""
    Config.save(config, config_path)


def get_config_dir() -> Path:
    """Get the configuration directory path.

    Returns:
        Path to the configuration directory
    """
    from .access import device_state

    return device_state(get_config())
