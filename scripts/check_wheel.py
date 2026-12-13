"""Check the built distribution without importing from the checkout."""

import sys
from pathlib import Path
from zipfile import ZipFile


def check_wheel(path: Path) -> None:
    source = Path(__file__).resolve().parents[1] / "src"
    package = source / "todo_cli"
    expected = {
        f.relative_to(source).as_posix(): f
        for pattern in (
            "**/*.py",
            "theme_presets/*.yaml",
            "tui/*.tcss",
            "query_syntax.md",
            "macos/*.swift",
            "macos/*.icns",
            "macos/Metadata.appintents/*",
            "web*/static/**/*",
            "web*/templates/*.html",
        )
        for f in package.glob(pattern)
        if f.is_file() and not f.name.startswith(".") and "__pycache__" not in f.parts
    }
    with ZipFile(path) as archive:
        paths = set(archive.namelist())
        for name, f in expected.items():
            if name not in paths or archive.read(name) != f.read_bytes():
                raise SystemExit(f"Missing or out-of-date asset in wheel: {name}")
        unexpected = {name for name in paths if name.startswith("todo_cli/")} - expected.keys()
        if unexpected:
            raise SystemExit(f"Unexpected package files: {sorted(unexpected)}")
    required = {
        "todo_cli/cli/tasks.py",
        "todo_cli/cli/mcp_server.py",
        "todo_cli/cli/spotlight.py",
        "todo_cli/macos/TaskZenSearch.swift",
        "todo_cli/macos/MacActions.swift",
        "todo_cli/macos/Zen.icns",
        "todo_cli/macos/Metadata.appintents/extract.actionsdata",
        "todo_cli/macos/Metadata.appintents/version.json",
        "todo_cli/query_syntax.md",
        "todo_cli/tui/workspace.tcss",
        "todo_cli/tui/editor.tcss",
        "todo_cli/theme_presets/nord.yaml",
        "todo_cli/web/templates/index.html",
        "todo_cli/web/static/js/app.js",
        "todo_cli/webapp/templates/base.html",
        "todo_cli/webapp/static/css/todo.css",
        "todo_cli/webapp/app.py",
    }
    missing = required - paths
    if missing:
        raise SystemExit(f"Missing packaged files: {sorted(missing)}")
    if any(not (name.startswith("todo_cli/") or ".dist-info/" in name) for name in paths):
        raise SystemExit("Unexpected top-level package in wheel")
    print(f"{path.name} verified against {len(expected)} source files including themes, UI and web assets")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/check_wheel.py path/to/todo_cli.whl")
    check_wheel(Path(sys.argv[1]))
