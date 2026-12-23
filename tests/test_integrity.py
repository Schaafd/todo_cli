"""Real files and commands. All writes go to per-test temporary directories."""

import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import StorageError
from todo_cli.domain import Project, Todo, TodoStatus
from todo_cli.domain.parser import NaturalLanguageParser, SmartDateParser
from todo_cli.storage import Storage


@pytest.fixture
def store(isolated_cli_config):
    return Storage(ConfigModel.from_yaml(isolated_cli_config[0].read_text()))


@pytest.fixture
def invoke(isolated_cli_config):
    def run(*args, **kwargs):
        return CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), *args], **kwargs)

    return run


def test_project_preserves_task_details_and_original_completion_time(store):
    when = datetime(2024, 3, 10, 14, 35, tzinfo=timezone(timedelta(hours=-5)))
    item = Todo(
        id=41,
        text="Email jane+build@example.org @literal [PINNED] ~low",
        created=when - timedelta(days=3),
        modified=when,
        completed=True,
        completed_date=when,
        description="First line\nSecond line",
        notes=["a reminder", "two\nlines"],
        url="https://example.org/#a",
        files=["with, comma"],
        custom_fields={"key": "value -->"},
        time_spent=12,
        time_estimate=45,
        context=["custom-context"],
        tags=["work", "user-test"],
        start_date=when,
        due_date=when,
        scheduled_date=when,
        energy_level="high",
        location="Main Office",
        depends_on=[22],
        blocks=[77],
        recurrence="weekly:friday",
        assignees=["sam-j"],
        archived=True,
    )
    store.save_project(Project("inbox"), [item])
    restored = store.get_todo(41)
    assert restored.to_dict() == item.to_dict()
    assert restored.modified == when


def test_inline_markdown_edits_remain_authoritative(store):
    store.save_project(Project("inbox"), [Todo(1, "Before", tags=["urgent"], due_date=datetime(2026, 1, 2))])
    path = store.config.get_project_path("inbox")
    path.write_text(
        path.read_text()
        .replace("Before", "After")
        .replace("[ ]", "[x]")
        .replace("@urgent", "@client-x")
        .replace("!2026-01-02", "!2027-04-11")
    )
    item = store.get_todo(1)
    assert (item.text, item.tags, item.completed, item.due_date.date()) == (
        "After",
        ["client-x"],
        True,
        date(2027, 4, 11),
    )


def test_legacy_details_and_missing_ids(store):
    store.config.get_project_path("work").write_text(
        "---\nname: work\n---\n- [ ] Email joe@example.org @work @my-team\n"
        "  - More info\n  - Note: Read me\n  - Estimate: 20m\n  - URL: https://example.org\n"
        "- [ ] Later <!-- id:1 -->\n"
    )
    a, b = store.load_project("work")[1]
    assert a.id != b.id == 1
    assert (a.text, a.tags, a.context) == ("Email joe@example.org", ["my-team"], ["work"])
    assert (a.description, a.notes, a.time_estimate, a.url) == ("More info", ["Read me"], 20, "https://example.org")


def test_due_day_is_local_and_excludes_cancelled_and_archived():
    today = datetime.combine(date.today(), datetime.min.time(), timezone.utc)
    assert not Todo(1, "Today", due_date=today).is_overdue()
    assert Todo(2, "Late", due_date=today - timedelta(days=1)).is_overdue()
    assert not Todo(3, "Closed", due_date=today - timedelta(days=2), status=TodoStatus.CANCELLED).is_overdue()
    assert not Todo(4, "Old", due_date=today - timedelta(days=2), archived=True).is_overdue()


def test_date_rollover_clamps_to_last_day():
    assert SmartDateParser()._add_months(datetime(2024, 1, 31), 1) == datetime(2024, 2, 29)


def test_parser_preserves_addresses_and_url_fragments(store):
    p = NaturalLanguageParser(store.config)
    task, errors = p.parse("Email a+b@example.org https://example.org/p?q=2&x=3#frag @dev tomorrow")
    assert not errors
    assert (task.text, task.url, task.tags) == ("Email a+b@example.org", "https://example.org/p?q=2&x=3#frag", ["dev"])
    assert task.due_date.date() == date.today() + timedelta(days=1)


def test_explicit_dates_do_not_swallow_each_other(store):
    task, errors = NaturalLanguageParser(store.config).parse("Restart site start today due tomorrow est:15min")
    assert not errors
    assert task.text == "Restart site"
    assert task.start_date.date() == date.today()
    assert task.due_date.date() == date.today() + timedelta(days=1)
    assert task.time_estimate == 15


def test_adding_across_projects_assigns_unique_ids(store, invoke):
    assert invoke("add", "One #work").exit_code == 0
    assert invoke("quick", "Two").exit_code == 0
    assert invoke("add", "Three").exit_code == 0
    assert sorted(t.id for t in store.get_all_todos()) == [1, 2, 3]


def test_ambiguous_id_cannot_change_wrong_project(store, invoke):
    for name in ("a", "b"):
        store.save_project(Project(name), [Todo(1, name, project=name)])
    attempt = invoke("done", "1")
    assert attempt.exit_code == 1 and "multiple projects" in attempt.output
    assert not any(t.completed for t in store.get_all_todos())
    assert invoke("done", "1", "-p", "b").exit_code == 0
    assert store.get_todo(1, "b").completed


def test_bulk_move_keeps_every_task_and_undo_restores_batch(store, invoke):
    store.save_project(Project("inbox"), [Todo(1, "One"), Todo(2, "Two")])
    result = invoke("bulk", "project", "1", "2", "--project", "work", "--confirm")
    assert result.exit_code == 0, result.output
    assert {t.text for t in store.load_project("work")[1]} == {"One", "Two"}
    assert not store.load_project("inbox")[1]
    assert invoke("undo").exit_code == 0
    assert {t.id for t in store.load_project("inbox")[1]} == {1, 2}
    assert not store.load_project("work")[1]


def test_failed_move_preserves_original_task(store, invoke, monkeypatch):
    store.save_project(Project("inbox"), [Todo(4, "Keep me")])
    original = Storage._write_text_atomic

    def fail_at_target(self, path, content):
        if path.name == "work.md":
            raise OSError("disk full")
        original(self, path, content)

    monkeypatch.setattr(Storage, "_write_text_atomic", fail_at_target)
    assert invoke("edit", "4", "-p", "work").exit_code == 1
    assert store.get_todo(4, "inbox").text == "Keep me"


def test_undo_does_not_clobber_manual_change(store, invoke):
    assert invoke("add", "Original").exit_code == 0
    path = store.config.get_project_path("inbox")
    path.write_text(path.read_text().replace("Original", "From another app"))
    assert invoke("undo").exit_code == 1
    assert store.get_todo(1).text == "From another app"


def test_pin_is_undoable(store, invoke):
    assert invoke("quick", "Keep me").exit_code == 0
    assert invoke("pin", "1").exit_code == 0
    assert invoke("undo").exit_code == 0
    assert not store.get_todo(1).pinned


def test_invalid_project_metadata_cannot_redirect_writes(store):
    store.config.get_project_path("one").write_text("---\nname: two\n---\n- [ ] Important")
    with pytest.raises(StorageError):
        store.load_project("one")


def test_concurrent_cli_capture_respects_config_and_writes_each_task_once(store, isolated_cli_config):
    command = [sys.executable, "-c", "from todo_cli.cli import main; main()", "--config", str(isolated_cli_config[0])]
    jobs = [
        subprocess.Popen([*command, "quick", f"Capture {i}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for i in range(6)
    ]
    for job in jobs:
        out, err = job.communicate(timeout=25)
        assert job.returncode == 0, (out, err)
    tasks = store.get_all_todos()
    assert sorted(t.id for t in tasks) == list(range(1, 7))
    assert {t.text for t in tasks} == {f"Capture {i}" for i in range(6)}
    for _ in range(6):
        assert subprocess.run([*command, "undo"], capture_output=True).returncode == 0
    assert store.get_all_todos() == []
    assert not os.path.exists(os.path.join(os.environ["HOME"], ".todo", "projects", "inbox.md"))


def test_project_retains_handwritten_markdown_and_yaml_across_changes_and_restore(store, invoke):
    path = store.config.get_project_path("press")
    path.write_text(
        "---\nname: press\nlabel: handmade\n---\n# Press\n\n## Reference\nKeep this table\n"
        "|Run|Sheets|\n|---|---|\n|A|10|\n\n```markdown\n- [ ] Example only\n```\n"
        "## Active Tasks\n- [ ] Print <!-- id:1 -->\n\nA separate note.\n"
    )
    assert invoke("quick", "Proof", "-p", "press").exit_code == 0
    assert invoke("backup", "create", "--name", "paper").exit_code == 0
    assert invoke("done", "1").exit_code == 0
    assert invoke("backup", "restore", "paper", "--force").exit_code == 0
    result = path.read_text()
    for token in ("label: handmade", "Keep this table", "|A|10|", "Example only", "A separate note.", "## Reference"):
        assert result.count(token) == 1, token
    assert {t.text for t in store.get_all_todos()} == {"Print", "Proof"}


def test_plain_checklist_and_legacy_timestamps_remain_stable(store, invoke):
    path = store.config.get_project_path("press")
    path.write_text("# Press\n- [X] Done\n- [ ] Write\n")
    first = store.get_all_todos()
    assert [t.completed for t in first] == [True, False]
    assert first == store.get_all_todos()
    assert invoke("quick", "More", "-p", "press").exit_code == 0
    assert len(store.get_all_todos()) == 3
    assert store.get_todo(1).completed_date == first[0].completed_date


def test_project_description_with_checkbox_examples_is_not_a_task(store):
    project = Project("drafts", description="Directions\n- [ ] Explain this format")
    store.save_project(project, [Todo(1, "Review", project="drafts")])
    assert [t.text for t in store.get_all_todos()] == ["Review"]
