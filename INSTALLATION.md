# Install, update or remove Todo CLI

[Back to the quick start](README.md) · [Try a separate profile](#try-a-separate-profile) · [Shell completion](#shell-completion) · [Troubleshooting](#troubleshooting)

## Install on macOS or Linux

From any directory on macOS, Linux or WSL, run the following. It downloads the [installer](https://github.com/Schaafd/todo_cli/blob/master/install.sh) and the current source from this repository's `master` branch.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh | sh
```

If you already have a checkout or an extracted source archive, run `./install.sh` from its top directory instead. Use `sh install.sh` if a copied file lost its executable permission. The local installer builds from your files, including your local edits.

If the installer prints an `export PATH` line, paste it into this terminal before trying `todo`. To keep it across sessions, add that line to `~/.zshrc` or `~/.bashrc`. The installer leaves shell profiles alone.

```sh
todo --version
todo info
todo tui
```

Press `?` for shortcuts and `q` to quit. See the [keyboard guide](README.md#your-workspace) or try a [disposable profile](#try-a-separate-profile).

### Task Zen for iPhone and iCloud Drive

Both public channels install `todo` and `todo-zen`. The first command opens your local collection. The second uses the shared folder. If you follow the Task Zen channel, keep using this command to install or update.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen sh -s -- update
todo-zen --version
todo-zen --help
```

For a free Task Zen workspace, run `todo-zen --local tui`. This creates a local folder and keeps it separate from your regular `todo` profile. Reuse `--local` for that folder, including for `todo-zen --local mcp --read-only --print-config`. Confirm you have 0.6.0 or later with `todo-zen --version`.

**Moving from 0.5?** Task Zen’s iCloud sync now requires Plus. The app and terminal keep local and shared data in place. [Transfer an Apple-verified purchase](https://schaafd.github.io/todo_cli/plus.html#use-plus-in-a-mac-terminal) and run `todo-zen plus` to check the expiration. A paused folder still allows inspection and manual export. The free plan includes Apple Reminders. A TestFlight receipt works only with the separate private tester launcher.

In a checkout of `codex/task-zen`, use `./install.sh update` instead. On the Mac, `todo-zen --init` creates a new **iCloud Drive → Task Zen** folder. If that folder already contains a workspace, use `todo-zen info` instead. See [folder pairing, backup and two-way sync](ios/TaskZenGuide/README.md#share-projects-through-icloud-drive).

Before uninstalling you can remove the Mac’s purchase record with `todo-zen plus forget`. This does not change your Apple subscription. For billing, use **Manage Subscription** in the app. Keep your projects, exports and backups in a safe location.

To remove both commands together, use `./install.sh uninstall` in this checkout or `uv tool uninstall todo-cli`. The installer leaves the iCloud folder, normal CLI data and local profiles in place. The installer refuses to overwrite an unmanaged executable. If you linked a beta launcher by hand, confirm its target and move that symlink aside first.

### Optional offline voice in the Task Zen dashboard

For **Shift V** with a local microphone, use the same install or update command with `TODO_VOICE=1`. This adds the audio libraries. It leaves the language model up to you.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen TODO_VOICE=1 sh -s -- update
```

In the checkout, run `TODO_VOICE=1 ./install.sh update`. Linux also needs the PortAudio runtime. Download a [Vosk language model](https://alphacephei.com/vosk/models) from its publisher, check the license and unzip it locally. For the small US English 0.15 model in Downloads, run the following in the same shell.

```sh
export TASK_ZEN_VOICE_MODEL="$HOME/Downloads/vosk-model-small-en-us-0.15"
todo-zen tui
```

Replace the path with your actual model directory. The variable overrides `voice_model_path` for this shell. Press **Shift V**, choose **Record on device** and check the draft. **Enter** saves and **Esc** cancels. Recording uses the selected local model. You can always use keyboard dictation in Quick add instead. Omit `TODO_VOICE` on your next install to return to the default dependencies. The model folder remains yours to keep or remove.

### Optional Mac search and local MCP

The public terminal includes the local MCP server. Use `todo-zen` with the shared folder or `todo` with a local profile. [Choose a workspace](docs/TaskZenSearch.md#choose-a-workspace).

```sh
todo-zen mcp --read-only --print-config
todo-zen mcp --list-tools
```

Use `todo-zen mcp --print-config` only for a client you trust to make edits. The server runs on demand.

The native Mac search window is a separate app. If you already have it, check `todo-zen spotlight status`, then use `todo-zen spotlight open`. [Mac setup and keyboard shortcuts](docs/TaskZenSearch.md#mac-search).

### What gets installed

- Each user gets an isolated uv tool environment and a `todo` executable, normally under `~/.local/bin`. No administrator privileges, Git clone or manual environment activation are needed.
- If uv is missing, the installer fetches a temporary [uv release](https://github.com/astral-sh/uv/releases/tag/0.13.15) for Intel or Apple Silicon Macs and x86-64 or ARM64 Linux. It verifies SHA-256 before extraction and removes the temporary binary on exit. This needs `curl`, `tar` and either `shasum` or `sha256sum`. On other architectures, [install uv](https://docs.astral.sh/uv/getting-started/installation/) first.
- The tool uses locked dependency versions and Python 3.12 by default. uv can download Python when needed. Its Python installation and package cache may be shared with other tools. The test suite runs on Python 3.11 through 3.15 on macOS. To pick an interpreter locally, use `TODO_PYTHON=3.11 ./install.sh`.
- The first install needs internet access. Daily task work stays local. If a different executable already occupies the destination, the installer stops before replacing it. Use `type -a todo` to check which copy your shell runs.

## Try without a global command

From the project folder, run `uv run --locked todo` or `uv run --locked todo tui`. This creates a local project environment. It uses the normal task folder unless you choose a profile.

## Try a separate profile

The following Bash and Zsh example gives the demo its own projects, history and backups. Run these commands in the same shell. Replace `todo` with `uv run --locked todo` if you skipped installation.

```sh
demo="$(mktemp -d)"
printf 'data_dir: "%s/data"\n' "$demo" > "$demo/config.yaml"
todo --config "$demo/config.yaml" add "Try the dashboard due today"
todo --config "$demo/config.yaml" tui
```

Use `todo --config "$demo/config.yaml" info` to see the selected profile and data folder. Drop `--config` to return to your usual profile. Keep the path if you want to return to the demo. A missing or malformed explicit configuration stops the command.

## Windows

Use the macOS/Linux command inside WSL. For native PowerShell, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run the following.

```powershell
uv tool install --python 3.12 --reinstall-package todo-cli "todo-cli @ https://github.com/Schaafd/todo_cli/archive/refs/heads/master.zip"
uv tool dir --bin
todo --version
todo tui
```

If necessary, add the directory printed by the second command to your user PATH and reopen the terminal. Rerun the first command to update. Use `uv tool uninstall todo-cli` to remove it. Native Windows stores projects under `%USERPROFILE%\.todo`. The direct uv command resolves dependencies from `pyproject.toml`. For the locked versions, use `uv run --locked todo` from a checkout.

## Shell completion

Skip this section if you prefer to type commands. For the current Bash or Zsh session, run `source ./completion_setup.sh` from this checkout. It installs the matching completion script, then loads it. Try typing `todo lis` and pressing Tab.

For future terminals, choose one setup below. You control edits to your shell startup file.

| Shell | Install once | Load in future sessions |
| --- | --- | --- |
| Zsh | `todo completion install --shell zsh` | Put `fpath=("$HOME/.todo/completions/zsh" $fpath)` before your existing `compinit` in `~/.zshrc`. If needed, follow it with `autoload -Uz compinit && compinit` |
| Bash | `todo completion install --shell bash` | Put `source "$HOME/.todo/completions/todo.bash"` in `~/.bashrc` |
| Fish | `todo completion install --shell fish` | Open a new shell. Fish loads `~/.config/fish/completions/todo.fish` automatically |

Use `todo completion show --shell zsh` to inspect the generated file. A custom `--path` works for both install and uninstall. The command refuses to replace a different script or follow a symlink. If you have an older generated script, review it and move it aside before reinstalling.

## Update

Close the dashboard. For an existing collection, copy `~/.todo` somewhere safe first. Include any custom configuration file, separate data folder and external backups. Saving an older Markdown project can normalize headings and add metadata. The installer itself leaves your data alone.

For the latest GitHub version, rerun the one-line install command or specify `update`.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh | sh -s -- update
```

For a local checkout, update its files first and run `./install.sh update`. Use `git pull --ff-only` only in a clean clone with the intended upstream. The installer never pulls or discards your edits. For a downloaded copy, run the installer in the new folder.

Check `todo --version`, `todo info` and `todo doctor validate`. You can also run `./install.sh status` in the checkout. For updates use this installer so the source and locked dependencies stay together.

If you use Task Zen, repeat the [Task Zen channel command](#task-zen-for-iphone-and-icloud-drive) for updates. If you have the Mac companion, keep its CLI executable path unchanged and reopen it after updating. Update the native app separately. A client using the same executable path picks up the new MCP tools on restart.

## Uninstall

If you connected an assistant, remove the server entry in the client first. For the Codex example, use `codex mcp remove task-zen`. If you installed a search companion, quit it and run `todo-zen spotlight uninstall` or `todo spotlight uninstall` with the original profile before removing the CLI. This clears its index and app bundle. [Complete steps](docs/TaskZenSearch.md#remove-the-integrations)

If you installed shell completion, remove its line from your shell profile and run `todo completion uninstall --shell zsh`, substituting `bash` or `fish` as appropriate. Then use any one of the following.

| What you have | Command |
| --- | --- |
| Terminal with curl | `curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh \| sh -s -- uninstall` |
| Local checkout | `./install.sh uninstall` |
| uv installed | `uv tool uninstall todo-cli` |

This removes the managed command and tool environment. Projects, settings, backups, your checkout and any development environment stay in place.

If you originally installed with pipx or pip, use the same manager that installed that copy. Check `pipx list` or `python -m pip show todo-cli` first, then `pipx uninstall todo-cli` or `python -m pip uninstall todo-cli` in the matching environment.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `todo` missing or the wrong version | Run `type -a todo`. Check the PATH line printed during installation and reopen the shell. In a checkout, run `./install.sh status`. |
| `uv` cannot resolve packages | Check network access, your configured package index and `uv --version`. Reinstall from a complete checkout including `uv.lock`. |
| Unexpected empty list | Run `todo --verbose list --all --limit 0`. Check the data directory and profile before adding tasks. |
| Invalid config | Open the named YAML file. Check indentation and use absolute paths for custom data folders. Keep a copy before editing. |
| Dashboard requires an interactive terminal | Run `todo tui` directly in a terminal. For pipes use `todo list --json` or `todo --plain`. |
| Hard-to-read colors or characters | Try `todo list --plain`, `todo --no-color` or `todo theme set one_light --high-contrast`. Use a UTF-8 terminal for the artwork. |
| File changed during editing | Close the stale editor, press `r`, inspect the latest task and reapply the intended change. |
| Unexpected behavior | Start with `todo doctor validate` and `todo doctor stats`. Use `todo --debug list` for diagnostics. Redact task content and paths before sharing logs. |
