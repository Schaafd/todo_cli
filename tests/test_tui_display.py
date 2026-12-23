"""User-facing state, row feedback, dictation and safe view changes."""

import sys
from dataclasses import replace
from datetime import timedelta
from threading import Event
from types import SimpleNamespace

import pytest
from rich.cells import cell_len
from textual.widgets import Input, Select, Switch

from todo_cli.config import Config, ConfigModel
from todo_cli.domain import Project, Todo, TodoStatus
from todo_cli.domain.schedule import read_schedule
from todo_cli.storage import Storage
from todo_cli.tui.app import TodoDashboardApp, build_views
from todo_cli.tui.changes import change_one
from todo_cli.tui.effects import RowResponse
from todo_cli.tui.preferences import EFFECTS, DisplayOptions, DisplaySettings
from todo_cli.tui.speech import SpeakTask, capture
from todo_cli.utils.datetime import now_utc


@pytest.fixture
def dashboard(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "workspace"))
    storage = Storage(config)
    storage.save_project(Project("inbox"), [Todo(i, f"Proof {i}") for i in range(1, 4)])
    return TodoDashboardApp(config, storage)


@pytest.mark.asyncio
async def test_switch_panes_preserves_search_position_and_selection(dashboard):
    app = dashboard
    async with app.run_test(size=(146, 39)) as pilot:
        await pilot.press("/", "p", "enter", "j")
        target = app.listing.selected.id
        for side in ("Right", "Left"):
            await pilot.press("L")
            await pilot.pause()
            content = app.query_one("#content").region
            inspector = app.query_one("#inspector").region
            rail = app.query_one("#panels").region
            assert (content.x > inspector.x > rail.x) if side == "Right" else (content.x < inspector.x < rail.x)
            assert app.filter_text == "p" and app.listing.selected.id == target
            assert DisplayOptions.read(app.config).side == side
        await pilot.resize_terminal(52, 15)
        await pilot.pause()
        assert not app.query_one("#panels").display
        await pilot.resize_terminal(110, 30)
        await pilot.pause()
        assert app.query_one("#panels").region.x > app.query_one("#content").region.x
        assert app.listing.selected.id == target


@pytest.mark.asyncio
async def test_drag_cannot_land_on_a_different_task_after_reload(dashboard):
    app = dashboard
    async with app.run_test(size=(140, 35)) as pilot:
        await pilot.mouse_down("#tasks", offset=(2, 0))
        assert app.listing.drag_start and app.listing.selected.id == 1
        # A phone update replaces the visible row before the button is released.
        change_one(app.storage, "inbox", 1, "done")
        app.action_reload()
        assert app.listing.selected.id == 2
        await pilot.mouse_up("#view-blocked")
        assert app.listing.drag_start is None
        assert app.storage.get_todo(2).status == TodoStatus.PENDING
        # A new drag can still apply the same action to the intended row.
        await pilot.mouse_down("#tasks", offset=(2, 0))
        app.auto_reload()  # An unchanged row survives the regular refresh.
        await pilot.mouse_up("#view-blocked")
        assert app.storage.get_todo(2).status == TodoStatus.BLOCKED


@pytest.mark.asyncio
async def test_configure_responses_and_saved_action_undo(dashboard, monkeypatch, row_clock):
    app = dashboard
    rings = []
    monkeypatch.setattr(app, "bell", lambda: rings.append(True))
    async with app.run_test(size=(110, 33)) as pilot:
        await pilot.press("comma")
        assert isinstance(app.screen, DisplaySettings)
        app.screen.query_one("#blocked", Select).value = "Ash wash"
        app.screen.query_one("#speed-blocked", Select).value = "Unhurried"
        app.screen.query_one("#bell-blocked", Switch).value = True
        await pilot.press("ctrl+s")
        assert DisplayOptions.read(app.config).blocked == "Ash wash"
        await pilot.press("B")
        assert app.listing.selected.status == TodoStatus.BLOCKED and rings == [True]
        assert app.listing.response and app.listing.response.effect == "Ash wash"
        assert app.listing.response.speed == "Unhurried"
        assert app.options.speed_done == app.options.speed_delete == "Natural"
        await pilot.press("u")
        assert app.listing.selected.status == TodoStatus.PENDING and app.listing.response is None
        await pilot.press("B", "B")
        assert app.listing.selected.status == TodoStatus.PENDING and rings == [True, True]
        await pilot.press("comma", "escape")
        assert not isinstance(app.screen, DisplaySettings)
        await pilot.press("a", "B", "V", "L", "comma")
        assert app.query_one("#search", Input).value == "BVL,"
        assert rings == [True, True]


@pytest.mark.asyncio
async def test_fast_checkoff_only_saves_once_and_undo_cancels_the_row(dashboard, row_clock):
    app = dashboard
    async with app.run_test(size=(110, 35)) as pilot:
        await pilot.press("x")
        assert app.listing.response and app.listing.response.position == 0
        assert app.listing.selected.id == 2
        assert [t.id for t in app.storage.get_all_todos() if t.completed] == [1]
        await pilot.press("x", "u")
        assert app.listing.selected.id == 2 and app.listing.response is None
        await pilot.press("d", "n")
        assert len(app.storage.get_all_todos()) == 3
        await pilot.press("d", "y")
        assert [row.id for row in app.listing.rows] == [3]
        assert app.listing.response and app.listing.response.effect == "TV blink"
        row_clock.now += 0.25
        app.auto_reload()
        assert app.listing.response and app.listing.response.progress == 0.5
        await pilot.press("u", "j", "x")
        assert app.listing.response and app.listing.response.effect == "Fade"
        row_clock.now += 0.8
        app.listing._advance()
        assert app.listing.response is None
        await pilot.press("x")
        assert app.listing.response and app.listing.response.effect == "Fade"
        row_clock.now += 0.8
        app.listing._advance()
        assert not app.listing.display and app.query_one("#getting-started").display


@pytest.mark.asyncio
async def test_voice_is_explicit_local_and_reviewed(dashboard, monkeypatch, tmp_path):
    from todo_cli.tui import speech

    monkeypatch.delenv("TASK_ZEN_VOICE_MODEL", raising=False)
    app = dashboard
    async with app.run_test() as pilot:
        await pilot.press("V")
        assert isinstance(app.screen, SpeakTask)
        assert not app.screen.query("#record-local")
        await pilot.press("escape")
        assert app.mode is None
        app.config.voice_model_path = str(tmp_path)
        app.config.voice_provider = "cloud"
        app.config.voice_default_duration = 500
        inputs = []
        monkeypatch.setattr(speech.LocalTranscriber, "is_available", lambda self: True)
        monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace())

        def fake(path, seconds, cancelled):
            inputs.append((path, seconds))
            return "Send film tomorrow at 4 pm"

        monkeypatch.setattr(speech, "capture", fake)
        await pilot.press("V")
        assert inputs == []
        await pilot.click("#record-local")
        await pilot.pause()
        assert inputs == [(tmp_path, 15)]
        assert app.mode == "add"
        assert app.query_one("#search", Input).value == "Send film tomorrow at 4 pm"
        assert len(app.storage.get_all_todos()) == 3
        await pilot.press("escape")
        assert len(app.storage.get_all_todos()) == 3

        monkeypatch.setattr(speech, "capture", lambda *_: "Call Sam tomorrow at four pm thirty minutes before")
        await pilot.press("V")
        await pilot.click("#record-local")
        await pilot.pause()
        assert app.mode == "add" and len(app.storage.get_all_todos()) == 3
        await pilot.press("enter")
        await pilot.pause()
        calls = [task for task in app.storage.get_all_todos() if task.text == "Call Sam"]
        assert len(calls) == 1 and read_schedule(calls[0]) == ("16:00", 30)


def test_optional_voice_model_stays_local_and_invalid_paths_allow_quick_add(monkeypatch, tmp_path):
    from todo_cli.tui import speech

    config = ConfigModel(voice_model_path="~unknown_task_zen_user/Models")
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace())
    monkeypatch.setattr(speech.LocalTranscriber, "is_available", lambda self: True)
    monkeypatch.delenv("TASK_ZEN_VOICE_MODEL", raising=False)
    assert not SpeakTask(config).ready
    monkeypatch.setenv("TASK_ZEN_VOICE_MODEL", str(tmp_path))
    sheet = SpeakTask(config)
    assert sheet.ready and sheet.path == tmp_path
    assert config.voice_model_path == "~unknown_task_zen_user/Models"
    monkeypatch.setenv("TASK_ZEN_VOICE_MODEL", "")
    assert not SpeakTask(config).ready


def test_recording_cancel_does_not_transcribe(monkeypatch, tmp_path):
    closed = []
    cancelled = Event()

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            closed.append(True)

        def read(self, samples):
            cancelled.set()
            return b"\x00\x00" * samples, False

    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=lambda **kwargs: Stream()))
    assert capture(tmp_path, 10, cancelled) == "" and closed == [True]


def test_todays_completions_use_local_day_and_exclude_archived():
    today = Todo(1, "Proof")
    today.complete()
    earlier = Todo(2, "Ship")
    earlier.complete()
    earlier.completed_date = now_utc() - timedelta(days=5)
    hidden = Todo(3, "Rest")
    hidden.complete()
    hidden.archived = True
    assert build_views([today, earlier, hidden])["today"] == []
    visible = build_views([today, earlier, hidden], keep_today=True)
    assert visible["today"] == [today]
    assert visible["open"] == [] and visible["done"] == [today, earlier]


def test_each_speed_uses_elapsed_time(monkeypatch):
    monkeypatch.setattr("todo_cli.tui.effects.monotonic", lambda: 17.25)
    effect = RowResponse(Todo(17, "Water the plants"), 0, True, "TV blink", 17)
    assert effect.progress == 0.5
    assert replace(effect, speed="Unhurried").progress == pytest.approx(0.50 / 1.30)
    assert replace(effect, speed="Brisk").progress == pytest.approx(0.50 / 0.60)


def test_wide_glyphs_and_tiny_terminals_keep_one_line():
    for name in EFFECTS:
        effect = RowResponse(Todo(17, "山 🗻 Café 旅 👩🏽‍💻"), 0, True, name, 0)
        for width in (0, 1, 15, 31, 68, 146):
            for t in (0, 0.36, 0.64, 0.96):
                assert cell_len(effect.render(width, 3, t).plain) == width


def test_local_display_options_never_write_to_a_shared_folder(dashboard, tmp_path, monkeypatch):
    profile = tmp_path / "local.yaml"
    profile.write_text("user notes\n")
    config = dashboard.config
    monkeypatch.setattr(Config, "_instance", config)
    monkeypatch.setattr(Config, "_path", profile)
    choice = replace(DisplayOptions(), side="Right", keep_today=True)
    choice.save(config)
    path = DisplayOptions.location(config)
    assert DisplayOptions.read(config) == choice
    assert path.parent == tmp_path and profile.read_text() == "user notes\n"
    assert not config.get_config_path().exists()
    path.write_text(
        '{"side": {}, "speed_done": [], "speed_delete": "instant", "bell_delete": "yes", "blocked": "unknown", "done": "Off"}'
    )
    assert DisplayOptions.read(config) == replace(DisplayOptions(), done="Off")
    path.unlink()
    try:
        path.symlink_to(profile)
    except OSError:
        pytest.skip("Symlinks unavailable here")
    with pytest.raises(OSError):
        choice.save(config)
    assert profile.read_text() == "user notes\n"
