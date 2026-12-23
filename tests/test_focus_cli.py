"""The CLI and timer should agree across launches and multiple profiles."""

import json
from datetime import datetime, timedelta

from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.services.pomodoro import PomodoroTimer, TimerState


def test_focus_uses_profile_and_validates_inputs(isolated_cli_config, monkeypatch):
    path, root, _ = isolated_cli_config

    def run(*args):
        return CliRunner().invoke(main, ["--config", str(path), *args], input="n\n")

    monkeypatch.setattr(PomodoroTimer, "get_remaining_seconds", lambda self: 0)
    assert run("quick", "Read [bold]notes[/bold]").exit_code == 0
    assert (
        run("focus", "config", "--focus-minutes", "40", "--short-break", "8", "--sessions-before-long", "2").exit_code
        == 0
    )
    session = run("focus", "start", "1")
    assert session.exit_code == 0 and "40-minute" in session.output and "[bold]notes" in session.output
    assert json.loads((root / "pomodoro_history.json").read_text())[0]["planned_minutes"] == 40
    assert run("focus", "start", "123").exit_code != 0
    assert run("focus", "start", "--duration", "-1").exit_code != 0
    assert run("focus", "config", "--sessions-before-long", "0").exit_code != 0
    assert run("focus", "break").exit_code == 0
    assert json.loads((root / "pomodoro_history.json").read_text())[1]["planned_minutes"] == 8


def test_focus_stats_dates_break_cycle_and_concurrent_sessions(tmp_path):
    t1 = PomodoroTimer(data_dir=tmp_path)
    t2 = PomodoroTimer(data_dir=tmp_path)
    t1.start_focus()
    t1.complete_session()
    t2.start_focus()
    t2.complete_session()
    for i in range(2):
        t = PomodoroTimer(data_dir=tmp_path)
        t.start_focus()
        t.complete_session()
    t = PomodoroTimer(data_dir=tmp_path)
    assert t.start_break().state == TimerState.LONG_BREAK
    assert len(t.history) == 4
    t.history[0].started_at = datetime.now() - timedelta(days=8)
    assert t.get_stats(days=7).total_sessions == 3
    assert t.get_stats(days=10).total_sessions == 4


def test_focus_pause_freezes_remaining_time(tmp_path, monkeypatch):
    from todo_cli.services import pomodoro

    class Clock(datetime):
        value = datetime.now()

        @classmethod
        def now(cls, tz=None):
            return cls.value

    monkeypatch.setattr(pomodoro, "datetime", Clock)
    timer = PomodoroTimer(data_dir=tmp_path)
    timer.start_focus()
    Clock.value += timedelta(minutes=3)
    timer.pause()
    Clock.value += timedelta(minutes=6)
    assert timer.get_remaining_seconds() == 22 * 60
    timer.resume()
    Clock.value += timedelta(minutes=2)
    assert timer.interrupt_session().actual_minutes == 5
