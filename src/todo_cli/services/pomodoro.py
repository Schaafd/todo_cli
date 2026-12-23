"""Pomodoro/Focus Timer for Todo CLI.

Work and break intervals with per-profile session history.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from filelock import FileLock, Timeout

from ..core.errors import StorageError, ValidationError
from ..safe_files import PROJECT_BYTES, read_regular, require_regular
from ..storage import write_text_atomic
from ..validation import validate_display


class TimerState(Enum):
    IDLE = "idle"
    FOCUS = "focus"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"
    PAUSED = "paused"


@dataclass
class PomodoroConfig:
    """Pomodoro timer configuration."""

    focus_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    sessions_before_long_break: int = 4
    auto_start_breaks: bool = True
    auto_start_focus: bool = False
    notify_on_state_change: bool = True
    sound_enabled: bool = True


@dataclass
class PomodoroSession:
    """A single pomodoro session record."""

    task_id: Optional[str] = None
    task_text: Optional[str] = None
    state: TimerState = TimerState.FOCUS
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    planned_minutes: int = 25
    actual_minutes: float = 0.0
    completed: bool = False
    interrupted: bool = False
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_text": self.task_text,
            "state": self.state.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "planned_minutes": self.planned_minutes,
            "actual_minutes": self.actual_minutes,
            "completed": self.completed,
            "interrupted": self.interrupted,
            "notes": self.notes,
        }


@dataclass
class PomodoroStats:
    """Aggregate pomodoro statistics."""

    total_sessions: int = 0
    completed_sessions: int = 0
    interrupted_sessions: int = 0
    total_focus_minutes: float = 0.0
    total_break_minutes: float = 0.0
    average_focus_minutes: float = 0.0
    current_streak: int = 0
    best_streak: int = 0
    sessions_today: int = 0
    focus_minutes_today: float = 0.0


class PomodoroTimer:
    """Manages pomodoro timer state and session history."""

    def __init__(
        self, config: Optional[PomodoroConfig] = None, data_dir: Optional[Path] = None, *, strict: bool = False
    ):
        self.config = config or PomodoroConfig()
        self.data_dir = data_dir or Path.home() / ".todo"
        self.history_file = self.data_dir / "pomodoro_history.json"
        self.state = TimerState.IDLE
        self.current_session: Optional[PomodoroSession] = None
        self.session_count = 0  # sessions completed in current cycle
        self.history: List[PomodoroSession] = []
        self._paused_from: Optional[TimerState] = None
        self._paused_at: Optional[datetime] = None
        self._paused_for = timedelta()
        self._load_history(strict=strict)
        self._refresh_count()

    def _refresh_count(self):
        self.session_count = sum(s.state == TimerState.FOCUS and s.completed for s in self.history)

    def _elapsed(self, now: datetime) -> float:
        if not self.current_session or not self.current_session.started_at:
            return 0
        span = (self._paused_at or now) - self.current_session.started_at - self._paused_for
        return max(0, span.total_seconds())

    def start_focus(self, task_id: Optional[str] = None, task_text: Optional[str] = None) -> PomodoroSession:
        """Start a focus session."""
        self.state = TimerState.FOCUS
        self.current_session = PomodoroSession(
            task_id=task_id,
            task_text=task_text,
            state=TimerState.FOCUS,
            started_at=datetime.now(),
            planned_minutes=self.config.focus_minutes,
        )
        return self.current_session

    def start_break(self) -> PomodoroSession:
        """Start a break (short or long based on session count)."""
        if self.session_count > 0 and self.session_count % self.config.sessions_before_long_break == 0:
            self.state = TimerState.LONG_BREAK
            minutes = self.config.long_break_minutes
        else:
            self.state = TimerState.SHORT_BREAK
            minutes = self.config.short_break_minutes

        self.current_session = PomodoroSession(
            state=self.state,
            started_at=datetime.now(),
            planned_minutes=minutes,
        )
        return self.current_session

    def complete_session(self) -> Optional[PomodoroSession]:
        return self._finish(completed=True)

    def interrupt_session(self) -> Optional[PomodoroSession]:
        return self._finish(completed=False)

    def _finish(self, *, completed: bool) -> Optional[PomodoroSession]:
        session = self.current_session
        if session is None:
            return None
        session.ended_at = datetime.now()
        session.completed = completed
        session.interrupted = not completed
        session.actual_minutes = self._elapsed(session.ended_at) / 60
        self._append_session(session)
        self._refresh_count()
        self.current_session = None
        self._paused_from = self._paused_at = None
        self._paused_for = timedelta()
        self.state = TimerState.IDLE
        return session

    def pause(self):
        """Pause the current session."""
        if self.state in (TimerState.FOCUS, TimerState.SHORT_BREAK, TimerState.LONG_BREAK):
            self._paused_at = datetime.now()
            self._paused_from = self.state
            self.state = TimerState.PAUSED

    def resume(self):
        """Resume a paused session."""
        if self.state == TimerState.PAUSED and self._paused_from is not None:
            if self._paused_at:
                self._paused_for += datetime.now() - self._paused_at
            self._paused_at = None
            self.state = self._paused_from
            self._paused_from = None

    def get_stats(self, days: int = 7) -> PomodoroStats:
        """Calculate pomodoro statistics."""
        stats = PomodoroStats()
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        start = today_start - timedelta(days=max(1, days) - 1)
        tomorrow = today_start + timedelta(days=1)
        streak = 0
        best_streak = 0

        for session in self.history:
            recorded = session.started_at
            if recorded and recorded.tzinfo:
                recorded = recorded.astimezone().replace(tzinfo=None)
            if not recorded or not start <= recorded < tomorrow:
                continue
            if session.state == TimerState.FOCUS:
                stats.total_sessions += 1
                if session.completed:
                    stats.completed_sessions += 1
                    stats.total_focus_minutes += session.actual_minutes
                    streak += 1
                    best_streak = max(best_streak, streak)
                else:
                    stats.interrupted_sessions += 1
                    streak = 0

                if recorded >= today_start:
                    stats.sessions_today += 1
                    if session.completed:
                        stats.focus_minutes_today += session.actual_minutes
            elif session.state in (TimerState.SHORT_BREAK, TimerState.LONG_BREAK):
                if session.completed:
                    stats.total_break_minutes += session.actual_minutes

        stats.current_streak = streak
        stats.best_streak = best_streak
        if stats.completed_sessions > 0:
            stats.average_focus_minutes = stats.total_focus_minutes / stats.completed_sessions

        return stats

    def get_remaining_seconds(self) -> float:
        """Get seconds remaining in current session."""
        if not self.current_session or not self.current_session.started_at:
            return 0
        elapsed = self._elapsed(datetime.now())
        total = self.current_session.planned_minutes * 60
        return max(0, total - elapsed)

    def _load_history(self, *, strict=False):
        """Load session history from file."""
        self.history = []
        if self.history_file.exists() or self.history_file.is_symlink():
            try:
                raw, _ = read_regular(self.history_file, PROJECT_BYTES)
                data = json.loads(raw.decode("utf-8"))
                validate_display(data)
                if not isinstance(data, list):
                    raise ValueError("Expected an array of sessions.")
                for item in data:
                    session = PomodoroSession(
                        task_id=item.get("task_id"),
                        task_text=item.get("task_text"),
                        state=TimerState(item.get("state", "focus")),
                        planned_minutes=item.get("planned_minutes", 25),
                        actual_minutes=item.get("actual_minutes", 0),
                        completed=item.get("completed", False),
                        interrupted=item.get("interrupted", False),
                        notes=item.get("notes", ""),
                    )
                    if item.get("started_at"):
                        session.started_at = datetime.fromisoformat(item["started_at"])
                    if item.get("ended_at"):
                        session.ended_at = datetime.fromisoformat(item["ended_at"])
                    self.history.append(session)
            except (ValueError, TypeError, OSError, AttributeError, ValidationError, RecursionError) as exc:
                self.history = []
                if strict:
                    raise StorageError(f"Could not load timer history at {self.history_file}: {exc}") from exc

    def _append_session(self, session):
        """Only lock while recording. Other timers can run concurrently."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        try:
            lock = Path(str(self.history_file) + ".lock")
            require_regular(lock, missing=True)
            with FileLock(str(lock), timeout=5):
                self._load_history(strict=True)
                self.history.append(session)
                serialized = json.dumps([s.to_dict() for s in self.history], indent=2)
                if len(serialized.encode()) > PROJECT_BYTES:
                    raise StorageError("Archive timer history before starting another session.")
                write_text_atomic(self.history_file, serialized)
        except (ValueError, OSError) as exc:
            raise StorageError("Cannot safely record timer history.") from exc
        except Timeout as exc:
            raise StorageError("Timer history is busy.") from exc
