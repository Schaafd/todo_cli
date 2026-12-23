"""Tests across CLI invocations and the Markdown/YAML boundary."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.domain.recurring import RecurrenceParser, RecurringTaskManager


@pytest.fixture
def run(isolated_cli_config):
    def invoke(*args):
        return CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), *args])

    return invoke


def rows(run):
    return {item["id"]: item for item in json.loads(run("list", "--all", "--json").output)}


def test_generate_is_repeatable_across_processes_and_inclusive(run, isolated_cli_config, monkeypatch):
    from todo_cli.services.notifications import NotificationManager

    monkeypatch.setattr(NotificationManager, "send_recurring_notification", lambda *args: None, raising=False)
    tomorrow = (datetime.now() + timedelta(days=1)).date().isoformat()
    assert run("recurring", "create", "Bill", "daily", "--end-date", tomorrow).exit_code == 0
    assert run("recurring", "create", "Pay", "daily", "-p", "home", "--max-occurrences", "2").exit_code == 0
    path = isolated_cli_config[1] / "recurring_tasks.yaml"
    initial = path.read_bytes()
    assert run("recurring", "generate", "--days", "4", "--dry-run").exit_code == 0
    assert path.read_bytes() == initial and not rows(run)
    assert run("recurring", "generate", "--days", "4").exit_code == 0
    once = rows(run)
    assert sorted(t["text"] for t in once.values()) == ["Bill", "Pay", "Pay"]
    assert len({t["parent_recurring_id"] for t in once.values()}) == 2
    assert path.read_bytes() != initial
    assert run("recurring", "generate", "--days", "4").exit_code == 0
    assert rows(run) == once


@pytest.mark.parametrize(
    "args",
    [
        ("create", "Bad", "every 0 days"),
        ("create", "Bad", "monthly on the 32nd"),
        ("create", "Bad", "daily", "--end-date", "bad"),
        ("create", "Bad", "daily", "--max-occurrences", "0"),
        ("pause", "unknown"),
        ("generate", "--days", "-1"),
    ],
)
def test_invalid_recurring_input_never_persists(run, isolated_cli_config, args):
    assert run("recurring", *args).exit_code != 0
    assert not (isolated_cli_config[1] / "recurring_tasks.yaml").exists()


def test_corrupt_schedule_blocks_replacement(run, isolated_cli_config):
    path = isolated_cli_config[1] / "recurring_tasks.yaml"
    path.write_text("recurring_tasks: [invalid")
    result = run("recurring", "create", "Pay", "daily")
    assert result.exit_code != 0 and "recurring_tasks.yaml" in result.output
    assert path.read_text() == "recurring_tasks: [invalid"


def test_recurring_calendar_edges(tmp_path):
    manager = RecurringTaskManager(str(tmp_path))
    leap = datetime(2024, 2, 29, 9, tzinfo=timezone.utc)
    assert manager.calculate_next_occurrence(leap, RecurrenceParser.parse("yearly")) == leap.replace(year=2025, day=28)
    assert manager.calculate_next_occurrence(leap, RecurrenceParser.parse("monthly on the 31st")) == leap.replace(
        month=3, day=31
    )


@pytest.mark.parametrize("project", ["inbox", "other"])
def test_dependencies_are_two_way_with_grouped_undo(run, project):
    assert run("quick", "Finish").exit_code == 0
    assert run("quick", "Start", "-p", project).exit_code == 0
    assert run("dep", "add", "1", "2").exit_code == 0
    assert rows(run)[2]["blocks"] == [1]
    assert rows(run)[1]["depends_on"] == [2]
    assert run("dep", "add", "2", "1").exit_code != 0
    assert run("dep", "check", "-p", "inbox").exit_code == 0
    assert run("delete", "2", "--yes").exit_code != 0
    assert run("dep", "unblock", "1", "--force").exit_code == 0
    assert rows(run)[2]["completed"]
    assert run("undo").exit_code == 0 and not rows(run)[2]["completed"]
    assert run("dep", "remove", "1", "2").exit_code == 0
    assert rows(run)[1]["depends_on"] == rows(run)[2]["blocks"] == []
    assert run("undo").exit_code == 0
    assert rows(run)[1]["depends_on"] == [2] and rows(run)[2]["blocks"] == [1]
    assert run("undo").exit_code == 0
    assert rows(run)[1]["depends_on"] == rows(run)[2]["blocks"] == []
