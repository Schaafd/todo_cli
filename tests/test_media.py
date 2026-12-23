"""Task links are inert until asked for. Attachments are private per device and workspace."""
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from todo_cli.application import media, writing
from todo_cli.application.task_set import TaskSet
from todo_cli.config import ConfigModel
from todo_cli.domain import Project, Todo
from todo_cli.storage import Storage


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    device = Storage(ConfigModel(data_dir=tmp_path / "root"))
    device.save_project(Project("inbox"), [Todo(1, "Launch", description="Hello"), Todo(2, "Notes")])
    return device


def sample(store, key=1):
    with store.transaction():
        return TaskSet(store).require(key)


@pytest.mark.parametrize("url", [
    "http://example.com", "not a link", "https://internal", "https://localhost/", "https://example.local/x",
    "https://user@example.com", "https://example.com@localhost", "https://example.com:444", "https://[::1]/",
    "https://127.0.0.1/", "https://example.com/\\more", "https://store.example/\x1b]2;bad",
    "https://example.com/\u202eexe.jpg", "https://example.com/\n", "https://x.com/" + "x" * 4096,
])
def test_only_public_https_without_credentials(url):
    assert media.link(url) is None


def test_rich_links_respect_dates_and_formatting(store):
    writing.style_task(store, 1, None, "bold", description=True)
    item = sample(store)
    with patch.object(media.subprocess, "Popen") as launch:
        media.attach(store, item, "https://example.org/photo.jpeg?size=1", remote=True)
        item = sample(store)
        assert item.description == "Hello\nhttps://example.org/photo.jpeg?size=1"
        assert writing.valid_runs(item.description, item.custom_fields[writing.BODY])
        with pytest.raises(ValueError, match="already"):
            media.attach(store, item, "https://example.org/photo.jpeg?size=1", remote=True)
        item.description += " https://example.org/clip.mov. https://example.org/ https://example.org/"
        rows = media.items(item)
        assert [(row.kind, row.caption) for row in rows] == [
            ("Image", "example.org"), ("Video", "example.org"), ("Link", "example.org")]
        assert rows[1].target == "https://example.org/clip.mov"
        launch.assert_not_called()
    item.description = " ".join(f"https://example.org/{i}" for i in range(40))
    assert len(media.items(item)) == 12


def test_path_never_enters_workspace_or_crosses_tasks(store, tmp_path):
    image = tmp_path / "private name.jpeg"
    image.write_bytes(b"\xff\xd8\xff\xe0demo")
    before = sample(store)
    media.attach(store, before, str(image))
    item = sample(store)
    entry, = media.items(item)
    assert entry.kind == "Photo" and entry.target.endswith(".jpg")
    assert str(image) not in str(item.to_dict())
    assert all(b"private name" not in file.read_bytes()
               for file in (tmp_path / "root").rglob("*") if file.is_file())
    with patch.object(media.subprocess, "Popen") as launch, patch.object(media.sys, "platform", "darwin"):
        media.open_item(store, item, entry)
        assert launch.call_args.args[0] == ["/usr/bin/qlmanage", "-p", str(image)]
        with pytest.raises(ValueError):
            media.open_item(store, sample(store, 2), entry)
        with pytest.raises(ValueError, match="changed"):
            media.attach(store, before, str(image))
        image.write_bytes(b"changed")
        with pytest.raises(ValueError, match="changed"):
            media.open_item(store, item, entry)
        assert launch.call_count == 1
    media.detach(store, item, entry)
    assert media.items(sample(store)) == []
    assert image.read_bytes() == b"changed"


def test_untrusted_file_names_and_limits(store, tmp_path):
    task = sample(store)
    task.custom_fields["zenLocalMedia"] = ["../../private.jpg", "/etc/private.jpg", None, {}, "bad.mov"]
    assert media.items(task) == []
    file = tmp_path / "clip.mp4"
    file.write_bytes(b"not a movie")
    with pytest.raises(ValueError):
        media.attach(store, sample(store), str(file))
    file.write_bytes(b"\x00\x00\x00\x18ftypisom"+b"0"*14)
    link = tmp_path / "link.mp4"
    link.symlink_to(file)
    with pytest.raises(ValueError):
        media.attach(store, sample(store), str(link))
    with file.open("r+b") as stream:
        stream.truncate(101 * 1024**2)
    with pytest.raises(ValueError):
        media.attach(store, sample(store), str(file))
    assert media.items(sample(store)) == []


def test_cli_media_never_launches_implicitly(store):
    from todo_cli.cli.transfer import task_media

    cli = CliRunner()
    with patch("todo_cli.cli.transfer.get_config", return_value=store.config), patch.object(media.subprocess, "Popen") as launch:
        assert cli.invoke(task_media, ["1", "--link", "https://example.org/hello.mp4"]).exit_code == 0
        view = cli.invoke(task_media, ["1"])
        assert view.exit_code == 0 and "example.org" in view.output
        assert cli.invoke(task_media, ["1", "--open", "1"], input="n\n").exit_code != 0
        assert cli.invoke(task_media, ["1", "--open", "8"]).exit_code != 0
        launch.assert_not_called()
