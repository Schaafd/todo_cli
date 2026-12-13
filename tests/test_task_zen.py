"""The terminal and the phone share the same Markdown and local wall-clock contract."""

from datetime import date, datetime, timedelta

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.domain.schedule import extract_schedule, next_due, parse_clock, read_schedule, set_schedule
from todo_cli.domain.todo import Todo
from todo_cli.presentation import agenda_key, plain_task, task_line
from todo_cli.tui.changes import move_to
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


@pytest.mark.parametrize("text", ["25:00", "4:72", "13 am", "0 pm", "16"])
def test_bad_times(text):
    with pytest.raises(ValueError):
        parse_clock(text)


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
