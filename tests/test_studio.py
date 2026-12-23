"""Use real Textual input events with disposable local data."""
from datetime import UTC, date, datetime, timedelta

import pytest
from textual.widgets import Input, OptionList, TextArea

from todo_cli.config import ConfigModel
from todo_cli.domain import Project, Todo, TodoStatus
from todo_cli.storage import Storage
from todo_cli.tui.app import TodoDashboardApp

pytestmark = pytest.mark.asyncio


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = ConfigModel(data_dir=str(tmp_path / "tasks"), backup_dir=str(tmp_path / "backup"))
    store = Storage(config)
    store.save_project(Project("inbox"), [
        Todo(1, "Draft", due_date=datetime.now(UTC) - timedelta(days=3)),
        Todo(2, "Review", due_date=datetime.combine(date.today(), datetime.min.time(), UTC)),
    ])
    store.save_project(Project("home"), [Todo(3, "Bread", project="home")])
    return TodoDashboardApp(config, store, zen=True)


@pytest.mark.parametrize("size", [(52, 16), (84, 26), (148, 46)])
async def test_palette_search_project_scope_and_back(studio, size):
    async with studio.run_test(size=size) as pilot:
        await pilot.press("ctrl+k", *"projects")
        assert studio.screen.query_one("#action-match", OptionList).option_count > 0
        await pilot.press("enter")
        assert studio.screen.query_one("#action-search", Input).has_focus
        await pilot.press(*"home", "enter")
        assert [t.text for t in studio.listing.rows] == ["Bread"]
        await pilot.press("escape")
        assert len(studio.listing.rows) == 3
        await pilot.press(":", *"voice", "escape")
        assert len(studio.screen_stack) == 1


async def test_board_move_undo_and_loss_while_open(studio, monkeypatch):
    monkeypatch.setattr("todo_cli.access.plus", lambda: True)
    async with studio.run_test(size=(116, 30)) as pilot:
        await pilot.press("b")
        assert studio.screen.query_one("#column0", OptionList).option_count == 3
        await pilot.press("2")
        assert studio.storage.load_project("inbox")[1][0].status == TodoStatus.IN_PROGRESS
        assert studio.screen.query_one("#column1", OptionList).option_count == 1
        await pilot.press("u")
        assert studio.storage.load_project("inbox")[1][0].status == TodoStatus.PENDING
        monkeypatch.setattr("todo_cli.access.plus", lambda: False)
        await pilot.press("4")
        assert not any(t.completed for t in studio.storage.get_all_todos())
        await pilot.press("escape", "b")
        assert studio.screen.query_one("#plus-explain")
        await pilot.press("escape", "w")
        assert studio.screen.query_one("#plus-explain")


async def test_review_overdue_no_change_before_commit(studio):
    async with studio.run_test(size=(78, 23)) as pilot:
        await pilot.press("Y")
        assert studio.screen.query_one("#plan-rows", OptionList).option_count == 1
        assert studio.storage.load_project("inbox")[1][0].due_date.date() < date.today()
        await pilot.press("ctrl+s")
        assert studio.storage.load_project("inbox")[1][0].due_date.date() >= date.today()
        await pilot.press("u")
        assert studio.storage.load_project("inbox")[1][0].due_date.date() < date.today()


async def test_focus_space_pause_resume_stays_live_after_close(studio):
    async with studio.run_test(size=(60, 19)) as pilot:
        await pilot.press("f", "space")
        assert studio.clock.status()["state"] == "focus"
        await pilot.press("space")
        assert studio.clock.status()["state"] == "paused"
        await pilot.press("escape", "f", "space")
        assert studio.clock.status()["state"] == "focus"
        await pilot.press("x")
        assert studio.clock.status()["state"] == "idle"


async def test_batch_preview_then_save_and_undo(studio):
    async with studio.run_test(size=(94, 32)) as pilot:
        await pilot.press("A")
        studio.screen.query_one("#passage", TextArea).load_text("Buy tea tomorrow at 4 pm; email Mum")
        await pilot.press("ctrl+s")
        assert studio.screen.query_one("#batch-rows", OptionList).option_count == 2
        assert len(studio.task_index) == 3
        await pilot.press("ctrl+s")
        assert len(studio.task_index) == 5
        await pilot.press("u")
        assert len(studio.task_index) == 3


async def test_new_task_in_project_and_all_lists(studio):
    async with studio.run_test(size=(86, 25)) as pilot:
        await pilot.press("v", *"home", "enter", "a", *"Breadsticks", "enter")
        assert studio.listing.selected.text == "Breadsticks"
        assert studio.listing.selected.project == "home"
        await pilot.press("escape", "colon", *"lists", "enter", *"all tasks", "enter")
        assert len(studio.views) == 12
        assert studio.view == "all" and len(studio.listing.rows) == 4


async def test_narrow_board_turn_select_edit_and_week(studio, monkeypatch):
    monkeypatch.setattr("todo_cli.access.plus", lambda: True)
    tomorrow = date.today() + timedelta(days=1)
    studio.storage.save_project(Project("home"), [
        Todo(3, "Bread", project="home", due_date=datetime.combine(tomorrow, datetime.min.time(), UTC))
    ])
    async with studio.run_test(size=(50, 16)) as pilot:
        await pilot.press("b", "right")
        assert studio.screen.query_one("#column1").display and not studio.screen.query_one("#column0").display
        await pilot.press("left", "enter")
        assert studio.screen.query_one("#edit-text", Input).value == "Draft"
        await pilot.press("escape", "w", "enter")
        assert studio.filter_day == tomorrow
        assert [t.text for t in studio.listing.rows] == ["Bread"]
        await pilot.press("escape")
        assert len(studio.listing.rows) == 3


async def test_small_file_preview_import_undo_and_export(studio, tmp_path):
    sample = tmp_path / "sample.txt"
    sample.write_text("Walk to the river\nCall Kai\n")
    dest = tmp_path / "copy.json"
    async with studio.run_test(size=(52, 16)) as pilot:
        await pilot.press(":", *"import", "enter")
        studio.screen.query_one("#file-path", Input).value = str(sample)
        await pilot.press("enter")
        assert len(studio.storage.get_all_todos()) == 3
        assert studio.screen.query_one("#file-review", OptionList).option_count == 2
        await pilot.press("ctrl+s")
        assert len(studio.storage.get_all_todos()) == 5
        await pilot.press("u")
        assert len(studio.storage.get_all_todos()) == 3
        await pilot.press(":", *"export", "enter")
        studio.screen.query_one("#file-path", Input).value = str(dest)
        await pilot.press("enter")
        assert not dest.exists()
        await pilot.press("ctrl+s")
        from todo_cli.application.transfer import read
        assert {t.text for t in read(dest)} == {"Draft", "Review", "Bread"}


async def test_palette_can_style_selected_title_and_undo_it(studio):
    async with studio.run_test(size=(76, 22)) as pilot:
        selected = studio.listing.selected
        await pilot.press(":", *"format", "enter", *"title bold", "enter")
        row = next(t for t in studio.storage.get_all_todos() if t.id == selected.id)
        assert "zenTitleStyle" in row.custom_fields
        await pilot.press("u")
        row = next(t for t in studio.storage.get_all_todos() if t.id == selected.id)
        assert "zenTitleStyle" not in row.custom_fields


async def test_board_includes_all_statuses_reorder_cancel_reopen_and_undo(studio, monkeypatch):
    from todo_cli.tui.studio import Board

    monkeypatch.setattr("todo_cli.access.plus", lambda: True)
    async with studio.run_test(size=(128, 24)) as pilot:
        await pilot.press("b")
        assert set(Board.STATES) == set(TodoStatus)
        assert studio.screen.selected().id == 1
        await pilot.press("shift+down")
        assert [r.id for r in studio.screen.rows[0]] == [2, 1, 3]
        await pilot.press("5")
        assert studio.screen.selected().id == 1
        assert studio.screen.selected().status == TodoStatus.CANCELLED
        assert studio.screen.query_one("#column4").display
        await pilot.press("1")
        assert studio.screen.selected().status == TodoStatus.PENDING
        await pilot.press("u")
        assert studio.screen.selected().status == TodoStatus.CANCELLED
        await pilot.press("u", "u")
        assert [r.id for r in studio.screen.rows[0]] == [1, 2, 3]


async def test_enter_on_cancelled_card_opens_that_task(studio, monkeypatch):
    monkeypatch.setattr("todo_cli.access.plus", lambda: True)
    async with studio.run_test(size=(52, 16)) as pilot:
        await pilot.press("b", "5", "enter")
        assert studio.view == "cancelled"
        assert studio.screen.query_one("#edit-text", Input).value == "Draft"


async def test_set_repeat_from_dashboard(studio):
    async with studio.run_test(size=(72, 22)) as pilot:
        selected = studio.listing.selected
        await pilot.press(":", *"repeat", "enter", *"weekly", "enter")
        saved = studio.storage.find_task(selected.id)[2]
        assert saved.recurrence == "weekly" and saved.custom_fields["zenManagedRepeat"] is True
        await pilot.press("u")
        assert studio.storage.find_task(selected.id)[2].recurrence is None


@pytest.mark.parametrize("size", [(52, 16), (118, 30)])
async def test_first_minute_rehearses_capture_completion_and_undo_without_saving(studio, size):
    from textual.widgets import Static

    async with studio.run_test(size=size) as pilot:
        original = studio.storage.get_all_todos()
        await pilot.press("f2")
        card = studio.screen
        assert card.query_one("#practice-action").region.bottom <= size[1]
        await pilot.press("a")
        assert "tea" in str(card.query_one("#practice-card", Static).render()).lower()
        await pilot.press("space")
        assert "done" in str(card.query_one("#practice-card", Static).render()).lower()
        await pilot.press("u")
        assert "undo" in str(card.query_one("#practice-card", Static).render()).lower()
        assert studio.storage.get_all_todos() == original
        await pilot.press("enter")
        assert studio.mode == "add" and len(studio.screen_stack) == 1
        await pilot.press("escape")
        await pilot.press(":", *"getting", "enter", "enter", "escape")
        assert len(studio.screen_stack) == 1
        assert studio.storage.get_all_todos() == original


@pytest.mark.parametrize("size", [(52, 16), (118, 36)])
async def test_media_needs_a_separate_intent_to_open(studio, size, monkeypatch):
    from todo_cli.application import media
    opened = []
    monkeypatch.setattr(media, "open_item", lambda _store, _item, row: opened.append(row))
    async with studio.run_test(size=size) as pilot:
        await pilot.press("ctrl+k", *"media", "enter", "enter")
        field = studio.screen.query_one("#media-input", Input)
        field.value = "https://localhost/denied"
        await pilot.press("enter")
        assert field.is_mounted
        field.value = "https://example.org/clip.mp4"
        await pilot.press("enter")
        assert studio.listing.selected.description == field.value
        await pilot.press("ctrl+k", *"media", "enter", *"video", "enter", "enter")
        assert not opened
        await pilot.press("ctrl+k", *"media", "enter", *"video", "enter", *"open", "enter")
        assert [row.target for row in opened] == [field.value]

@pytest.mark.parametrize("size", [(52, 16), (98, 28)])
async def test_what_fits_reveals_the_chosen_task(studio, size):
    async with studio.run_test(size=size) as pilot:
        await pilot.press("ctrl+k", *"fits", "enter")
        panel = studio.screen
        assert panel.query_one("#fit-rows", OptionList).option_count == 3
        await pilot.press("left", "e")
        assert panel.budget == 25 and panel.energy == "low"
        assert panel.query_one("#fit-rows", OptionList).option_count == 0
        await pilot.press("e", "down", "enter")
        assert studio.listing.selected.id == 2
