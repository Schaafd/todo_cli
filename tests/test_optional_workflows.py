"""Exercise optional components without external services or real accounts."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from todo_cli.services.dashboard import Dashboard, DashboardManager, Widget, WidgetSize, WidgetType
from todo_cli.sync.app_sync_models import AppSyncConfig, AppSyncProvider, ConflictType, SyncMapping
from todo_cli.sync.providers.apple_reminders_adapter import AppleRemindersAdapter, AppleScriptInterface
from todo_cli.sync.sync_engine import Change, ChangeType, ConflictDetector


@pytest.mark.parametrize("zone", [None, timezone.utc])
def test_dashboard_freshness_for_persisted_widgets(isolated_cli_config, zone):
    dashboard = Dashboard("sample", "Sample")
    manager = DashboardManager()
    widget = Widget("count", "Count", WidgetType.METRIC, WidgetSize.SMALL, "todo_metrics")
    dashboard.add_widget(widget)
    widget.last_updated = datetime.now(zone) - timedelta(hours=26)
    assert any("stale" in item for item in manager.get_dashboard_insights(dashboard))
    widget.last_updated = datetime.now(zone)
    assert not any("stale" in item for item in manager.get_dashboard_insights(dashboard))


@pytest.mark.parametrize(
    "left,right,expected",
    [
        (ChangeType.DELETED, ChangeType.MODIFIED, ConflictType.DELETED_LOCAL),
        (ChangeType.MODIFIED, ChangeType.DELETED, ConflictType.DELETED_REMOTE),
        (ChangeType.MODIFIED, ChangeType.MODIFIED, ConflictType.MODIFIED_BOTH),
        (ChangeType.DELETED, ChangeType.DELETED, None),
    ],
)
def test_one_conflict_per_mapping_has_both_identifiers(left, right, expected):
    provider = AppSyncProvider.TODOIST
    mapping = SyncMapping(5, "external", provider, datetime.now(timezone.utc), "previous")
    local = Change(left, 5, {"text": ("Before", "Here")})
    remote = Change(right, "external", {"text": ("Before", "There")})
    conflicts = ConflictDetector().detect_conflicts([local], [remote], {5: mapping})
    if expected is None:
        assert not conflicts
        return
    assert len(conflicts) == 1
    conflict = conflicts[0]
    assert (conflict.todo_id, conflict.external_id, conflict.conflict_type) == (5, "external", expected)


def test_native_reminders_maps_string_dates_without_contacting_reminders():
    with patch("subprocess.run", side_effect=AssertionError("No native calls while mapping")):
        adapter = AppleRemindersAdapter(AppSyncConfig(provider=AppSyncProvider.APPLE_REMINDERS))
        row = {"id": "abc1", "name": "Read chapter", "due_date": "January 15, 2025 at 3:30:00 PM"}
        task = adapter.map_external_to_todo(row)
        assert task.due_date.date().isoformat() == "2025-01-15"
        assert type(adapter.apple_script) is AppleScriptInterface


@pytest.mark.asyncio
async def test_native_reminders_cannot_claim_success_after_access_failure():
    adapter = AppleRemindersAdapter(AppSyncConfig(provider=AppSyncProvider.APPLE_REMINDERS))
    with patch.object(AppleScriptInterface, "run_script", side_effect=OSError("Unavailable")):
        assert await adapter.test_connection() is False


def test_sync_uses_real_local_timestamp_when_remote_omits_one():
    from todo_cli.domain import Todo
    from todo_cli.sync.app_sync_models import ConflictStrategy, ExternalTodoItem, SyncConflict
    from todo_cli.sync.sync_engine import ChangeDetector, ConflictResolver

    provider = AppSyncProvider.TODOIST
    earlier = datetime.now(timezone.utc) - timedelta(days=2)
    mapping = SyncMapping(5, "remote", provider, earlier, "same")
    local = Todo(id=5, text="Newer")
    assert ChangeDetector()._detect_field_changes(mapping, local)["last_modified"] == (earlier, local.modified)
    conflict = SyncConflict(5, "remote", provider, ConflictType.MODIFIED_BOTH)
    item = ExternalTodoItem("remote", provider, title="Earlier", created_at=earlier)
    resolution = ConflictResolver().resolve_conflict(conflict, ConflictStrategy.NEWEST_WINS, local, item)
    assert resolution["action"] == "keep_local"


def test_dashboard_plugin_sees_the_current_profile(isolated_cli_config):
    from todo_cli.config import load_config
    from todo_cli.domain import Todo
    from todo_cli.services.plugins import PluginManager, SampleDashboardPlugin
    from todo_cli.storage import Storage

    Storage(load_config(isolated_cli_config[0])).add_todo(Todo(id=1, text="A sample", project="press"))
    manager = PluginManager()
    assert [t.text for t in manager.api.get_todos()] == ["A sample"]
    assert SampleDashboardPlugin(manager.api).initialize()
    assert "custom_metric" in manager.dashboard_manager.data_sources


@pytest.mark.parametrize("entry", ["voice", "legacy"])
def test_optional_capture_shares_ids_and_undo(entry, isolated_cli_config, monkeypatch):
    from click.testing import CliRunner

    from todo_cli.cli import legacy, tasks
    from todo_cli.config import load_config
    from todo_cli.services import voice_input as voice
    from todo_cli.storage import Storage

    path = isolated_cli_config[0]
    runner = CliRunner()

    def run(command, *args):
        result = runner.invoke(command, ["--config", str(path), *args], input="y\n")
        assert result.exit_code == 0, (result.output, result.exception)
        return result.output

    run(tasks.main, "quick", "Existing", "-p", "studio")
    title = "Review layout #press @print due tomorrow"
    if entry == "legacy":
        run(legacy.main, "add", title)
        assert str(path) in run(legacy.main, "info")
    else:
        result = voice.TranscriptionResult(title, 0.9, "en", 4.0)
        monkeypatch.setattr(voice.AudioRecorder, "is_available", lambda self: True)
        monkeypatch.setattr(voice.LocalTranscriber, "is_available", lambda self: True)
        monkeypatch.setattr(voice.VoiceToTask, "record_and_transcribe", lambda self, **kwargs: result)
        run(tasks.main, "voice", "add")

    storage = Storage(load_config(path))
    task = storage.get_todo(2)
    assert task and (task.text, task.project, task.tags) == ("Review layout", "press", ["print"])
    assert storage.get_todo(1).text == "Existing"
    run(tasks.main, "undo")
    assert storage.get_todo(2) is None and storage.get_todo(1).text == "Existing"


def test_zero_provider_rate_does_not_wait_forever():
    from todo_cli.sync.app_sync_adapter import RateLimiter

    with pytest.raises(ValueError):
        RateLimiter(0)
