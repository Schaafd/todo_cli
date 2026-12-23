"""Keyboard-only trips through the interactive dashboard, with real Markdown files."""

from datetime import date, datetime, timedelta

import pytest
from textual.widgets import Input

from todo_cli.config import ConfigModel
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage
from todo_cli.tui.app import EditTodoScreen, TodoDashboardApp


@pytest.fixture
def workspace(tmp_path):
    config = ConfigModel(data_dir=str(tmp_path / "data"), backup_dir=str(tmp_path / "backups"))
    store = Storage(config)
    store.save_project(
        Project("inbox"),
        [
            Todo(1, "Alpha", due_date=datetime.combine(date.today(), datetime.min.time())),
            Todo(2, "Beta [red]literal[/red]", tags=["design"]),
            Todo(3, "Later", due_date=datetime.now() + timedelta(days=50)),
            Todo(4, "Closed", completed=True),
        ],
    )
    return TodoDashboardApp(config, store)


@pytest.mark.asyncio
async def test_move_pin_complete_reopen_and_undo(workspace):
    app = workspace
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("down", "p")
        assert app.storage.get_todo(3).pinned
        await pilot.press("space")
        assert app.storage.get_todo(3).completed
        await pilot.press("u")
        assert not app.storage.get_todo(3).completed
        await pilot.press("9", "enter")
        assert isinstance(app.screen, EditTodoScreen)
        assert app.screen.entry.todo.id == 4
        await pilot.press("escape", "x")
        assert not app.storage.get_todo(4).completed


@pytest.mark.asyncio
async def test_filter_edit_and_save_without_mouse(workspace):
    app = workspace
    async with app.run_test(size=(100, 28)) as pilot:
        await pilot.press("slash", *"design", "enter", "e")
        assert isinstance(app.screen, EditTodoScreen)
        assert app.screen.entry.todo.id == 2
        field = app.screen.query_one("#edit-text", Input)
        field.value = "Quiet work"
        await pilot.press("ctrl+s")
        assert not isinstance(app.screen, EditTodoScreen)
        assert app.storage.get_todo(2).text == "Quiet work"
        assert app.storage.get_todo(2).assignees == []
        await pilot.press("escape", "home", "enter")
        assert app.screen.entry.todo.id == 1


@pytest.mark.asyncio
async def test_edit_starts_at_end_and_never_selects_title_on_refocus(workspace):
    app = workspace
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("enter")
        field = app.screen.query_one("#edit-text", Input)
        assert field.selection.is_empty and field.cursor_position == len("Alpha")
        await pilot.press("space", *"one", "tab", "shift+tab")
        assert field.selection.is_empty
        await pilot.press("ctrl+e", "space", *"two", "ctrl+s")
        assert app.storage.get_todo(1).text == "Alpha one two"


@pytest.mark.asyncio
async def test_capture_and_safe_delete_on_empty_dashboard(workspace):
    app = workspace
    app.storage.save_project(Project("inbox"), [])
    async with app.run_test(size=(44, 16)) as pilot:
        await pilot.press("a", *"quick", "space", *"job", "enter")
        assert [item.text for item in app.storage.get_all_todos()] == ["quick job"]
        await pilot.press("d", "escape")
        assert len(app.storage.get_all_todos()) == 1
        await pilot.press("d", "y")
        assert app.storage.get_all_todos() == []
        await pilot.press("u")
        assert app.storage.get_todo(1).text == "quick job"


@pytest.mark.asyncio
async def test_shortcuts_are_modal_and_resize_keeps_selection(workspace):
    app = workspace
    async with app.run_test(size=(128, 40)) as pilot:
        base = app.screen
        await pilot.press("end", "question_mark")
        assert app.screen is not base
        await pilot.press("escape")
        await pilot.resize_terminal(56, 18)
        await pilot.press("enter")
        assert app.screen.entry.todo.id == 2
        await pilot.press("escape", "2", "enter")
        assert app.screen.entry.todo.id == 1
        await app.screen._show_date_picker("due")
        await pilot.press("right", "enter")
        assert app.screen.due_date.date() == date.today() + timedelta(days=1)
        await pilot.press("ctrl+s")
        assert app.storage.get_todo(1).due_date.date() == date.today() + timedelta(days=1)


@pytest.mark.asyncio
async def test_stale_editor_never_overwrites_another_writer(workspace):
    app = workspace
    async with app.run_test() as pilot:
        await pilot.press("enter")
        assert isinstance(app.screen, EditTodoScreen)
        app.screen.query_one("#edit-text", Input).value = "My changes"
        other = Storage(app.config)
        updated = other.get_todo(1)
        updated.text = "Saved elsewhere"
        other.update_todo(updated)
        await pilot.press("ctrl+s")
        assert app.storage.get_todo(1).text == "Saved elsewhere"
        assert "changed" in str(app.screen.query_one("#edit-error").render()).lower()


@pytest.mark.asyncio
async def test_large_board_mounts_only_visible_rows(workspace):
    app = workspace
    app.storage.save_project(Project("inbox"), [Todo(i, f"Task {i}") for i in range(1, 2001)])
    async with app.run_test(size=(90, 26)) as pilot:
        assert len(app.query("*")) < 120
        await pilot.press("end", "enter")
        assert app.screen.entry.todo.id == 2000


@pytest.mark.asyncio
async def test_footer_and_calendar_fit_in_common_terminal_widths(workspace):
    app = workspace
    async with app.run_test(size=(130, 32)) as pilot:
        assert "Quit" in str(app.query_one("#keys").render())
        await pilot.resize_terminal(80, 24)
        await pilot.press("enter")
        due = app.screen.query_one("#edit-due")
        assert due.region.width >= 14
        assert due.region.right <= due.parent.region.right


@pytest.mark.asyncio
async def test_repeat_parent_save_retains_child_ids_and_undo_is_one_step(workspace):
    app = workspace
    app.storage.save_project(Project("other"), [Todo(100, "Other", project="other")])
    async with app.run_test(size=(110, 34)) as pilot:
        await pilot.press("enter", "ctrl+n")
        field = app.screen.query_one("#edit-text", Input)
        field.value = "Subtask"
        await pilot.press("ctrl+s")
        await pilot.click("#edit-save")
        await pilot.pause()
        assert app.storage.get_todo(101).parent_id == 1
        await pilot.press("ctrl+s")
        assert app.storage.get_todo(101).parent_id == 1
        await pilot.press("u")
        assert app.storage.get_todo(101) is None
        assert app.storage.get_todo(1) is not None


@pytest.mark.asyncio
async def test_mouse_click_and_view_selection(workspace):
    app = workspace
    async with app.run_test(size=(102, 30)) as pilot:
        await pilot.click("#view-backlog")
        await pilot.click("#tasks", offset=(6, 0))
        assert isinstance(app.screen, EditTodoScreen)
        assert app.screen.entry.todo.id == 2
        await pilot.press("escape")
        await pilot.click("#view-open")
        await pilot.press("down")
        assert app.listing.selected.id == 3


@pytest.mark.asyncio
async def test_project_metadata_notes_and_duration_round_trip(workspace):
    from textual.widgets import TextArea

    app = workspace
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("n")
        for field, value in {
            "text": "Prepare samples",
            "project": "studio",
            "tags": "@print, design",
            "contexts": "office",
            "estimate": "45",
        }.items():
            app.screen.query_one(f"#edit-{field}", Input).value = value
        app.screen.query_one("#edit-notes", TextArea).text = "Keep the cover\nCheck the paper"
        await pilot.press("ctrl+s")
        item = app.storage.get_todo(5)
        assert item.project == "studio" and item.time_estimate == 45
        assert item.tags == ["print", "design"] and item.context == ["office"]
        assert item.notes == ["Keep the cover", "Check the paper"]
        assert app.listing.selected.id == item.id
        await pilot.press("enter")
        app.screen.query_one("#edit-project", Input).value = "lab"
        await pilot.click("#edit-save")
        await pilot.pause()
        assert app.storage.get_todo(5).project == "lab"
        app.screen.query_one("#edit-estimate", Input).value = ""
        await pilot.press("ctrl+s")
        assert app.storage.get_todo(5).time_estimate is None
        await pilot.press("u", "u")
        assert app.storage.get_todo(5).project == "studio"
        assert app.storage.get_todo(5).time_estimate == 45


@pytest.mark.asyncio
async def test_inline_editor_validation_does_not_discard_input(workspace):
    app = workspace
    async with app.run_test(size=(72, 24)) as pilot:
        await pilot.press("enter")
        app.screen.query_one("#edit-estimate", Input).value = "-5"
        app.screen.query_one("#edit-text", Input).value = "Keep this draft"
        await pilot.press("ctrl+s")
        assert app.screen.query_one("#edit-text", Input).value == "Keep this draft"
        assert app.storage.get_todo(1).text == "Alpha"


@pytest.mark.asyncio
async def test_details_and_cancel_search_have_no_task_side_effect(workspace):
    app = workspace
    async with app.run_test(size=(46, 15)) as pilot:
        await pilot.press("i")
        assert app.screen.query_one("#task-details") is not None
        await pilot.press("escape", "slash", "tab", "x", "escape")
        assert not app.storage.get_todo(1).completed


@pytest.mark.asyncio
async def test_keyboard_delete_targets_confirmed_item(workspace):
    app = workspace
    async with app.run_test(size=(90, 26)) as pilot:
        await pilot.press("d")
        app.listing.select(1)
        await pilot.press("y")
        assert app.storage.get_todo(1) is None and app.storage.get_todo(3)


@pytest.mark.asyncio
async def test_named_theme_reaches_full_screen_and_preserves_selection(workspace, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    config = workspace.config
    config.theme_name = "nord"
    app = TodoDashboardApp(config, workspace.storage)
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        svg = app.export_screenshot().lower()
        assert "#2e3440" in svg and "#88c0d0" in svg
        await pilot.press("down")
        assert app.listing.selected.id == 3
