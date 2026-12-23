"""The four suggestions use the same budget and dependency rules on each display."""
from datetime import datetime, timedelta, timezone

import pytest
from click.testing import CliRunner

from todo_cli.application import task_reports
from todo_cli.domain import Todo, TodoStatus

NOW = datetime(2026, 12, 23, 10, tzinfo=timezone(timedelta(hours=-6)))


def examples():
    return [
        Todo(1, "Too long", time_estimate=26),
        Todo(2, "Available", time_estimate=45, time_spent=20, depends_on=[8], energy_level="low"),
        Todo(3, "Blocked", status=TodoStatus.BLOCKED),
        Todo(4, "Missing requirement", depends_on=[20]),
        Todo(5, "Starts tomorrow", start_date=NOW + timedelta(days=1)),
        Todo(6, "Later", defer_until=NOW + timedelta(seconds=5)),
        Todo(7, "No estimate", pinned=True),
        Todo(8, "Done elsewhere", project="home", completed=True),
        Todo(9, "Cancelled", status=TodoStatus.CANCELLED),
        Todo(10, "Archived", archived=True),
        Todo(11, "Waiting", depends_on=[1]),
        Todo(12, "Past estimate", time_spent=32, time_estimate=20, energy_level="high"),
    ]


def test_budget_filters_and_prerequisites_across_projects():
    rows = examples()
    def matches(**kwargs):
        return [item.id for item in task_reports.what_fits(rows, now=NOW, project="inbox", **kwargs)]
    assert matches(minutes=25) == [7, 2, 12]
    assert matches(minutes=25, energy="low") == [2]
    assert matches(minutes=24, energy="low") == []
    assert matches(minutes=5, energy="high") == [12]
    assert matches(minutes=30) == [7, 1, 2, 12]
    rows.append(Todo(13, "More"))
    assert len(matches(minutes=30)) == 4
    assert task_reports.remaining(rows[6]) is None
    assert task_reports.remaining(rows[-2]) == 0


@pytest.mark.parametrize("minutes,energy", [(0, "any"), (181, "low"), (35, "none")])
def test_rejects_invalid_inputs(minutes, energy):
    with pytest.raises(ValueError):
        task_reports.what_fits([], minutes=minutes, energy=energy)


def test_cli_returns_only_fitting_tasks(monkeypatch):
    from todo_cli.cli import tasks
    monkeypatch.setattr(tasks, "_tasks", lambda: examples())
    result = CliRunner().invoke(tasks.fits, ["25", "--energy", "low", "-p", "inbox"])
    assert result.exit_code == 0 and "Available" in result.output and "25 min" in result.output
    assert "Too long" not in result.output


def test_week_starts_tomorrow_and_resolves_external_dependencies():
    rows = [
        Todo(1, "Today", due_date=NOW),
        Todo(2, "Waiting", due_date=NOW + timedelta(days=1), depends_on=[8], time_estimate=30, time_spent=12),
        Todo(3, "Available", due_date=NOW + timedelta(days=1), depends_on=[9]),
        Todo(4, "Blocked", due_date=NOW + timedelta(days=1), status=TodoStatus.BLOCKED, depends_on=[8]),
        Todo(5, "Seventh", due_date=NOW + timedelta(days=7), time_estimate=45, time_spent=60),
        Todo(6, "Eighth", due_date=NOW + timedelta(days=8)),
        Todo(7, "Archived", due_date=NOW + timedelta(days=1), archived=True),
        Todo(8, "Other project", project="home"),
        Todo(9, "Done elsewhere", project="home", completed=True),
    ]
    full = task_reports.week_ahead(rows, NOW.date())
    assert full[0] == {"day": "2026-12-24", "open": 3, "minutes": 18, "blocked": 2, "unestimated": 2}
    assert full[-1] == {"day": "2026-12-30", "open": 1, "minutes": 0, "blocked": 0, "unestimated": 0}
    assert sum(day["open"] for day in full) == 4
    assert task_reports.week_ahead(rows[:7], NOW.date(), workspace=rows) == full
    assert task_reports.week_ahead(rows[2:3], NOW.date(), workspace=rows)[0]["blocked"] == 0


def test_tui_week_labels_match_the_selected_day():
    from datetime import date
    from todo_cli.tui.studio import week_choices

    today = date.today()
    days = week_choices([])
    assert len(days) == 7
    for index, (key, title, _) in enumerate(days, 1):
        day = today + timedelta(days=index)
        assert key == "day:" + day.isoformat()
        assert title.startswith(day.strftime("%a %d %b"))
