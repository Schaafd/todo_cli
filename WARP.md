# Developing Todo CLI

[Quick start](README.md) · [Terminal review](docs/TERMINAL_REVIEW.md) · [Measurements](docs/performance_baseline.md)

## Set up the checkout

Use Python 3.11–3.15 and [uv](https://docs.astral.sh/uv/). Run these commands from the repository root. The checkout selects Python 3.12 by default.

```sh
uv sync --locked --python 3.12
uv run --locked todo --version
uv run --locked todo help list
```

`uv run` uses the checkout. `./install.sh` manages a separate user installation. To keep development data away from your normal files, create a [disposable profile](INSTALLATION.md#try-a-separate-profile) and put `--config PATH` before the command. Do not use personal tasks, exports or credentials as fixtures.

## Find the code

| Area | Start in `src/todo_cli/` |
| --- | --- |
| Entry point, names, aliases, options and lazy loading | `cli/__init__.py` and `cli/tasks.py` |
| Printed dashboard, list, plain output and summaries | `presentation.py` |
| Interactive workspace and keyboard focus | `tui/app.py`, `tui/widgets.py`, `tui/editor.py` |
| Responsive styling and colors | `tui/*.tcss`, `tui/palette.py`, `theme_presets/` |
| Parsing, dates, statuses and task metadata | `domain/` |
| Config, Markdown, locking and IDs | `config.py` and `storage.py` |
| Edits, grouped operations and undo | `application/`, `tui/changes.py` and `services/operation_history.py` |
| Search, reports, exports, reminders, focus and scheduling | `services/` and corresponding modules in `cli/` |
| Device, calendar and app adapters | `sync/` |
| Local PWA and API | `web/server.py`. The separate `webapp/` package has its own authentication and storage bridge |

Keep imports for optional subsystems inside the command that needs them. Put shared task rules in the domain or application layer. Keep dates without a clock tied to their calendar day. Read the current record again inside a transaction before saving an editor snapshot. Update command help, keyboard hints, tests and the relevant guide together.

## Verify a change

See [the workflow map](.github/workflows/README.md) for terminal checks, public package boundaries and the guide deployment. Native apps and their release tools live in a separate private project.

```sh
uv run --locked pytest -W error::DeprecationWarning
uv run --locked mypy --explicit-package-bases src/todo_cli
uv run --locked ruff check --select E9,F821,F811,F823 src/todo_cli tests scripts
uv run --locked python scripts/check_terminal.py
uv run --locked python scripts/benchmark_cli_startup.py
```

Use `pytest tests/test_keyboard.py tests/test_terminal.py` for fast feedback on interaction. The test suite uses temporary files, simulated providers and an isolated keyring. Keep provider and notification tests offline. The terminal check uses a real POSIX pseudo-terminal, drives keys and resizes the dashboard. It needs the development dependencies and a `todo` executable on PATH or an explicit executable path.

For UI changes inspect the splash, editor, keyboard guide, narrow panes, long text, empty views, error paths, plain text, high contrast and color-free modes. Check focus after closing a dialog or removing a row. Keep screenshot data fictional.

## Build and test the distributions

```sh
uv build
uv run --locked python scripts/check_wheel.py dist/todo_cli-0.5.0-py3-none-any.whl
uv run --locked python scripts/check_install.py
```

Use the wheel filename printed by the build if the version changes. The wheel check compares package files against the checkout, including themes, styles and static assets. The lifecycle check uses a temporary home and uv tool directory, creates a task, reinstalls, exercises completion and the installed terminal, uninstalls and compares saved files. It needs uv and network access or a populated cache. Neither command publishes a release.

When changing dependencies, edit `pyproject.toml` and run `uv lock`. Review the lockfile and test both clean installation and upgrade. When changing the version, keep `pyproject.toml`, `src/todo_cli/__init__.py`, `uv.lock`, the changelog and these instructions aligned.
