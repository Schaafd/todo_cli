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

For a short update, run `todo brief`. Check one task with `todo brief 12` or try `todo brief --list overdue --json` for a script. These summaries omit notes, attachments and custom fields.

## Task Zen for iPhone, iPhone Duo, iPad and Mac

[Read the illustrated Task Zen guide](https://schaafd.github.io/todo_cli/) · [Your first five minutes](https://schaafd.github.io/todo_cli/start.html) · [iCloud Drive](https://schaafd.github.io/todo_cli/icloud.html) · [Apple Reminders](https://schaafd.github.io/todo_cli/reminders.html) · [Terminal commands](https://schaafd.github.io/todo_cli/commands.html) · [Offline guide](https://schaafd.github.io/todo_cli/task-zen-guide.zip)

[Task Zen](ios/TaskZenGuide/README.md) opens these same Markdown projects on iPhone. Choose a landscape and a score in Calm mode or switch to the keyboard dashboard in Terminal mode. You can also pair a project with an Apple Reminders list. Both connections are optional.

[Install or update Task Zen](https://schaafd.github.io/todo_cli/install.html). Then [find the microphone and slashed music note](https://schaafd.github.io/todo_cli/lists.html#find-the-controls), move the list to either side of a wide display and [preview a portal](https://schaafd.github.io/todo_cli/scenes.html#preview-a-portal). [Try all four task effects and seven sounds](https://schaafd.github.io/todo_cli/effects.html) without changing a task.

You can also [spread overdue work across quieter days](https://schaafd.github.io/todo_cli/planning.html), create a Calendar event, [format a title and attach a clip](https://schaafd.github.io/todo_cli/writing.html), or [preview three scene and sound packs](https://schaafd.github.io/todo_cli/scenes.html#hear-the-three-packs). Each pack is a separate $2.99 U.S. purchase. TestFlight purchases only apply to the beta.

[Put Task Zen on your Home Screen](https://schaafd.github.io/todo_cli/widgets.html). Choose from six layouts, from a single task to an extra-large iPad dashboard. With Plus, assign **Speak to Task Zen** to the iPhone Action Button to capture a task or start a Pomodoro by voice. Recognition runs on the device. You can type if speech is unavailable.

The free app includes timed reminders, natural-language batches, four backgrounds, [adjustable portal transitions](ios/TaskZenGuide/README.md#try-a-transition), [offline soundscapes](ios/TaskZenGuide/README.md#soundscapes) and [optional Spotlight search](ios/TaskZenGuide/README.md#siri-and-spotlight). Tap the [Focus clock](ios/TaskZenGuide/README.md#start-a-focus-session) to start or pause. [My songs](ios/TaskZenGuide/README.md#my-songs) plays selected Music library tracks and keeps links to songs on Spotify and Apple Music.

For a one-time transfer, use **… → Import & export** on iPhone. [Choose a file format](ios/TaskZenGuide/README.md#import-and-export) and review the tasks before adding them. Keep exports outside your iCloud Drive projects folder.

Sign in with Apple is optional. [Task Zen Plus](https://schaafd.github.io/todo_cli/plus.html) adds [task automations for Siri and Shortcuts](https://schaafd.github.io/todo_cli/siri.html), iCloud Drive sync, seven background collections, new subtasks, boards and Week ahead. Eligible U.S. customers can try either plan free for seven days, then pay $4.99 per month or $49.99 per year. Apple Reminders, manual file transfers and offline tasks stay free.

[See the app and listen](ios/TaskZenGuide/README.md) · [TestFlight for invited testers](ios/TaskZenGuide/TestFlight.md) · [Share projects through iCloud Drive](ios/TaskZenGuide/README.md#share-projects-through-icloud-drive) · [Use Task Zen on a Mac](ios/TaskZenGuide/README.md#try-it-on-a-mac)

[Customer support](ios/TaskZenGuide/Support.md) · [Privacy policy](ios/TaskZenGuide/Privacy.md) · [Security and reliability review](ios/TaskZenGuide/Audit.md) · [What to test](ios/TaskZenGuide/WhatToTest.txt)

### Connect the terminal to Task Zen on your Mac

The stable installer includes both `todo` and `todo-zen`. If you follow the Task Zen channel, this install and update command continues to work.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen sh -s -- update
```

Try `todo-zen --local tui` for free. Press **a** to add, **Space** to complete, **u** to undo and **:** to find an action. Use `--local` before any task command for that same workspace.

The `todo` and `todo-zen` commands are free, including boards, subtasks, Week ahead and access to your iCloud files. Use `todo-zen info` to check the folder. Run `todo-zen --init` **only to create a new folder**. For automatic sync [connect that folder in the Apple app](https://schaafd.github.io/todo_cli/icloud.html) with Plus. The commands below work on the shared folder. For a separate local workspace, add `--local` after `todo-zen`.

```sh
todo-zen add "Pay all my bills tomorrow at 4 pm" -p home
todo-zen edit 1 --at 16:00 --remind 30m   # replace 1 with the ID printed above
todo-zen --plain list
```

Times follow the local clock. The dashboard shows an asterisk next to a time with an alert. Use `e` to change the due day, time or reminder. The shared dashboard refreshes every 15 seconds while idle. Press `r` for an immediate reload. Task Zen schedules alerts after it receives the change. [How timed tasks and Reminders work](ios/TaskZenGuide/README.md#share-projects-through-icloud-drive)

Prefer a browser on the same Mac? Run `todo-zen web start` and open [the local dashboard](http://127.0.0.1:8000). Edit a task to set its day, time and alert. **Board** shows the five Task Zen columns and their manual order. Return to **Tasks** to reload changes. Keep the server on the default loopback address and press Ctrl+C to stop it. Task Zen on iPhone handles Apple Reminders and notification delivery.

### Use Mac search or a local assistant

The public terminal includes MCP and can connect to an existing Mac companion. Native app builds are distributed separately. [Setup, permissions and removal](docs/TaskZenSearch.md)

| I want to… | Run |
| --- | --- |
| Open an installed Mac companion | `todo-zen spotlight status`, then `todo-zen spotlight open` |
| Use the shared workspace with an MCP client | `todo-zen mcp --print-config` |
| Let a client read and preview only | `todo-zen mcp --read-only --print-config` |
| See the complete tool list | `todo-zen mcp --list-tools` |

Use `todo` in place of `todo-zen` for the ordinary local profile. An existing Mac companion can put open tasks in Spotlight and capture selected text from other apps. Supported builds include [four native Siri and Shortcuts actions](docs/TaskZenSearch.md#mac-shortcuts-and-siri). MCP runs on demand over standard input and output. The full configuration permits task changes.

## Find a Task Zen action

From `todo-zen --local tui`, press **:** and type a few letters, or use a key below. The [five-minute walkthrough](https://schaafd.github.io/todo_cli/start.html) has an interactive example that leaves your tasks untouched.

| Key | What happens |
| --- | --- |
| **v** | Choose a project. Filter the actions menu for **Lists** to switch views. |
| **Shift A** | Enter several tasks. **Ctrl S** reviews, then saves. |
| **y** / **Shift Y** | Preview a new date for this task or rebalance overdue work. |
| **f** / **Space** | Open Focus, then start, pause or resume the clock. |
| **b** / **w** | Open the board or Week ahead. Move a card with **1–5** and reorder with **Shift ↑ / ↓**. |
| **F2** | Practice adding, completing and undoing a task. Nothing is saved. |
| **:** then `fits` | See up to four available tasks. Use **← / →** for minutes and **e** for energy. Try `todo-zen --local fits 25 --energy low` in the shell. |
| **:** then `media` | Attach a local JPEG or video or add an HTTPS link to the description. [Opening and detaching files](https://schaafd.github.io/todo_cli/mac.html#share-a-link-or-keep-a-photo-local). |
| **:** | Find **Format**, **Import**, **Export**, **Calendar** or **Repeat**. |
| **Esc** / **q** | Back out of a panel or quit from the main list. |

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
| Shift+B | Block the task or return it to Pending |
| Shift+L | Swap the task list and panels on wide screens |
| Shift+V | Speak a task with an optional local voice model and review before adding |
| Shift+M | Choose a soundscape. Press 1–3 to play or 0 to stop |
| `,` | Display & effects. Choose list side, keep completed tasks in Today or set animation, speed, tone and bell per action |
| `d` or Delete | Ask to delete. Press `y` to confirm, `n` or Esc to cancel |
| `u` or Ctrl+Z | Undo the last recorded change |
| `r` | Reload files after edits elsewhere |
| `?` or F1 | Open the scrollable keyboard guide |
| Esc / `q` | Back out of the current panel / quit from the list |

Press Ctrl+S in **Display & effects** to save, or Esc to cancel. Task sounds and the bell start off. The [illustrated Mac guide](https://schaafd.github.io/todo_cli/mac.html) covers offline voice, playback and the optional desktop app.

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
| `todo block 12` / `todo unblock 12` | | Set or clear Blocked without editing dependencies |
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

Rerun your [stable](#get-started) or [Task Zen](#connect-the-terminal-to-task-zen-on-your-mac) installer to stay on the same channel. To uninstall without a checkout, run the following.

```sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/master/install.sh | sh -s -- uninstall
```

From a checkout, use `./install.sh update` after updating the files, or `./install.sh uninstall` to remove the tool. Tasks, settings and backups stay in place. Read the [upgrade notes](INSTALLATION.md#update) before editing older projects.

## Go deeper

[All guides](docs/PROJECT_STATUS.md) · [Reports and time tracking](docs/analytics_guide.md) · [Calendar files](docs/CALENDAR_SYNC.md) · [Folder sync](docs/BIDIRECTIONAL_SYNC.md) · [Terminal review](docs/TERMINAL_REVIEW.md) · [Benchmarks](docs/performance_baseline.md) · [Development](WARP.md) · [Changes](CHANGELOG.md) · [License](LICENSE)
