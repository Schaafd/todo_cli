"""Reports must distinguish measurements from unavailable data."""

from datetime import datetime, timedelta, timezone

import pytest

from todo_cli.config import load_config
from todo_cli.domain import Todo
from todo_cli.services.analytics import AnalyticsTimeframe, ProductivityAnalyzer
from todo_cli.services.project_analytics import ProjectAnalyzer
from todo_cli.services.time_tracking import TimeAnalyzer, TimeEntry, TimeTracker
from todo_cli.storage import Storage


@pytest.fixture(autouse=True)
def profile(isolated_cli_config):
    return Storage(load_config(isolated_cli_config[0]))


def test_on_time_completion_is_not_counted_as_late_after_midnight():
    # UTC midnight is a date-only deadline. Compare the local calendar day.
    end = datetime.now().replace(hour=16, minute=0).astimezone()
    due = datetime.combine(end.date(), datetime.min.time(), tzinfo=timezone.utc)
    tasks = [Todo(id=i, text=f"Page {i}", due_date=due, completed=True, completed_date=end) for i in range(1, 7)]
    assert ProductivityAnalyzer()._identify_procrastination_pattern(tasks) is None


def test_daily_velocity_uses_one_day():
    end = datetime.now(timezone.utc).replace(hour=23, minute=0)
    tasks = [Todo(id=1, text="One", created=end, completed_date=end, completed=True)]
    report = ProductivityAnalyzer().analyze_productivity(tasks, AnalyticsTimeframe.DAILY, end)
    assert not any(i.title == "Low Task Velocity" for i in report.insights)


def test_missing_budget_quality_and_scope_are_not_made_up():
    summary = ProjectAnalyzer().generate_project_dashboard("work", [Todo(id=1, text="Start", project="work")])
    data = summary.health_score.to_dict()
    for field in ("quality_score", "resource_score", "scope_score", "budget_utilization", "on_time_percentage"):
        assert data[field] is None
    assert not any(risk.risk_type == "quality" for risk in summary.risks)
    assert "developer" not in summary.resource_allocation.allocation_by_role


def test_estimate_accuracy_compares_aggregated_time_to_completed_work(profile):
    start = datetime.now() - timedelta(hours=8)
    entries = []
    for task_id, estimate, durations in [(1, 60, [30, 30]), (2, 15, [30]), (3, 120, [60]), (4, None, [15])]:
        profile.add_todo(Todo(id=task_id, text="Example", time_estimate=estimate, project="work", completed=True))
        for minutes in durations:
            entries.append(
                TimeEntry(
                    id=str(len(entries)),
                    todo_id=task_id,
                    project="work",
                    start_time=start,
                    end_time=start + timedelta(minutes=minutes),
                )
            )
    result = TimeAnalyzer(TimeTracker())._analyze_estimation_accuracy(entries)
    assert result.total_tasks_with_estimates == 3
    assert result.accurate_estimates == result.underestimated_tasks == result.overestimated_tasks == 1
    assert result.accuracy_percentage == pytest.approx(100 / 3)
    assert result.median_estimation_error == pytest.approx(50)
