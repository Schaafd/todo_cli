"""Preferences and integrations across command invocations, with local files only."""

import json

import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main


@pytest.fixture
def run(isolated_cli_config):
    def invoke(*args, config=isolated_cli_config[0]):
        return CliRunner().invoke(main, ["--config", str(config), *args])

    return invoke


def test_tag_and_context_workflows(run):
    assert run("quick", "Draft", "--tag", "first", "-p", "one").exit_code == 0
    assert run("quick", "Read", "--tag", "first", "-p", "two").exit_code == 0
    assert run("ctx", "add", "1", "office").exit_code == 0
    assert run("ctx", "add", "2", "home").exit_code == 0
    assert run("ctx", "set", "office").exit_code == 0
    assert "office" in run("ctx", "current").output
    view = run("ctx", "view")
    assert "Draft" in view.output and "Read" not in view.output
    assert run("tag", "add", "1", "@new").exit_code == 0
    assert run("tag", "rename", "first", "new").exit_code == 0
    assert [t["tags"] for t in json.loads(run("list", "--json").output)] == [["new"], ["new"]]
    assert run("undo").exit_code == 0
    assert [t["tags"] for t in json.loads(run("list", "--json").output)] == [["first", "new"], ["first"]]
    assert run("tag", "add", "1", "two words").exit_code != 0
    assert run("ctx", "add", "1", "../oops").exit_code != 0


def test_file_calendar_config_and_export_persist(run, tmp_path):
    path = tmp_path / "todos.ics"
    assert run("add", "Book flights due today").exit_code == 0
    args = ["calendar", "add", "--name", "Travel", "--type", "ical", "--path", str(path), "--sync", "export_only"]
    assert run(*args).exit_code == 0
    assert "Travel" in run("calendar", "list").output
    assert run(*args).exit_code != 0
    result = run("calendar", "sync", "--name", "Travel")
    assert result.exit_code == 0 and path.exists(), result.output
    assert "SUMMARY:Book flights" in path.read_text()
    assert run("calendar", "remove", "Travel").exit_code == 0
    assert "Travel" not in run("calendar", "list").output
    assert path.exists()
    assert run("calendar", "remove", "Travel").exit_code != 0
    assert run("calendar", "sync", "--name", "Travel").exit_code != 0


def test_calendar_import_is_idempotent_and_preserves_other_events(run, tmp_path):
    path = tmp_path / "input.ics"
    path.write_text(
        "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Sample//EN\nBEGIN:VEVENT\nUID:standup-100\n"
        "SUMMARY:Standup\nDTSTART;VALUE=DATE:20270203\nLOCATION:Studio\nEND:VEVENT\nEND:VCALENDAR\n"
    )
    assert run("calendar", "add", "--name", "File", "--type", "local_file", "--path", str(path)).exit_code == 0
    assert run("add", "Local due today").exit_code == 0
    for _ in range(2):
        result = run("calendar", "sync", "--name", "File")
        assert result.exit_code == 0, result.output
    data = json.loads(run("list", "--json").output)
    assert len(data) == 2
    imported = next(todo for todo in data if todo["text"] == "Standup")
    assert imported["due_date"].startswith("2027-02-03") and imported["location"] == "Studio"
    assert path.read_text().count("BEGIN:VEVENT") == 2 and "UID:standup-100" in path.read_text()


def test_calendar_export_refuses_to_overwrite_a_non_calendar(run, tmp_path):
    path = tmp_path / "unrelated.ics"
    path.write_text("keep this file")
    run("add", "Local due today")
    run("calendar", "add", "--name", "Keep", "--type", "ical", "--path", str(path), "--sync", "export_only")
    assert run("calendar", "sync", "--name", "Keep").exit_code != 0
    assert path.read_text() == "keep this file"


@pytest.mark.parametrize("side,chosen", [("todo", "Desk"), ("calendar", "Calendar")])
def test_manual_calendar_conflict_can_be_resolved_once(run, tmp_path, side, chosen):
    path = tmp_path / "studio.ics"
    assert (
        run(
            "calendar", "add", "--name", "Studio", "--type", "ical", "--path", str(path), "--conflicts", "manual"
        ).exit_code
        == 0
    )
    assert run("add", "Original due today").exit_code == 0
    args = ["calendar", "sync", "--name", "Studio"]
    assert run(*args).exit_code == 0
    assert run("edit", "1", "Desk").exit_code == 0
    path.write_text(path.read_text().replace("SUMMARY:Original", "SUMMARY:Calendar"))
    conflict = run(*args)
    assert conflict.exit_code != 0 and "--prefer" in conflict.output
    assert run("calendar", "sync", "--prefer", side).exit_code != 0
    assert "SUMMARY:Calendar" in path.read_text()
    assert json.loads(run("show", "1", "--json").output)["text"] == "Desk"
    assert run(*args, "--prefer", side).exit_code == 0
    assert f"SUMMARY:{chosen}" in path.read_text()
    assert json.loads(run("show", "1", "--json").output)["text"] == chosen
    assert run(*args).exit_code == 0
    assert run("edit", "1", "More").exit_code == 0
    path.write_text(path.read_text().replace(f"SUMMARY:{chosen}", "SUMMARY:Other"))
    assert run(*args).exit_code != 0


def test_local_sync_setup_push_and_pull(run, tmp_path):
    from todo_cli.config import ConfigModel

    shared = tmp_path / "shared"
    shared.mkdir()
    args = ["sync", "setup", "--provider", "local_file", "--path", str(shared), "--manual"]
    assert run(*args).exit_code == 0
    assert "local_file" in run("sync", "status").output
    assert run("quick", "Keep tags", "--tag", "review", "-p", "studio").exit_code == 0
    result = run("sync", "now", "-d", "push")
    assert result.exit_code == 0 and list(shared.glob("todos_*.json")), result.output
    other = tmp_path / "other.yaml"
    other.write_text(ConfigModel(data_dir=str(tmp_path / "second")).to_yaml())
    assert run(*args, config=other).exit_code == 0
    for _ in range(2):
        result = run("sync", "now", "-d", "pull", config=other)
        assert result.exit_code == 0, result.output
    assert json.loads(run("list", "--json", config=other).output) == json.loads(run("list", "--json").output)
    assert run("done", "1", config=other).exit_code == 0
    assert run("sync", "now", "-d", "push", config=other).exit_code == 0
    assert run("sync", "now", "-d", "pull").exit_code == 0
    assert json.loads(run("show", "1", "--json").output)["completed"]


def test_multiple_devices_cannot_replace_newer_work_with_an_older_copy(run, tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from todo_cli.sync.service import LocalFileAdapter

    folder = tmp_path / "shared"
    folder.mkdir()
    assert run("sync", "setup", "--provider", "local_file", "--path", str(folder)).exit_code == 0
    assert run("quick", "Local version").exit_code == 0
    original = json.loads(run("show", "1", "--json").output)
    filenames = ["todos_newest.json", "todos_older.json"]
    monkeypatch.setattr(LocalFileAdapter, "list_files", lambda self: filenames)
    for filename, text, offset in zip(filenames, ["Newest", "Stale"], [2, 1]):
        row = dict(original, text=text, modified=(datetime.now(timezone.utc) + timedelta(minutes=offset)).isoformat())
        (folder / filename).write_text(json.dumps({"todos": [row]}))
    result = run("sync", "now", "-d", "pull")
    assert result.exit_code == 0, result.output
    assert json.loads(run("show", "1", "--json").output)["text"] == "Newest"


def test_sync_keeps_old_open_tasks_and_recently_completed_work(run, isolated_cli_config, tmp_path):
    from datetime import datetime, timedelta, timezone

    from todo_cli.config import ConfigModel
    from todo_cli.domain import Todo
    from todo_cli.storage import Storage

    storage = Storage(ConfigModel.from_yaml(isolated_cli_config[0].read_text()))
    past = datetime.now(timezone.utc) - timedelta(days=200)
    storage.add_todo(Todo(0, "Old unfinished", created=past, modified=past))
    storage.add_todo(Todo(0, "Old finished today", created=past, modified=past))
    assert run("done", "2").exit_code == 0
    shared = tmp_path / "shared"
    assert run("sync", "setup", "--provider", "local_file", "--path", str(shared)).exit_code == 0
    assert run("sync", "now", "-d", "push").exit_code == 0
    rows = json.loads(next(shared.glob("todos_*.json")).read_text())["todos"]
    assert [item["id"] for item in rows] == [1, 2]


def test_manual_resolution_cannot_overwrite_newer_local_edit(run, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    assert run("quick", "Local").exit_code == 0
    assert (
        run("sync", "setup", "--provider", "local_file", "--path", str(shared), "--conflicts", "manual").exit_code == 0
    )
    original = json.loads(run("show", "1", "--json").output)
    (shared / "todos_device.json").write_text(json.dumps({"todos": [dict(original, text="Their edit")]}))
    assert run("sync", "now", "-d", "pull").exit_code != 0
    assert "Their edit" in run("sync", "conflicts").output
    assert run("edit", "1", "Changed since pull").exit_code == 0
    assert run("sync", "conflicts", "--resolve", "1", "--using", "remote").exit_code != 0
    assert json.loads(run("show", "1", "--json").output)["text"] == "Changed since pull"


def test_bad_device_file_rolls_back_pull(run, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    assert run("sync", "setup", "--provider", "local_file", "--path", str(shared)).exit_code == 0
    (shared / "todos_empty.json").write_text("")
    result = run("sync", "now", "-d", "pull")
    assert result.exit_code != 0 and "empty" in result.output


def test_git_sync_refreshes_before_listing_and_keeps_unrelated_work_out(run, tmp_path, monkeypatch):
    """A local filesystem-only Git origin. No account or network access."""
    import shutil
    import subprocess

    if not shutil.which("git"):
        pytest.skip("Git unavailable")
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Fixture")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Fixture")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "fixture@example.test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@example.test")

    def git(directory, *args):
        return subprocess.check_output(
            ["git", "-C", str(directory), *args], text=True, stderr=subprocess.STDOUT
        ).strip()

    git(tmp_path, "init", "--bare", "-b", "codex/sync-test", "origin")
    git(tmp_path, "clone", "origin", "publisher")
    publisher = tmp_path / "publisher"
    git(publisher, "commit", "--allow-empty", "-m", "Initialize test")
    git(publisher, "push", "-u", "origin", "HEAD")
    git(tmp_path, "clone", "origin", "reader")
    (publisher / "unrelated.txt").write_text("not for sync")
    git(publisher, "add", "unrelated.txt")
    assert run("sync", "setup", "--provider", "git", "--path", str(publisher)).exit_code == 0
    assert run("quick", "Check the press").exit_code == 0
    pushed = run("sync", "now", "-d", "push")
    assert pushed.exit_code == 0, pushed.output
    assert git(publisher, "diff", "--cached", "--name-only") == "unrelated.txt"
    assert "unrelated.txt" not in git(tmp_path / "origin", "ls-tree", "-r", "--name-only", "HEAD")
    second = tmp_path / "reader.yaml"
    second.write_text(f'data_dir: "{tmp_path}/receive"\n')
    assert run("sync", "setup", "--provider", "git", "--path", str(tmp_path / "reader"), config=second).exit_code == 0
    pull = run("sync", "now", "-d", "pull", config=second)
    assert pull.exit_code == 0, pull.output
    assert "Check the press" in run("list", config=second).output


def test_apple_calendar_uses_stable_ids_and_persists_real_imports(run, monkeypatch):
    from todo_cli.sync.calendar_integration import AppleCalendarAdapter

    # The native boundary is replaced. The test must never query a Mac calendar.
    monkeypatch.setattr(AppleCalendarAdapter, "is_available", lambda self: True)
    remote = {
        "original": {
            "uid": "original",
            "title": "Book studio",
            "start": "2027-03-09",
            "end": "2027-03-10",
            "modified": "2026-09-01T12:00:00Z",
            "allDay": True,
            "description": "Check <note>",
            "location": "Studio",
        }
    }
    calls = []

    def mock_exchange(self, command, changes=None):
        calls.append(command)
        if command == "read":
            return list(remote.values())
        results = []
        for record in changes:
            uid = record.get("uid") or f"native-{len(remote)}"
            row = {**record, "uid": uid, "modified": "2026-12-13T06:00:00Z"}
            remote[uid] = row
            results.append(row)
        return results

    monkeypatch.setattr(AppleCalendarAdapter, "exchange", mock_exchange, raising=False)
    # Guard against any call into the old script implementation.
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: pytest.fail("Unexpected native call"))
    assert run("calendar", "add", "--type", "apple_calendar", "--name", 'Test "Calendar"').exit_code == 0
    assert run("quick", 'Local "title"', "--due", "2030-02-01").exit_code == 0
    for _ in range(2):
        result = run("calendar", "sync")
        assert result.exit_code == 0, result.output
    assert calls.count("read") == 2 and calls.count("write") == 1
    assert len(remote) == 2
    rows = json.loads(run("list", "--json").stdout)
    assert len(rows) == 2 and any(row["text"] == "Book studio" for row in rows)
    assert run("edit", "1", "Changed").exit_code == 0
    assert run("calendar", "sync").exit_code == 0
    assert len(remote) == 2 and remote["native-1"]["title"] == "Changed"


def test_calendar_natural_dates_are_all_day_local_dates(run, tmp_path):
    from datetime import date, timedelta

    from icalendar import Calendar

    path = tmp_path / "all-day.ics"
    run("calendar", "add", "--name", "File", "--type", "ical", "--path", str(path))
    run("add", "Read proofs due tomorrow")
    assert run("calendar", "sync", "--name", "File").exit_code == 0
    (event,) = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
    assert event.decoded("dtstart") == date.today() + timedelta(days=1)
