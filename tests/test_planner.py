"""Schedule previews must agree with the mobile day planner and retain every field."""

from datetime import UTC, date, datetime, timedelta

import pytest
from click.testing import CliRunner

from todo_cli.application.planner import Capacity, apply, plan
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import ValidationError
from todo_cli.domain import Priority, Project, Todo, TodoStatus
from todo_cli.domain.schedule import read_schedule, set_schedule
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage

FRIDAY = datetime(2026, 12, 18, 15)
TODAY = FRIDAY.date()


def day(delta):
    return datetime(2026, 12, 18, tzinfo=UTC) + timedelta(days=delta)


def test_dependencies_capacity_and_other_projects():
    rows = [
        Todo(1, "Urgent", due_date=day(-2), depends_on=[2], priority=Priority.CRITICAL),
        Todo(2, "Prerequisite", due_date=day(-1), time_estimate=5),
        Todo(3, "Reserve", project="other", due_date=day(3), scheduled_date=day(0)),
        Todo(4, "Done", completed=True, due_date=day(-2)),
        Todo(5, "No due date"),
    ]
    report = plan(rows, overdue=True, project="inbox", capacity=Capacity(1, 60, True), now=FRIDAY)
    assert [(m.task.id, m.target) for m in report.moves] == [(2, day(4).date()), (1, day(5).date())]
    assert report.moves[1].warnings and rows[0].due_date == day(-2)
    assert plan(rows, task_id=3, now=FRIDAY).moves[0].target == TODAY


def test_due_today_expired_clock_reminder_start_and_separate_work():
    late = Todo(1, "Call", due_date=day(0), scheduled_date=day(0))
    set_schedule(late, "14:00", 1440)
    rows = [late, Todo(2, "Today", due_date=day(0)), Todo(3, "Deferred", defer_until=day(6))]
    changes = plan(rows, overdue=True, now=FRIDAY).moves
    assert len(changes) == 1 and changes[0].target == day(2).date() and changes[0].move_work
    assert plan(rows, task_id=3, now=FRIDAY).moves[0].target == day(6).date()
    with pytest.raises(ValidationError):
        plan(rows, task_id=1, fixed=True, now=FRIDAY)
    planned = plan(rows, task_id=1, start=day(1).date(), fixed=True, now=FRIDAY)
    assert any("reminder" in note.lower() for note in planned.moves[0].warnings)
    late.scheduled_date = day(4)
    move = plan(rows, task_id=1, now=FRIDAY).moves[0]
    assert move.target == day(4).date() and not move.move_work


def test_large_chain_cycles_and_duplicates():
    rows = [Todo(n, str(n), depends_on=[n + 1] if n < 1100 else [], due_date=day(-1)) for n in range(1, 1101)]
    result = plan(rows, overdue=True, now=FRIDAY)
    assert len(result.moves) == 1100 and result.moves[0].task.id == 1100
    rows[-1].depends_on = [1]
    with pytest.raises(ValidationError):
        plan(rows, overdue=True, now=FRIDAY)
    with pytest.raises(ValidationError):
        plan([rows[0], rows[0]], task_id=1, now=FRIDAY)


def test_review_then_atomic_save_stale_plan_and_undo(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path))
    storage = Storage(config)
    late = Todo(1, "Call", due_date=day(-2), status=TodoStatus.BLOCKED, scheduled_date=day(-2))
    set_schedule(late, "18:00", 30)
    storage.save_project(Project("inbox"), [late])
    storage.save_project(Project("work"), [Todo(2, "Work", project="work", due_date=day(-1))])
    snapshot = plan(storage.get_all_todos(), overdue=True, now=FRIDAY)
    updated = storage.load_project("work")[1][0]
    updated.text = "Changed"
    storage.save_project(Project("work"), [updated])
    with pytest.raises(ValidationError):
        apply(storage, snapshot, now=FRIDAY)
    assert all(t.due_date.date() < TODAY for t in storage.get_all_todos())
    fresh = plan(storage.get_all_todos(), overdue=True, now=FRIDAY)
    with pytest.raises(ValidationError):
        apply(storage, fresh, now=FRIDAY + timedelta(days=1))
    assert apply(storage, fresh, now=FRIDAY) == 2
    row = storage.load_project("inbox")[1][0]
    assert read_schedule(row) == ("18:00", 30) and row.due_date == row.scheduled_date
    assert row.status == TodoStatus.BLOCKED
    OperationHistory(config).undo_last(storage)
    assert all(t.due_date.date() < TODAY for t in storage.get_all_todos())


def test_cli_preview_is_read_only_and_requires_explicit_scope(isolated_cli_config):
    cfg, data, backup = isolated_cli_config
    config = ConfigModel(data_dir=str(data), backup_dir=str(backup))
    yesterday = date.today() - timedelta(days=1)
    storage = Storage(config)
    storage.save_project(Project("inbox"), [Todo(1, "Dinner", due_date=datetime.combine(yesterday, datetime.min.time(), UTC))])
    runner = CliRunner()
    args = ["--config", str(cfg), "reschedule"]
    assert runner.invoke(main, args).exit_code
    assert runner.invoke(main, [*args, "1", "--overdue"]).exit_code
    preview = runner.invoke(main, [*args, "--overdue"])
    assert preview.exit_code == 0 and "Dinner" in preview.output
    assert storage.get_all_todos()[0].due_date.date() == yesterday
    saved = runner.invoke(main, [*args, "1", "--apply", "--weekdays"])
    assert saved.exit_code == 0, saved.output
    assert storage.get_all_todos()[0].due_date.date() >= date.today()


@pytest.fixture
def chicago_clock(monkeypatch):
    """Use the host zone rules in the same way as the packaged CLI."""
    import time

    if not hasattr(time, "tzset"):
        pytest.skip("This platform does not provide time.tzset")
    try:
        with monkeypatch.context() as env:
            env.setenv("TZ", "America/Chicago")
            time.tzset()
            yield
    finally:
        time.tzset()


def test_calendar_keeps_a_spring_gap_on_the_requested_day(chicago_clock):
    from icalendar import Calendar
    from todo_cli.application import handoff, planner, task_reports

    task = Todo(1, "Check the clock", due_date=datetime(2027, 3, 14, tzinfo=UTC))
    set_schedule(task, "02:30", 30)
    entry, = Calendar.from_ical(handoff.event(task, now=datetime(2027, 1, 1))).walk("VEVENT")
    assert entry.decoded("dtstart") == datetime(2027, 3, 14, 8, tzinfo=UTC)
    events = task_reports.agenda([task], date(2027, 3, 14), 1, 0, 10)["events"]
    assert [(item["kind"], item["time"]) for item in events] == [("alert", "01:30"), ("due", "03:00")]
    assert not planner.overdue_at(task, datetime(2027, 3, 14, 1, 59))
    assert planner.overdue_at(task, datetime(2027, 3, 14, 3))
    assert read_schedule(task) == ("02:30", 30)


def test_calendar_event_on_the_repeated_hour_uses_first_occurrence(chicago_clock):
    from icalendar import Calendar
    from todo_cli.application import handoff

    task = Todo(1, "Turn back the clocks", due_date=datetime(2027, 11, 7, tzinfo=UTC))
    set_schedule(task, "01:30", 0)
    entry, = Calendar.from_ical(handoff.event(task, now=datetime(2027, 6, 1))).walk("VEVENT")
    assert entry.decoded("dtstart") == datetime(2027, 11, 7, 6, 30, tzinfo=UTC)


@pytest.mark.parametrize(("month", "day", "lead"), [(3, 14, 1440), (11, 7, 1440), (11, 7, 10080)])
def test_apple_bridge_reads_calendar_day_presets_across_dst(chicago_clock, month, day, lead, monkeypatch):
    import json
    from todo_cli.sync.providers.apple_reminders_adapter import AppleScriptInterface

    due = datetime(2027, month, day, 16)
    alarm = due - timedelta(minutes=lead)
    record = ["Example", False, "sample", list(due.timetuple()[:6]), "", 5,
              list(alarm.timetuple()[:6]), [], [], []]
    bridge = AppleScriptInterface()
    monkeypatch.setattr(bridge, "run_script", lambda *_: json.dumps([record]))
    row, = bridge.get_reminders_in_list("Sample")
    assert row["clock"] == "16:00" and row["lead"] == lead


def test_apple_bridge_uses_explicit_local_alarm_fields_across_dst(chicago_clock):
    from todo_cli.sync.providers.apple_reminders_adapter import _clock_commands

    script, _ = _clock_commands(datetime(2027, 3, 14, tzinfo=UTC), "03:15", 120)
    assert "set time of zenAlarm to 900" in script
    assert "set time of zenDue to 11700" in script
    assert "set day of zenAlarm to 14" in script


def test_invalid_alert_never_partly_changes_the_clock():
    task = Todo(1, "Review", due_date=day(1))
    set_schedule(task, "12:00", 30)
    for lead in (False, 8, 5.0):
        with pytest.raises(ValueError):
            set_schedule(task, "14:00", lead)
        assert read_schedule(task) == ("12:00", 30)


def test_mac_script_does_not_send_an_alarm_in_the_wrong_repeated_hour(chicago_clock):
    from todo_cli.sync.providers.apple_reminders_adapter import AppleScriptError, _clock_commands

    due = datetime(2027, 11, 7, tzinfo=UTC)
    # 2:30 CST less one hour is the second 1:30. The bridge sends wall
    # components and would silently read it back as a two-hour lead.
    with pytest.raises(AppleScriptError, match="repeated hour"):
        _clock_commands(due, "02:30", 60)
    first, _ = _clock_commands(due, "02:30", 120)
    assert "set time of zenAlarm to 5400" in first
    with pytest.raises(AppleScriptError, match="valid local time"):
        _clock_commands(datetime(2027, 3, 14, tzinfo=UTC), "02:30", 0)
