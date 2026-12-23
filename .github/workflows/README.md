# Public checks

Both `master` and `codex/task-zen` support the terminal installer. The Task Zen guide deploys from `codex/task-zen`. Public jobs use GitHub-hosted machines. There is no self-hosted runner or Apple signing step in this project.

| Workflow | What it tests |
| --- | --- |
| [CI](ci.yml) | Public file boundary, support links, dependency audit, types, web client, task behavior and archives. |
| [Terminal and packaging](terminal.yml) | Python 3.11 through 3.15 on Linux, Python 3.12 on macOS, wheel contents, installation, terminal behavior, updates and removal. |
| [Task Zen guide](task-zen-guide.yml) | Examples, search, links, image dimensions and the online and offline editions. Pull requests only build. A push to the guide branch or a manual run there can deploy the tested site. |
| [PR checks](pr-checks.yml) | Pull request title and dependency review. |

## Check a change locally

Stage the intended public files and run these checks from a fresh checkout. The file check reads the Git index and examines the distributions you specify.

```sh
uv sync --locked
uv run --locked python -I scripts/check_public.py
uv run --locked python -I scripts/check_links.py
uv run --locked pytest -W error::DeprecationWarning
uv build -o dist/packages
uv run --locked python -I scripts/check_public.py dist/packages/*
uv run --locked python -I guide/build.py
uv run --locked python -I guide/check.py
node --test guide/search.test.cjs
```

For guide changes, open `dist/task-zen-guide/index.html` and test the downloadable ZIP. Keep customer files under `ios/TaskZenGuide/` at their existing URLs. Only the public documentation, samples and selected media belong there. Keep native projects, signing files, personal data and generated reports out of every branch. Start a fresh clone if your checkout predates the repository split.
