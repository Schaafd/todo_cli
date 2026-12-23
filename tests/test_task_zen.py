"""The terminal and the phone share the same Markdown and local wall-clock contract."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import ValidationError
from todo_cli.domain import Project, parser, schedule
from todo_cli.domain.order import LIMIT, ORDER, SPACE, manual_key, reordered
from todo_cli.domain.schedule import extract_schedule, next_due, parse_clock, read_schedule, set_schedule
from todo_cli.domain.todo import Todo
from todo_cli.presentation import agenda_key, plain_task, task_line
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage
from todo_cli.tui.app import TodoDashboardApp
from todo_cli.tui.changes import move_to, reorder_tasks
from todo_cli.zen import profile


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Pay all my bills tomorrow at 4 pm", ("Pay all my bills tomorrow", "16:00", 0)),
        ("Call tomorrow at 4:10 p.m., remind me 30 minutes before", ("Call tomorrow", "16:10", 30)),
        ("Read on Friday at noon a day before", ("Read on Friday", "12:00", 1440)),
        ("Bake at midnight", ("Bake", "00:00", 0)),
        ("Read at 16:15 remind 2 hours ahead", ("Read", "16:15", 120)),
        ("Mail tomorrow", ("Mail tomorrow", None, None)),
        ("Get there on time", ("Get there on time", None, None)),
    ],
)
def test_parse_clock_and_alarm(text, expected):
    assert extract_schedule(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Read at five pm and 6pm",
        "Read at four sixty pm",
        "Read tomorrow twenty-five minutes before",
        "Ship in thirty minutes at two pm",
    ],
)
def test_spoken_schedules_reject_conflicts_and_invalid_offsets(text):
    with pytest.raises(ValueError):
        schedule.extract_deadline(text)


@pytest.mark.parametrize("text", ["25:00", "4:72", "13 am", "0 pm", "16"])
def test_bad_times(text):
    with pytest.raises(ValueError):
        parse_clock(text)


@pytest.mark.parametrize(
    "example",
    json.loads((Path(__file__).resolve().parent / "fixtures/SharedPhrases.json").read_text()),
    ids=lambda example: example["input"],
)
def test_shared_iphone_phrases(example, monkeypatch):
    """Both Capture.parse and the CLI see the same Saturday at local noon."""

    class FixedTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 12, 12).astimezone(tz)

    monkeypatch.setattr(parser, "datetime", FixedTime)
    monkeypatch.setattr(schedule, "datetime", FixedTime)
    task, errors = parser.NaturalLanguageParser(ConfigModel()).parse(example["input"])
    assert not errors
    assert task.text == example["title"]
    assert (task.due_date and task.due_date.date().isoformat()) == example["day"]
    assert task.due_time == example["clock"]
    assert task.alert_minutes == example["minutes"]


def test_elapsed_delay_across_clock_change():
    now = datetime(2027, 3, 14, 1, 50, tzinfo=ZoneInfo("America/Chicago"))
    title, due, clock, lead = schedule.extract_deadline("Check oven in 15 minutes", now)
    assert title == "Check oven" and due.date() == now.date() and clock == "03:05" and lead == 0
    with pytest.raises(ValueError, match="delay"):
        schedule.extract_deadline("Pick up in 15 minutes at 4 pm", now)


def test_future_clock_and_untimed_fallback():
    now = datetime(2026, 12, 12, 14, 30)
    assert next_due("14:29", now).day == 13
    assert next_due("16:00", now).day == 12
    untimed = Todo(id=1, text="All day", project="studio", due_date=now)
    timed = Todo(id=2, text="Camera", project="studio", due_date=now, custom_fields={"foo": "kept"})
    set_schedule(timed, "4 pm", 30)
    assert agenda_key(timed) < agenda_key(untimed)
    assert "16:00" in task_line(timed, 80).plain and "remind 30m" in plain_task(timed)
    assert read_schedule(Todo.from_dict(timed.to_dict())) == ("16:00", 30)
    move_to(timed, "today")
    assert read_schedule(timed) == ("16:00", 30)
    move_to(timed, "backlog")
    assert timed.custom_fields == {"foo": "kept"}


def test_shared_profile_and_edits(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "Task Zen"
    (root / "projects").mkdir(parents=True)
    config = profile(root)
    runner = CliRunner()

    def run(*args, ok=True):
        response = runner.invoke(main, ["--config", str(config), "--plain", *args])
        assert (response.exit_code == 0) == ok, response.output
        return response.output

    run("add", "Pay all my bills tomorrow at 4 pm")
    output = run("list")
    assert "Pay all my bills " in output
    assert "tomorrow at" not in output and "16:00" in output and "remind on-time" in output
    assert (date.today() + timedelta(days=1)).isoformat() in output
    run("edit", "1", "--at", "4:15 pm", "--remind", "30m")
    assert "16:15 · remind 30m" in run("list")
    run("edit", "1", "--due", "today")
    assert "16:15 · remind 30m" in run("list")
    run("edit", "1", "--remind", "none")
    assert "remind" not in run("list")
    run("edit", "1", "--due", "none")
    assert "zenDueTime" not in run("list", "--json")
    run("edit", "1", "--remind", "1h", ok=False)
    run("quick", "Literal tomorrow at 4 pm", "--due", "Friday", "--at", "noon", "--remind", "1d")
    assert "Literal tomorrow at 4 pm" in run("list")
    assert "12:00 · remind 1d" in run("list")
    assert not (tmp_path / ".todo").exists()


def test_no_fallback_if_icloud_offline_or_profile_redirected(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "My projects"
    with pytest.raises(ValueError):
        profile(root)
    pages = root / "projects"
    pages.mkdir(parents=True)
    placeholder = pages / ".trial.md.icloud"
    placeholder.touch()
    with pytest.raises(ValueError, match="Keep Downloaded"):
        profile(root)
    placeholder.unlink()
    config = profile(root)
    config.write_text("data_dir: ~/.todo\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no longer points"):
        profile(root)
    assert not (tmp_path / ".todo").exists()


def test_manual_order_rebalances_dense_ranks_in_one_undo(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "plans"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    rows = [
        Todo(id=i, text=f"Row {i}", project=name, custom_fields={ORDER: 8 + i})
        for i, name in enumerate(["studio", "home", "studio"], 1)
    ]
    storage.save_project(Project(name="studio"), [rows[0], rows[2]])
    storage.save_project(Project(name="home"), [rows[1]])
    ordered = sorted(storage.get_all_todos(), key=manual_key)
    assert reordered(ordered, 0, -1) == []
    reorder_tasks(storage, ordered, 2, -1)
    assert [t.id for t in sorted(storage.get_all_todos(), key=manual_key)] == [1, 3, 2]
    with pytest.raises(ValidationError, match="changed"):
        reorder_tasks(storage, ordered, 0, 1)
    OperationHistory(config).undo_last(storage)
    assert [manual_key(t) for t in sorted(storage.get_all_todos(), key=manual_key)] == [(9, 1), (10, 2), (11, 3)]
    for invalid in (False, "4", LIMIT + 1):
        assert manual_key(Todo(id=1, text="One", custom_fields={ORDER: invalid})) == (SPACE, 1)


@pytest.mark.asyncio
async def test_dashboard_shift_arrows_reorder_manual_list_and_undo(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "plans"), backup_dir=str(tmp_path / "backups"))
    storage = Storage(config)
    storage.save_project(Project(name="inbox"), [Todo(id=i, text=f"Task {i}") for i in (1, 2, 3)])
    app = TodoDashboardApp(config=config, storage=storage)
    async with app.run_test(size=(90, 27)) as pilot:
        await pilot.press("1", "s", "s", "s", "s", "home")
        assert app.sort_name == "Manual"
        await pilot.press("shift+down")
        assert [t.id for t in app.listing.rows] == [2, 1, 3]
        assert app.listing.selected.id == 1
        await pilot.press("u")
        assert [t.id for t in app.listing.rows] == [1, 2, 3]
        await pilot.press("end", "shift+up")
        assert [t.id for t in app.listing.rows] == [1, 3, 2]
