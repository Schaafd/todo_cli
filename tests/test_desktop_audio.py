"""Desktop sounds are local, explicit and disposable. Never play audio in the tests."""

from dataclasses import replace
from pathlib import Path

import pytest
from textual.widgets import Select

from todo_cli.config import ConfigModel
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage
from todo_cli.tui import TodoDashboardApp
from todo_cli.tui import sound


class LocalPlayer:
    def __init__(self):
        self.returncode = None

    def poll(self):
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def wait(self, timeout):
        assert self.returncode is not None


@pytest.fixture
def players(monkeypatch):
    calls = []

    def player(track):
        instance = LocalPlayer()
        calls.append((track, instance))
        return instance

    monkeypatch.setattr(sound, "play", player)
    return calls


def test_only_bundled_audio(monkeypatch):
    monkeypatch.setattr(sound.sys, "platform", "darwin")
    for name in (*sound.TONES, *sound.TRACKS):
        args = sound.player_command(name)
        assert args[0] == "/usr/bin/afplay" and Path(args[-1]).is_file()
        assert Path(args[-1]).parent == sound.SOUNDS
    for bad in ("", "Other", "../Brook", "https://example.org", "Rain.m4a"):
        with pytest.raises(ValueError):
            sound.player_command(bad)
    monkeypatch.setattr(sound.sys, "platform", "linux")
    monkeypatch.setattr(sound.shutil, "which", lambda _: None)
    with pytest.raises(OSError):
        sound.player_command("Brook")
    ffplay = str(sound.SOUNDS / "ffplay")
    monkeypatch.setattr(sound.shutil, "which", lambda _: ffplay)
    args = sound.player_command("Bloom")
    assert args[0] == ffplay and args[-3:-1] == ["-protocol_whitelist", "file"]


def test_player_ends_cleanly_and_bad_output_cannot_loop(players, monkeypatch):
    audio = sound.Audio()
    clock = [4.0]
    monkeypatch.setattr(sound, "monotonic", lambda: clock[0])
    audio.select("Rain")
    audio.hit("done", "Ash wash", "Match")
    assert [name for name, _ in players] == ["Rain", "Embers"]
    audio.hit("blocked", "Off", "Match")
    assert players[1][1].returncode == -15 and players[-1][0] == "Frost"
    players[0][1].returncode = 0
    clock[0] += 90
    audio.poll()
    assert players[-1][0] == "Rain" and len(players) == 4
    players[-1][1].returncode = 1
    with pytest.raises(OSError):
        audio.poll()
    assert audio.track is None
    audio.close()
    assert all(player.returncode is not None for _, player in players)


def desktop(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "test"))
    storage = Storage(config)
    storage.save_project(Project("inbox"), [Todo(1, "Water the rosemary")])
    return TodoDashboardApp(config, storage, zen=True)


@pytest.mark.asyncio
async def test_audio_only_by_choice_and_quiet_when_dictating_or_quitting(tmp_path, players):
    app = desktop(tmp_path)
    async with app.run_test(size=(140, 34)) as pilot:
        assert "TASK ZEN" in str(app.query_one("#counters").render())
        await pilot.press("M", "escape", "B", "B")
        assert not players
        await pilot.press("M", "3")
        assert app.audio.track == "Satie"
        await pilot.press("V")
        assert app.audio.track is None and players[0][1].returncode == -15
        await pilot.press("escape", "comma")
        app.screen.query_one("#sound-done", Select).value = "Match"
        await pilot.press("ctrl+s", "M", "1", "x")
        assert [name for name, _ in players] == ["Satie", "Brook", "Check"]
        assert app.storage.get_todo(1).completed
        await pilot.press("question_mark")
        await pilot.resize_terminal(52, 16)
        await pilot.pause(0.85)
        await pilot.press("escape")
        await pilot.pause()
        assert not app.query_one("#panels").display and app.query_one("#getting-started").display
        await pilot.press("M", "0")
        assert app.audio.track is None
        await pilot.press("M", "2")
    assert all(p.returncode is not None for _, p in players)


@pytest.mark.asyncio
async def test_audio_failure_cannot_undo_or_repeat_a_change(tmp_path, monkeypatch, row_clock):
    def unavailable(name):
        raise OSError("Unavailable")

    app = desktop(tmp_path)
    app.options = replace(app.options, blocked="Freeze", sound_blocked="Frost")
    monkeypatch.setattr(sound, "play", unavailable)
    async with app.run_test() as pilot:
        await pilot.press("B")
        assert app.listing.response and app.listing.response.effect == "Freeze"
        assert app.storage.get_todo(1).status.value == "blocked"
        await pilot.press("u")
        assert app.storage.get_todo(1).status.value == "pending"
