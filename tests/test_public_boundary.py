"""Keep native apps, exports, and credentials out of terminal releases."""
import importlib.util
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("public_files", Path(__file__).resolve().parents[1] / "scripts/check_public.py")
public_files = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_files)


@pytest.mark.parametrize("path", [
    "ios/TaskZen/App.swift", "ios/TaskZenGuide/Task.swift", "ios/TaskZenGuide/Request.json",
    "macos/Preview.app/Contents/MacOS/Preview", "src/todo_cli/macos/Metadata.appintents/actions.json",
    "src/todo_cli/macos/MacActions.swift", "src/todo_cli/../account.py", "src/todo_cli/foo.xcodeproj/data.py",
    "guide/private.p8", "guide/media/Unlisted.m4a", ".env", "todo_export_2025.csv",
    "todo_analytics_test.json", "tests/fixtures/workspace.json", "tests/data.sqlite",
    ".github/workflows/release.yml", "guide/private.pem", "guide/media/icons.zip",
])
def test_forbidden_paths(path):
    with pytest.raises(SystemExit):
        public_files.check_path(path)


@pytest.mark.parametrize("data", [
    b"runs-on: [self-hosted, macOS]", b"on: pull_request_target", b"env: " + b"$" + b"{{ secrets.VALUE }}",
    b"uses: actions/checkout@main", b"-----BEGIN " + b"PRIVATE KEY-----", b"ghp_" + b"a" * 36,
    b"PK\x03\x04binary", b"\xcf\xfa\xed\xfe", b"SQLite format 3\0",
])
def test_no_credentials_or_local_runners(data):
    with pytest.raises(SystemExit):
        public_files.check_bytes(".github/workflows/ci.yml", data)


def test_archive_cannot_rename_or_substitute_files():
    files = {"src/todo_cli/zen.py": b"public"}
    public_files.archive_member(files, "todo_cli/zen.py", b"public", True)
    public_files.archive_member(files, "todo_cli-1.0/src/todo_cli/zen.py", b"public", False)
    for name in ("todo_cli/zen.py", "todo_cli/../../private", "todo_cli/archive", "todo_cli-1.dist-info/key"):
        with pytest.raises(SystemExit):
            public_files.archive_member(files, name, b"different", True)
