import json

import pytest
from click.testing import CliRunner

from todo_cli.application.capture import split
from todo_cli.cli.companion import address
from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.core.errors import ValidationError
from todo_cli.storage import Storage


def test_natural_splits_preserve_compound_titles_and_relative_reminders():
    assert split("Buy bread and butter, then call Mom tomorrow at 4 pm and remind me 30 minutes before") == [
        "Buy bread and butter", "call Mom tomorrow at 4 pm and remind me 30 minutes before",
    ]
    assert split("Move: keys, boxes and labels", steps=True) == ["Move", "keys", "boxes", "labels"]
    assert split("1. Draft\n2. Send; • Call") == ["Draft", "Send", "Call"]
    for value in ("", "x" * 65000, "task\n" * 101):
        with pytest.raises(ValidationError):
            split(value)


def test_batch_cli_preview_save_and_undo(isolated_cli_config):
    path, folder, backup = isolated_cli_config
    storage = Storage(ConfigModel(data_dir=str(folder), backup_dir=str(backup)))
    runner = CliRunner()
    before = ["--config", str(path)]
    args = [*before, "batch", "Buy milk tomorrow at 4 pm; Pay rent #home", "--json"]
    preview = runner.invoke(main, args)
    assert preview.exit_code == 0, preview.output
    assert json.loads(preview.output)["rows"][0]["time"] == "16:00"
    assert not storage.get_all_todos()
    saved = runner.invoke(main, [*args, "--apply"])
    assert saved.exit_code == 0 and len(storage.get_all_todos()) == 2
    assert runner.invoke(main, [*before, "undo"]).exit_code == 0
    assert not storage.get_all_todos()
    saved = runner.invoke(main, [*before, "batch", "Plan: go, come home", "--apply", "--steps"], prog_name="todo-zen")
    assert saved.exit_code == 0, saved.output
    assert len(storage.get_all_todos()) == 3
    assert runner.invoke(main, [*before, "undo"], prog_name="todo-zen").exit_code == 0
    assert not storage.get_all_todos()


def test_apple_links_only_support_explicit_safe_destinations():
    assert address("today") == "taskzen://widget/list/2"
    assert address("voice") == "taskzen://widget/open/voiceDraft"
    assert CliRunner().invoke(main, ["open", "packs", "--link"]).output.strip() == "taskzen://widget/open/packs"
    for name in ["https://example.org", "../../", "", "focus?a", "open\nshell", "voice#play"]:
        with pytest.raises(ValidationError):
            address(name)


@pytest.mark.parametrize("text", [
    "Prepare tea; Boil water; Find mug",
    "Prepare tea\n1. Boil water\n2. Find mug",
    "Prepare tea: Boil water and Find mug",
])
def test_step_rows_stay_separate(text):
    assert split(text, steps=True) == ["Prepare tea", "Boil water", "Find mug"]
