"""A nonblocking focus timer for the lifetime of a local stdio connection."""

import asyncio
import math
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import uuid4

from ..access import device_state
from ..config import ConfigModel
from ..core.errors import StorageError, ValidationError
from ..domain import Todo
from ..services.pomodoro import PomodoroConfig, PomodoroTimer, TimerState
from .task_tools import Data, check_workspace


class LocalFocus:
    def __init__(self, config: ConfigModel) -> None:
        self.config = config
        self.timer: PomodoroTimer | None = None
        self.session_id: str | None = None
        self.handle: asyncio.TimerHandle | None = None
        self.unsaved = False

    def _load(self) -> PomodoroTimer:
        check_workspace(self.config)
        options = PomodoroConfig(
            focus_minutes=self.config.pomodoro_focus_minutes,
            short_break_minutes=self.config.pomodoro_short_break_minutes,
            long_break_minutes=self.config.pomodoro_long_break_minutes,
            sessions_before_long_break=self.config.pomodoro_sessions_before_long_break,
        )
        if (
            min(
                options.focus_minutes,
                options.short_break_minutes,
                options.long_break_minutes,
                options.sessions_before_long_break,
            )
            < 1
        ):
            raise ValidationError("Focus durations and break intervals must be positive.")
        try:
            return PomodoroTimer(options, device_state(self.config), strict=True)
        except StorageError as error:
            raise ValidationError("Check the local focus history before proceeding.") from error

    def history(self, days: int, limit: int) -> Data:
        timer = self._load()
        today = datetime.now().date()
        start = today - timedelta(days=days - 1)
        recent = []
        for session in reversed(timer.history):
            if session.started_at and start <= session.started_at.astimezone().date() <= today:
                recent.append(session.to_dict())
                if len(recent) == limit:
                    break
        return {"stats": asdict(timer.get_stats(days)), "recent": recent}

    def status(self) -> Data:
        if not self.timer or not self.timer.current_session:
            return {"state": "idle"}
        session = self.timer.current_session
        return {
            "session_id": self.session_id,
            "state": self.timer.state.value,
            "kind": session.state.value,
            "task_id": session.task_id,
            "planned_minutes": session.planned_minutes,
            "remaining_seconds": math.ceil(self.timer.get_remaining_seconds()),
            "save_pending": self.unsaved,
        }

    def start(self, task: Todo | None, minutes: int | None, kind: Literal["focus", "break"]) -> Data:
        if self.timer:
            raise ValidationError("A timer is already active. Use focus_status first.")
        timer = self._load()
        if kind == "break":
            if task is not None:
                raise ValidationError("Breaks do not take a task ID.")
            if minutes:
                timer.config.short_break_minutes = timer.config.long_break_minutes = minutes
            timer.start_break()
        else:
            if task and not task.is_open():
                raise ValidationError("Select an open task.")
            if minutes:
                timer.config.focus_minutes = minutes
            timer.start_focus(str(task.id) if task else None, task.text if task else None)
        self.timer = timer
        self.session_id = uuid4().hex
        self._schedule()
        return self.status()

    def _schedule(self) -> None:
        if self.handle:
            self.handle.cancel()
            self.handle = None
        if self.timer and self.timer.state != TimerState.PAUSED:
            self.handle = asyncio.get_running_loop().call_later(self.timer.get_remaining_seconds(), self._elapsed)

    def _elapsed(self) -> None:
        if self.timer and self.session_id and self.timer.state != TimerState.PAUSED:
            if self.timer.get_remaining_seconds() > 0:
                self._schedule()
                return
            try:
                self.control(self.session_id, "finish")
            except (StorageError, ValidationError, OSError):
                # Do not drop the session or log a workspace path. A client
                # can retry the same finish after restoring write access.
                self.timer.pause()
                self.unsaved = True

    def control(self, session_id: str, action: Literal["pause", "resume", "finish", "interrupt"]) -> Data:
        if not self.timer or self.session_id != session_id:
            raise ValidationError("There is no matching active timer on this connection.")
        if action in ("pause", "resume"):
            if self.unsaved:
                raise ValidationError("Retry finish to save the elapsed session.")
            if action == "pause":
                self.timer.pause()
            else:
                self.timer.resume()
            self._schedule()
            return self.status()
        check_workspace(self.config)
        session = self.timer.complete_session() if action == "finish" else self.timer.interrupt_session()
        self.timer = None
        self.session_id = None
        self.unsaved = False
        self._schedule()
        return {"state": "idle", "saved": session.to_dict() if session else None}
