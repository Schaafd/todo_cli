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
