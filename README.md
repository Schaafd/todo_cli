# Todo CLI · Productivity Ninja

Run `todo` to see what needs attention and get your prompt back. Run `todo tui` to stay in the dashboard and edit tasks with the keyboard. Projects live in local Markdown files. Daily use works offline.

![Three-line mint, blue and violet wordmark, progress, pinned work, overdue tasks and the next seven days.](docs/images/splash.png)

## Get started

On macOS, Linux or WSL, paste one command into your terminal.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh | sh
```

Already have this folder? Run `./install.sh` instead. The installer handles Python and uv. No clone, admin access or account needed. If it prints an `export PATH` line, run that line once in the current shell. [Inspect the installer](install.sh) · [Windows instructions](INSTALLATION.md#windows)

```sh
todo add "Proof the cover #press @print due today ~high"
todo
todo tui
```

In the dashboard, press `a`, type `Send proofs #press due tomorrow` and press Enter. Use the arrows to select a task, Space to finish it, `u` to undo and `q` to quit. Press `?` whenever you need the keys.

[Installation, updates and removal](INSTALLATION.md) · [Command guide](docs/commands.md) · [Search syntax](src/todo_cli/query_syntax.md) · [Troubleshooting](INSTALLATION.md#troubleshooting)

## Task Zen for iPhone and iPhone Duo

[Task Zen](ios/TaskZenGuide/README.md) opens these same Markdown projects on iPhone. Choose a landscape and a score in Calm mode or switch to the keyboard dashboard in Terminal mode. You can also pair a project with an Apple Reminders list. Both connections are optional.

The free app includes timed reminders, natural-language batches, four backgrounds, [adjustable portal transitions](ios/TaskZenGuide/README.md#try-a-transition), [offline soundscapes](ios/TaskZenGuide/README.md#soundscapes) and [Siri, Shortcuts and Spotlight](ios/TaskZenGuide/README.md#siri-and-spotlight). Tap the [Focus clock](ios/TaskZenGuide/README.md#start-a-focus-session) to start or pause. [My songs](ios/TaskZenGuide/README.md#my-songs) plays selected Music library tracks and keeps links to songs on Spotify and Apple Music.

For a one-time transfer, use **… → Import & export** on iPhone. [Choose a file format](ios/TaskZenGuide/README.md#import-and-export) and review the tasks before adding them. Keep exports outside your iCloud Drive projects folder.

Sign in with Apple is optional. [Task Zen Plus](ios/TaskZenGuide/README.md#task-zen-plus) adds seven scene packs, subtask creation and boards. Eligible US customers can try either plan free for seven days, then pay $4.99/month or $49.99/year. The CLI works independently of the iPhone subscription.

[See the app and listen](ios/TaskZenGuide/README.md) · [TestFlight for invited testers](ios/TaskZenGuide/TestFlight.md) · [Build in Xcode](ios/TaskZenGuide/README.md#run-on-iphone) · [Share projects through iCloud Drive](ios/TaskZenGuide/README.md#share-projects-through-icloud-drive) · [Try the Mac preview](ios/TaskZenGuide/README.md#try-it-on-a-mac)

### Get the Task Zen beta on your Mac

The installer above follows the stable CLI. To install or update this branch with iCloud support, use this command.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen sh -s -- update
```

Run `todo-zen --init` **only for a new workspace**. Otherwise, run `todo-zen info` to check the existing iCloud Drive folder. Choose the same **Task Zen** folder in **Sync & backup** on your iPhone. Open `todo-zen tui` to work there. Your usual `todo` profile stays separate.

```sh
todo-zen add "Pay all my bills tomorrow at 4 pm" -p home
todo-zen edit 1 --at 16:00 --remind 30m   # replace 1 with the ID printed above
todo-zen --plain list
```

Times follow the local clock. The dashboard shows an asterisk next to a time with an alert. Use `e` to change the due day, time or reminder. The shared dashboard refreshes every 15 seconds while idle. Press `r` for an immediate reload. Task Zen schedules alerts after it receives the change. [How timed tasks and Reminders work](ios/TaskZenGuide/README.md#share-projects-through-icloud-drive)

Prefer a browser on the same Mac? Run `todo-zen web start` and open [the local dashboard](http://127.0.0.1:8000). Edit a task to set its day, time and alert. **Board** shows the five Task Zen columns and their manual order. Return to **Tasks** to reload changes. Keep the server on the default loopback address and press Ctrl+C to stop it. Task Zen on iPhone handles Apple Reminders and notification delivery.

### Use Mac search or a local assistant

With the Task Zen beta installed and a folder selected, try either option. [Setup, permissions and removal](docs/TaskZenSearch.md)

| I want to… | Run |
| --- | --- |
| Search on a Mac | `todo-zen spotlight install`, then `todo-zen spotlight open` |
| Use the shared workspace with an MCP client | `todo-zen mcp --print-config` |
| Let a client read and preview only | `todo-zen mcp --read-only --print-config` |
| See the complete tool list | `todo-zen mcp --list-tools` |

Use `todo` in place of `todo-zen` for the ordinary local profile. You can put open tasks in Spotlight and capture selected text from other apps. A Mac with an Apple Development identity can also install [four native Siri and Shortcuts actions](docs/TaskZenSearch.md#mac-shortcuts-and-siri). MCP runs on demand over standard input and output. The full configuration permits task changes.

## Your workspace

![Keyboard dashboard with numbered views, selected task, project, due date, inspector, task counts and shortcut strip.](docs/images/dashboard.png)

The first number in a task row is its ID. Priorities run from P1 (critical) through P2 (high), P3 (medium) and P4 (low). A diamond marks a pin. An open circle means pending, a half circle means in progress and an exclamation mark means blocked.

A task pinned and due today appears once in the splash, under Pinned. It still counts toward Today. The progress bar compares completed tasks with completed plus open work. Archived and cancelled tasks stay out of that total.

| In the task list | What happens |
| --- | --- |
| ↑ ↓ or `k` `j` | Select the previous or next task |
| ← → or `h` `l` | Switch views |
| `1` … `9` | Jump to All open, Today, Overdue, Pinned, Next 7 days, No date, In progress, Blocked or Completed |
| Home / End or `g` / `G` | Jump to the first or last task |
| Page Up / Page Down | Move by a screenful |
| `/` or Ctrl+F | Filter the current view as you type. Enter keeps the filter. Esc clears it |
| `s` | Cycle agenda, priority, ID, title and manual order |
| Shift+↑ / Shift+↓ | Move the selected task up or down in Manual order. `u` undoes a move |
| `a` / `n` | Add in one line / open the full editor |
| `i` | Read full details and notes, including on narrow screens |
| Enter or `e` | Edit the selection |
| Space or `x` | Complete a task or reopen it from view 9 |
| `p` | Pin or unpin |
| `d` or Delete | Ask to delete. Press `y` to confirm, `n` or Esc to cancel |
| `u` or Ctrl+Z | Undo the last recorded change |
| `r` | Reload files after edits elsewhere |
| `?` or F1 | Open the scrollable keyboard guide |
| Esc / `q` | Back out of the current panel / quit from the list |

In the editor, Tab and Shift+Tab move between fields. Ctrl+S saves and closes. The Save button keeps the editor open. Ctrl+N adds a subtask. Save its parent to commit staged children. In a date picker, arrows move by day or week, Page Up and Page Down switch months, `t` sets today, `c` clears, Enter picks and Esc cancels.

[See the task editor](docs/images/editor.png) · [See the compact layout](docs/images/compact.png)

## Work from the prompt

Use the IDs from `todo list` in place of the example ID `12`.

| Command | Shortcut | Purpose |
| --- | --- | --- |
| `todo add "Read proofs #press due Friday"` | `todo a` | Recognize project, date and other fields |
| `todo quick "Call @home on Friday"` | | Keep every character in the title |
| `todo list` | `todo ls`, `todo l` | Show the first 50 open tasks across projects |
| `todo today` | `todo t` | Show all open tasks due today |
| `todo show 12` | | Read details, dates and notes |
| `todo edit 12 Revise cover` | `todo e` | Change the title or use field options |
| `todo done 12` | `todo x` | Complete a task |
| `todo reopen 12` | | Return a closed task to pending |
| `todo pin 12` | | Toggle a pin |
| `todo search 'is:open tag:print'` | `todo s`, `todo find` | Search across projects, including closed work unless filtered |
| `todo delete 12` | `todo rm` | Ask before deleting |
| `todo undo` | `todo u` | Reverse one recorded change |
| `todo info` | | Check the active profile, data folder and project count |
| `todo tui` | `todo ui` | Open the keyboard dashboard |

Quote text containing shell punctuation. Use `todo add --dry-run "Call June @phone due tomorrow"` to check the parser, or `todo add --interactive` for field-by-field prompts. Explicit field options work with both `add` and `quick`.

```sh
todo a Review cover -p press --due tomorrow --priority high -t print -c office
todo list --overdue --sort priority
todo list -p press --all --limit 0
todo search 'is:open (priority:high OR priority:critical)' --save urgent
todo s @urgent
todo recommend --time 30 --energy medium --explain
todo help bulk
```

## Choose what you see

```sh
todo --no-banner
todo list --plain
todo list --all --limit 0 --json
todo dashboard --json
todo theme list
todo theme preview nord
todo theme set nord --high-contrast --colorblind-safe
```

Use `--plain` for line-by-line output with words for status, priority and dates. Use `--no-color` or set `NO_COLOR=1` to keep the layout without color. `TERM=dumb` selects plain output. The fullscreen dashboard adapts to a split pane and shows a separate inspector when there is room. No icon font is required.

Use `--json` when a script needs complete fields. List and search return arrays. Show returns one task. Dashboard returns counts and open tasks. Errors go to standard error. The list limit also applies to JSON.

## Look after your data

A first run creates `~/.todo/config.yaml` and `~/.todo/projects/`. Keep the HTML comments on task lines if you edit Markdown by hand. They preserve IDs and fields such as notes and dependencies. Reload the dashboard with `r` after external edits.

```sh
todo backup create --name before-update
todo backup verify
todo backup list
```

A project backup covers tasks and project metadata. Copy the whole `~/.todo` folder separately for settings, saved queries, recurrence rules and history. The CLI and dashboard share the last 100 recorded operations. Undo checks for newer edits before applying a reversal. A restore starts a fresh history. See [backup and restore](docs/commands.md#back-up-and-restore).

## Update or uninstall

Rerun your [stable](#get-started) or [Task Zen beta](#get-the-task-zen-beta-on-your-mac) installer to stay on the same channel. To uninstall without a checkout, run the following.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh | sh -s -- uninstall
```

From a checkout, use `./install.sh update` after updating the files, or `./install.sh uninstall` to remove the tool. Tasks, settings and backups stay in place. Read the [upgrade notes](INSTALLATION.md#update) before editing older projects.

## Go deeper

[All guides](docs/PROJECT_STATUS.md) · [Reports and time tracking](docs/analytics_guide.md) · [Calendar files](docs/CALENDAR_SYNC.md) · [Folder sync](docs/BIDIRECTIONAL_SYNC.md) · [Terminal review](docs/TERMINAL_REVIEW.md) · [Benchmarks](docs/performance_baseline.md) · [Development](WARP.md) · [Changes](CHANGELOG.md) · [License](LICENSE)
