"""Interoperable file formats. Use local, synthetic tasks only."""

import csv
import io
import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from icalendar import Calendar

from todo_cli.domain import Todo, TodoStatus
from todo_cli.domain.schedule import read_schedule, set_schedule
from todo_cli.services.export import ExportFormat, ExportManager

DUE = datetime(2027, 4, 12, tzinfo=UTC)


def item():
    row = Todo(1, "=Model", project="studio", due_date=DUE, tags=["news", "blue"],
               notes=["one; two", "three"], description="  +A", status=TodoStatus.BLOCKED,
               url="https://example.com", pinned=True, custom_fields={"appToken": "private"})
    set_schedule(row, "16:00", 30)
    return row


@pytest.mark.parametrize(("fmt", "sep"), [(ExportFormat.CSV, ","), (ExportFormat.TSV, "\t")])
def test_spreadsheet_quotes_every_trigger_and_keeps_times(fmt, sep):
    exporter = ExportManager()
    rows = []
    for char in "=+-@＝＋－＠":
        row = item()
        row.text = f"   {char}Model"
        rows.append(row)
    text = exporter.export_todos(rows, fmt, include_metadata=True)
    values = list(csv.DictReader(io.StringIO(text), delimiter=sep))
    assert len(rows) == len(values)
    for task, cells in zip(rows, values):
        assert cells["text"] == "\t" + task.text
        assert cells["description"] == "\t  +A"
        assert cells["taskzen_csv"] == "1"
        assert json.loads(cells["notes"]) == task.notes
        assert cells["due_time"] == "16:00" and cells["reminder_minutes"] == "30"
    assert "appToken" not in text


def test_ical_reminder_is_relative_to_due():
    report = ExportManager().export_todos([item()], ExportFormat.ICAL)
    calendar = Calendar.from_ical(report)
    task = calendar.walk("VTODO")[0]
    assert task.decoded("due") == datetime(2027, 4, 12, 16)
    assert task["X-TASK-ZEN-PROJECT"] == "studio"
    assert task["X-TASK-ZEN-BLOCKED"] == "TRUE"
    alert = task.walk("VALARM")[0]
    assert alert.decoded("trigger") == timedelta(minutes=-30)
    assert alert["trigger"].params["RELATED"] == "END"


@pytest.mark.parametrize("ext", ["csv", "tsv", "md", "ics", "json", "txt"])
def test_shared_round_trip_preserves_fields(ext, tmp_path):
    from todo_cli.application import transfer

    task = item()
    task.notes.append("Two\nlines and a backslash \\")
    raw = transfer.checklist([task], plain=ext == "txt") if ext in {"md", "txt"} else ExportManager().export_todos(
        [task], ExportFormat.ICAL if ext == "ics" else ExportFormat(ext), include_metadata=True)
    path = tmp_path / f"Study.{ext}"
    path.write_text(raw)
    restored, = transfer.read(path)
    assert restored.text == task.text and restored.status == task.status
    assert "appToken" not in restored.custom_fields
    if ext != "txt":
        assert restored.project == task.project and restored.pinned
        assert restored.due_date.date() == DUE.date()
        assert restored.notes == task.notes and restored.tags == task.tags
        assert read_schedule(restored) == ("16:00", 30)


@pytest.mark.parametrize("doc", [
    '{"todos":[{"text":"OK"},{"title":"X","project":"../secret"}]}',
    '[{"text":"a","text":"b"}]', '[{"text":"First","id":1},{"text":"Second","id":1}]',
    '[{"title":"test","due":"2027-06-31"}]', '[{"title":"test","reminder":30}]',
    '[{"title":"bad","description":"\\u001b[0m"}]', '[{"title":"bad","progress":1e10000}]',
])
def test_reject_unsafe_or_ambiguous_rows(tmp_path, doc):
    from todo_cli.application import transfer
    from todo_cli.core.errors import ValidationError

    file = tmp_path / "tasks.json"
    file.write_text(doc)
    with pytest.raises(ValidationError):
        transfer.read(file)


def test_cli_import_preserves_steps_or_flattens_on_request(isolated_cli_config):
    from click.testing import CliRunner

    from todo_cli.cli.tasks import main
    from todo_cli.config import ConfigModel
    from todo_cli.storage import Storage

    path, root, backups = isolated_cli_config
    file = root.parent / "in.json"
    file.write_text(json.dumps([{"text": "Main", "id": 1}, {"title": "Step", "id": 2, "parent": 1}]))
    args = ["--config", str(path), "import", str(file)]
    runner = CliRunner()
    store = Storage(ConfigModel(data_dir=str(root), backup_dir=str(backups)))
    preview = runner.invoke(main, args, prog_name="todo-zen")
    assert preview.exit_code == 0 and not store.get_all_todos()
    nested = runner.invoke(main, [*args, "--apply"], prog_name="todo-zen")
    assert nested.exit_code == 0, nested.output
    assert sorted(t.text for t in store.get_all_todos() if t.parent_id) == ["Step"]
    assert runner.invoke(main, args[:2] + ["undo"], prog_name="todo-zen").exit_code == 0
    assert not store.get_all_todos()
    for _ in range(2):
        saved = runner.invoke(main, [*args, "--flatten", "--apply"], prog_name="todo-zen")
        assert saved.exit_code == 0, saved.output
        assert [t.parent_id for t in store.get_all_todos()] == [None, None]
    # Undo stays on this device and in the same profile, outside the shared task directory.
    assert not (root / "operation_history.json").exists()
    undone = runner.invoke(main, args[:2] + ["undo"], prog_name="todo-zen")
    assert undone.exit_code == 0, undone.output
    assert not store.get_all_todos()


def test_fresh_relationships_and_stale_formatting(isolated_cli_config):
    from click.testing import CliRunner

    from todo_cli.application.writing import TITLE, applying, valid_runs
    from todo_cli.cli.tasks import main
    from todo_cli.config import ConfigModel
    from todo_cli.storage import Storage

    path, root, backups = isolated_cli_config
    file = root.parent / "tasks.json"
    file.write_text(json.dumps([
        {"text": "Main 🌱 task", "id": 10, "files": ["/unrelated"], "custom_fields": {"token": "not imported"}},
        {"title": "Step", "id": 11, "parent": 10, "depends_on": [10], "depends_on_other": 2},
    ]))
    args = ["--config", str(path)]
    runner = CliRunner()
    store = Storage(ConfigModel(data_dir=str(root), backup_dir=str(backups)))
    result = runner.invoke(main, [*args, "import", str(file), "--apply"])
    assert result.exit_code == 0, result.output
    parent, step = store.get_all_todos()
    assert parent.id == 1 and parent.children == parent.blocks == [2]
    assert step.parent_id == 1 and step.depends_on == [1]
    assert not parent.files and "token" not in parent.custom_fields
    assert runner.invoke(main, [*args, "style", "1", "bold", "--phrase", "task"]).exit_code == 0
    meta = store.get_all_todos()[0].custom_fields[TITLE]
    assert meta["runs"] == [[8, 4, 1]]
    assert valid_runs(parent.text, meta) == [(7, 11, 1)]
    assert not valid_runs("another text", meta)
    assert not valid_runs(parent.text, {**meta, "runs": [[6, 1, 2]]})
    assert applying(parent.text, meta, "bold", 7, 11) is None


def test_event_only_includes_title_and_default_time_and_is_exclusive(tmp_path):
    from todo_cli.application import handoff

    current = datetime(2027, 3, 15, 10, 40).astimezone()
    original = Todo(1, "Tea with Sam", description="Private reflections", time_estimate=40, time_spent=10)
    filename = tmp_path / "meeting.ics"
    ticket = handoff.event(original, now=current)
    handoff.create_copy(filename, ticket)
    record, = Calendar.from_ical(filename.read_bytes()).walk("VEVENT")
    assert str(record["SUMMARY"]) == original.text
    assert record.decoded("dtstart") == current.replace(hour=11, minute=0)
    assert record.decoded("dtend") == current.replace(hour=11, minute=30)
    assert b"Private" not in filename.read_bytes()
    with pytest.raises(FileExistsError):
        handoff.create_copy(filename, "Don't replace a calendar")
    assert "Tea with Sam" in filename.read_text()
    assert filename.stat().st_mode & 0o077 == 0
    target = tmp_path / "placeholder.ics"
    target.symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        handoff.create_copy(target, ticket)
    assert not (tmp_path / "missing").exists()


@pytest.mark.parametrize(("zone", "instant", "expected"), [
    ("Asia/Kathmandu", "2027-01-10T06:15:00Z", "2027-01-10T06:45:00Z"),
    ("Pacific/Chatham", "2027-01-10T09:59:50Z", "2027-01-10T10:15:00Z"),
    ("Australia/Eucla", "2027-06-10T15:14:59Z", "2027-06-10T15:15:00Z"),
    ("America/Chicago", "2027-03-14T07:59:00Z", "2027-03-14T08:00:00Z"),
    ("America/Chicago", "2027-11-07T06:59:00Z", "2027-11-07T07:00:00Z"),
    ("America/Chicago", "2027-11-07T07:29:00Z", "2027-11-07T07:30:00Z"),
    ("Australia/Lord_Howe", "2027-04-03T14:59:50Z", "2027-04-03T15:00:00Z"),
])
def test_event_rounds_on_the_local_clock_across_dst_and_quarter_offsets(zone, instant, expected):
    from todo_cli.application import handoff

    now = datetime.fromisoformat(instant).replace(microsecond=250_000)
    start = handoff.next_half_hour(now.astimezone(ZoneInfo(zone)))
    assert start == datetime.fromisoformat(expected)
    assert start.astimezone(ZoneInfo(zone)).minute in (0, 30)
    assert now < start <= now + timedelta(minutes=30)


@pytest.mark.parametrize(("zone", "wall", "resolved"), [
    ("America/Chicago", "2027-03-14T02:30", "2027-03-14T08:00Z"),
    ("America/Chicago", "2027-11-07T01:30", "2027-11-07T06:30Z"),
    ("Australia/Lord_Howe", "2027-10-03T02:15", "2027-10-02T15:30Z"),
    ("Australia/Lord_Howe", "2027-04-04T01:45", "2027-04-03T14:45Z"),
    ("Pacific/Chatham", "2027-09-26T03:05", "2027-09-25T14:00Z"),
])
def test_first_available_clock_time_when_clocks_jump_or_repeat(zone, wall, resolved):
    from todo_cli.domain.schedule import local_instant

    assert local_instant(datetime.fromisoformat(wall), ZoneInfo(zone)) == datetime.fromisoformat(resolved)


def test_corrupt_clock_digits_do_not_make_calendar_export_fail():
    from todo_cli.application import handoff

    task = item()
    task.custom_fields["zenDueTime"] = "1٢:3٤"
    assert read_schedule(task) == (None, None)
    assert "VEVENT" in handoff.event(task)


def test_event_prefers_scheduled_day_and_task_time(tmp_path):
    from todo_cli.application import handoff

    original = item()
    original.scheduled_date = DUE - timedelta(days=2)
    calendar = Calendar.from_ical(handoff.event(original, now=datetime(2027, 3, 1).astimezone()))
    record, = calendar.walk("VEVENT")
    assert record.decoded("dtstart").astimezone().replace(tzinfo=None) == datetime(2027, 4, 10, 16, 0)
    assert len(list(calendar.walk("VTODO"))) == 0


def test_written_event_works_from_command_line_without_a_calendar_account(isolated_cli_config, tmp_path):
    from click.testing import CliRunner

    from todo_cli.cli.tasks import main

    runner = CliRunner()
    args = ["--config", str(isolated_cli_config[0])]
    assert runner.invoke(main, args + ["quick", "Review"]).exit_code == 0
    output = tmp_path / "review.ics"
    result = runner.invoke(main, args + ["calendar", "event", "1", "-o", str(output)])
    assert not result.exit_code, result.output
    assert str(Calendar.from_ical(output.read_bytes()).walk("VEVENT")[0]["SUMMARY"]) == "Review"
