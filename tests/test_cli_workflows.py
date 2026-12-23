"""Cross-module CLI regressions using local temporary data only."""

import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main


@pytest.fixture
def run(isolated_cli_config):
    def invoke(*args, **kwargs):
        return CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), *args], **kwargs)

    return invoke


@pytest.mark.parametrize("action", ["install", "uninstall"])
def test_completion_never_clobbers_another_file(run, tmp_path, action):
    path = tmp_path / "important file"
    path.write_text("my settings")
    result = run("completion", action, "--shell", "zsh", "--path", str(path))
    assert result.exit_code != 0
    assert "refus" in result.output.lower()
    assert path.read_text() == "my settings"


def test_interactive_add_rejects_preview_flags_before_any_writes(run):
    for flag in ("--dry-run", "--suggest"):
        result = run("add", "--interactive", flag)
        assert result.exit_code == 2 and "--interactive" in result.output
    assert json.loads(run("list", "--json").output) == []


def test_tui_requires_a_terminal(isolated_cli_config):
    proc = subprocess.run(
        [sys.executable, "-c", "from todo_cli.cli import main; main()", "tui"],
        env={**os.environ, "HOME": str(isolated_cli_config[1])},
        text=True,
        input="",
        capture_output=True,
        timeout=3,
    )
    assert proc.returncode != 0 and "todo list" in proc.stderr


@pytest.mark.parametrize(
    "args,expected",
    [
        (["recommend"], "Review"),
        (["analytics", "projects"], "studio"),
        (["analytics", "projects", "--all"], "studio"),
        (["analytics", "projects", "--project", "studio"], "studio"),
        (["analytics", "time", "--heatmap"], "0.00"),
        (["analytics", "dashboard", "--list"], "dashboard"),
    ],
)
def test_reports_run_on_real_markdown(run, args, expected):
    assert run("quick", "Proof", "-p", "studio").exit_code == 0
    assert run("done", "1").exit_code == 0
    assert run("add", "Review due today", "-p", "studio").exit_code == 0
    result = run(*args)
    assert result.exit_code == 0, result.output
    assert "Error" not in result.output and expected.lower() in result.output.lower(), result.output


def test_analytics_exports_are_real_reports(run, tmp_path):
    assert run("add", "Review due today", "-p", "studio").exit_code == 0
    dest = tmp_path / "report.json"
    result = run("analytics", "export", "all", "-o", str(dest))
    assert result.exit_code == 0 and dest.exists(), result.output
    report = json.loads(dest.read_text())
    assert "studio" in report["projects"]
    assert report["time_tracking"]["total_work_hours"] == 0
    overview = run("analytics", "overview", "--format", "csv")
    assert overview.exit_code == 0 and "metric" in next(csv.reader(overview.output.splitlines())), overview.output
    assert run("analytics", "export", "all", "-o", str(tmp_path)).exit_code != 0


def test_due_notifications_work_with_date_only_markdown_and_aware_history(run):
    from todo_cli.config import get_config
    from todo_cli.services.notifications import NotificationPreferences, NotificationScheduler
    from todo_cli.storage import Storage

    for day in ("yesterday", "today"):
        assert run("add", f"Plan due {day}").exit_code == 0
    _, todos = Storage(get_config()).load_project("inbox")
    scheduler = NotificationScheduler(NotificationPreferences(desktop_enabled=False, due_soon_hours=25))
    overdue = scheduler.create_overdue_notifications(todos)
    soon = scheduler.create_due_soon_notifications(todos)
    assert [n.todo_id for n in overdue] == [1]
    assert [n.todo_id for n in soon] == [2]
    for notice in overdue + soon:
        notice.sent_at = datetime.now().astimezone()
        scheduler.history.append(notice)
    assert scheduler.create_overdue_notifications(todos) == []
    assert scheduler.create_due_soon_notifications(todos) == []


def test_time_analytics_filters_and_groups_late_entries(run):
    from todo_cli.services.time_tracking import TimeEntry, TimeTracker

    run("list")
    tracker = TimeTracker()
    yesterday = (datetime.now().astimezone() - timedelta(days=1)).replace(hour=12, minute=0)
    tracker.entries = [
        TimeEntry(id=str(i), project=name, start_time=yesterday, end_time=yesterday + timedelta(hours=1), tags=[tag])
        for i, (name, tag) in enumerate([("work", "book"), ("other", "book"), ("work", "cover")])
    ]
    tracker._save_entries()
    result = run("analytics", "time", "--period", "yesterday", "--project", "work", "--tag", "book", "--heatmap")
    assert result.exit_code == 0 and "1.00 hours" in result.output, result.output
    assert "other" not in result.output and "cover" not in result.output


def test_custom_dashboard_by_name(run):
    result = run("analytics", "dashboard", "--name", "Focus", "--create", input="done\n")
    assert result.exit_code == 0 and "Error" not in result.output
    assert "Focus" in run("analytics", "dashboard", "--list").output
    shown = run("analytics", "dashboard", "--name", "Focus")
    assert shown.exit_code == 0 and "Focus" in shown.output
    assert run("analytics", "dashboard", "--name", "missing").exit_code != 0


def test_demo_creation_and_clear_are_reversible_and_cannot_delete_a_real_tag(run):
    assert run("quick", "Real task", "--tag", "_demo").exit_code == 0
    assert run("demo", "populate", "-n", "20", "--seed", "9", "-y").exit_code == 0

    def rows():
        return json.loads(run("list", "--json", "--all", "-l", "0").stdout)

    assert len(rows()) == 21
    assert run("demo", "clear", "-y").exit_code == 0
    assert [row["text"] for row in rows()] == ["Real task"]
    assert run("undo").exit_code == 0 and len(rows()) == 21
    assert run("undo").exit_code == 0 and len(rows()) == 1


def test_analytics_all_time_empty_data_and_overwrite_guards(run, tmp_path):
    for args in [(), ("--timeframe", "all")]:
        result = run("analytics", "overview", "-f", "json", *args)
        assert result.exit_code == 0
        assert json.loads(result.stdout)["productivity_score"]["tasks_created"] == 0
    assert run("quick", "Report").exit_code == 0
    report = run("analytics", "overview", "-t", "all", "-f", "json")
    assert report.exit_code == 0 and json.loads(report.stdout)["productivity_score"]["tasks_created"] == 1
    dest = tmp_path / "existing"
    dest.write_text("Keep")
    for args in (("export", "all", "-o"), ("overview", "-e")):
        assert run("analytics", *args, str(dest)).exit_code != 0
        assert dest.read_text() == "Keep"
    assert run("analytics", "export", "all", "-o", str(dest), "--force").exit_code == 0


def test_all_time_covers_historical_records_and_due_day_is_inclusive(run):
    from datetime import timezone

    from todo_cli.domain import Todo
    from todo_cli.services.analytics import AnalyticsTimeframe, ProductivityAnalyzer

    assert run("list").exit_code == 0
    past = datetime(2015, 1, 2, tzinfo=timezone.utc)
    task = Todo(
        1, "Historic task", created=past, due_date=past, completed=True, completed_date=past + timedelta(hours=5)
    )
    report = ProductivityAnalyzer().analyze_productivity([task], AnalyticsTimeframe.ALL_TIME)
    assert report.start_date <= past
    assert report.productivity_score.tasks_completed == 1
    assert report.productivity_score.time_management_score == 100


def test_commands_report_missing_plugins_as_errors(run):
    assert run("analytics", "plugins", "enable", "missing").exit_code != 0
