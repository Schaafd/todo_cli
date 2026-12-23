# Task Zen outside the app

Use [Siri and Shortcuts on iPhone](../ios/TaskZenGuide/README.md#siri-and-spotlight), search on the Mac or connect a local assistant. Tasks stay in the workspace you pick.

[Install Task Zen](../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive) · [Mac search](#mac-search) · [Local MCP server](#local-mcp-server) · [Tool reference](#tool-reference) · [Remove the integrations](#remove-the-integrations)

## Choose a workspace

| Run | Workspace |
| --- | --- |
| `todo-zen info` | The shared iCloud Drive folder, usually **iCloud Drive → Task Zen** |
| `todo info` | Your regular local collection, usually `~/.todo` |
| `todo --config /absolute/path/to/config.yaml info` | One specific CLI profile |

The commands below use `todo-zen`. Substitute `todo` for a local-only collection. For a new shared folder, run `todo-zen --init` **once**. To reuse an existing folder, choose **Keep Downloaded** in Finder, then run `todo-zen info`. Set `TASK_ZEN_DIR` to the absolute folder path if you chose another location. Choose the same folder on iPhone in **Sync & backup**.

The CLI, Mac search window and MCP server all work with project Markdown. Task Zen on your iPhone handles Apple Reminders and scheduling notifications. Let iCloud finish transferring, then open the iPhone app and review any pending changes.

## Mac search

The native app is separate from the terminal download. If you already have **Task Zen Search** in `~/Applications`, check its status and open the window. Without the companion, use `todo-zen tui` and press `/` to search. The [local MCP server](#local-mcp-server) also works independently.

```sh
todo-zen spotlight status
todo-zen spotlight open
```

Launch the companion with **⌘Space**, type `Task Zen Search` and press Return. The regular `todo` profile uses **Todo Search**. Each app is tied to one workspace. Keep the executable path and profile unchanged across CLI updates.

| Action | How |
| --- | --- |
| Find a task | **⌘F** and type part of the title, a project, or `#42` for task 42. Press Return to select the first match. |
| Create a task | **⌘N**, type `Pay bills tomorrow at 4 pm #home`, then Return. Escape leaves the draft in the app until you return or quit. |
| Capture from another app | Select text and use **Services → Add to Task Zen**. Review the draft and click **Add**. In supported apps the command is also in the selection’s context menu. |
| Complete | Select a task and press **⌘Return** or click its circle. To undo your latest edit, run `todo-zen undo`. |
| Speak a task | Click the microphone or press **⇧⌘D**. Press it again to finish and review the text before choosing Add. |
| Choose the list side | Press **⇧⌘L** or click the split-pane button. The inspector hides automatically on narrow windows. |
| Block or unblock | Press **⇧⌘B**. A blocked task stays open. Choose Blocked to see just that work. |
| Delete | Select a task and press **⌘Delete**. Check its title before confirming. |
| Soundscapes | Click the note or press **⇧⌘M**. Choose the stream, rain or Satie. The slash means playback is off. |
| Tune task effects | Open the sliders. Give Done, Delete and Blocked their own motion, speed and tone. Try each on a sample. |
| Refresh | Press **⌘R**. The window also checks the folder for changes while open and refreshes when you return. |

The Mac asks for microphone and Speech Recognition access the first time you choose to dictate. It requires on-device speech support. When speech is unavailable, type in the same draft. A completed task leaves this open-work view. Run `todo-zen undo` to reverse the latest local edit. If the Mac warns that a task has changed, refresh and check its latest version first.

[Compare both layouts](https://schaafd.github.io/todo_cli/mac.html#compare-both-sides) · [Listen to the seven tones](https://schaafd.github.io/todo_cli/effects.html#try-it-here) · [Music credits](../ios/TaskZenGuide/Sound.md)

If a service is missing, open the companion once, check **System Settings → Keyboard → Keyboard Shortcuts → Services**, then reopen the source app. Some apps don’t expose text services.

### Mac Shortcuts and Siri

Run `todo-zen spotlight status` and look for **Mac Shortcuts included**. Some installations provide just the search window, keyboard commands and Services. The [widget guide](https://schaafd.github.io/todo_cli/widgets.html#set-up-the-action-button) explains the iPhone and iPad shortcuts, including **Speak to Task Zen** and **Start a Pomodoro**.

In **Shortcuts**, create a shortcut and search for **Task Zen Search**. The regular local profile uses **Todo Search**. Allow macOS a moment to discover the app after an update.

| Action | Example |
| --- | --- |
| Add a Task | Set **Task** to **Ask Each Time**. Say “Add a task in Task Zen Search” and enter `Visit the library tomorrow at 4 pm #study`. |
| Find Open Tasks | Search for `library`, a project or `#42`. Pass a result to the next action. |
| Open a Task | Choose the result to select it in the Mac window. |
| Complete a Task | Pick the task to complete. The action checks the task identity again before saving. |

Name a shortcut **Capture in Zen**. Type that name in [Spotlight](https://support.apple.com/en-ie/guide/shortcuts-mac/apd8d2af91df/10.0/mac/27), or use its Details panel in Shortcuts to [assign a keyboard shortcut or Quick Action](https://support.apple.com/en-lamr/guide/shortcuts-mac/apd163eb9f95/mac). The four actions run with the app in front. Save or cancel an active draft first. You can keep task indexing off.

For a keyboard-only capture from another app, **Services → Add to Task Zen** lets you review the selection first. In Shortcuts, **Add a Task** saves directly.

### Show individual tasks in Spotlight

Turn on **Show open tasks in Spotlight** at the bottom of the window. Search by title or project with **⌘Space**. A result opens the task in the companion. Only the title, project, display number and an opaque match key enter this app’s index. Notes, due dates and reminder links stay out. Mac and iPhone indexing choices are independent.

Leave the window open for updates. While the app is closed the Mac can show older results. Open the app again or run `todo-zen spotlight refresh` to rebuild them. The companion sets a seven-day expiration on indexed entries. A stale match can’t complete a task with a reused number.

You can also manage search from Terminal with the companion closed.

```sh
todo-zen spotlight status
todo-zen spotlight enable
todo-zen spotlight refresh
todo-zen spotlight disable
```

**Disable** clears the companion’s entries. Spotlight can independently find files you already keep in indexed folders.

## Local MCP server

The Model Context Protocol (MCP) lets a client work with this workspace. The client starts the server as a child process over standard input and output. No port, web server, separate account or background service is needed. Use a trusted client. A client can send the results to its model provider, including titles, notes or project descriptions.

### Connect Codex

Run this once from a terminal where `todo-zen --version` works.

```sh
codex mcp add task-zen -- "$(command -v todo-zen)" mcp
codex mcp get task-zen
```

Start a new Codex session and ask “Using Task Zen, preview ‘Pay bills tomorrow at 4 pm’ without saving it.” Then try “Show the open tasks in my Task Zen inbox.” Use `codex mcp get task-zen` first if the name might already be in use. Keep the host’s tool permissions in place. [Codex MCP configuration](https://developers.openai.com/codex/mcp/)

For read-only access, append `--read-only` to the first command when registering. If you use a custom shared folder, add `--env TASK_ZEN_DIR="$TASK_ZEN_DIR"` before the `--` separator. To change an existing registration, remove that entry first.

### Connect another client

```sh
todo-zen mcp --print-config
todo-zen mcp --print-config --read-only
```

Choose one configuration. Merge its `task-zen` entry into the client’s `mcpServers` section or copy the command, arguments and any environment variables into its stdio settings. Preserve other entries. The generated command is an absolute path. Restart the client after saving.

Running `todo-zen mcp` directly waits for protocol messages. Press Control+C to exit. You can inspect the client-facing tools without starting a server.

```sh
todo-zen mcp --list-tools
todo-zen mcp --list-tools --read-only
```

## Tool reference

For an offline local workspace, set up `todo-zen --local mcp --print-config --read-only`. To open an iCloud workspace with `todo-zen`, verify [Plus in Terminal](https://schaafd.github.io/todo_cli/plus.html#use-plus-in-a-mac-terminal) first. Boards, Week ahead and new subtask relationships check your plan when the action runs. The local server never imports purchase records. Only give clients a workspace you want them to read.

Read-only mode publishes 21 tools and the `taskzen://help/search` resource. Full mode adds 23 actions for 44 tools total. Use these only with a client you trust to change your data. The server exposes Task Zen operations within a single workspace. It cannot run shell commands, switch profiles, read credentials, install software or call external providers.

| Purpose | Read and preview |
| --- | --- |
| Workspace and projects | `workspace_info`, `list_projects`, `get_project` |
| Search, inspect and plan | `list_tasks`, `get_task`, `get_board`, `list_labels`, `recommend_tasks` |
| Preview, filters and history | `preview_task`, `saved_searches`, `recent_changes` |
| Calendar and reports | `get_agenda`, `get_insights`, `get_week_ahead`, `preview_reschedule`, `workspace_health`, `export_tasks` |
| Focus and schedules | `focus_status`, `focus_history`, `list_recurring`, `preview_recurring` |

| Purpose | Additional tools with write access |
| --- | --- |
| Create | `create_project`, `add_task`, `add_tasks` |
| Edit | `update_task`, `set_task_status`, `bulk_update`, `append_note`, `log_time` |
| Organize | `set_dependencies`, `move_task`, `reorder_task`, `edit_labels` |
| Focus and schedules | `start_focus`, `control_focus`, `create_recurring`, `change_recurring`, `generate_recurring`, `apply_reschedule` |
| Save and recover | `save_search`, `delete_search`, `backup_project`, `undo_last`, `delete_task` |

Use `preview_reschedule` with either `task_id` or `overdue=true`. Review the days, skipped tasks and capacity. To commit the same plan, send its `revision` and the same inputs to `apply_reschedule`. A changed plan needs a new preview.

Ask for a preview before making a batch change. One `add_task` can include a `subtasks` array. `add_tasks` and `bulk_update` accept up to 100 rows per call. The batch saves together and has one undo step. `list_tasks` defaults to open tasks. Use `view="all"` to include closed work and `next_offset` to request another page. [Search examples](../src/todo_cli/query_syntax.md)

For edits, read `get_task` first and send its `modified` value as `expected_modified` where supported. For deletion, confirm the task and send the exact current title and modification timestamp. A deletion makes a project backup first. To reverse the latest reversible local change, check `recent_changes` and pass that operation’s ID to `undo_last`. If another client edited the file, reload before continuing.

### Useful requests

| Ask the client | What it does |
| --- | --- |
| “Show deadlines and early alerts for the next three days.” | `get_agenda` shows both due and alert times, even if a reminder falls on the prior evening. On-time alerts share a row with their due time. |
| “Which project has the most open work? Show completions by day this week.” | `list_projects` summarizes each project. `get_insights` uses creation and completion dates still present in the workspace. |
| “Export my open design tasks as CSV.” | `export_tasks` returns text to the client. Choose CSV, a Markdown checklist, or JSON including notes. Each request returns up to 100 rows. |
| “Run a 20-minute focus session on task 42.” | `start_focus` runs while the MCP connection stays open. `focus_status` returns an ID for pause, resume, finish or interrupt via `control_focus`. A finished session appears in `todo-zen focus history`. A disconnect ends an unsaved timer. Task status and logged minutes change separately. |
| “Add the proof tag to tasks 10 and 12. Keep the other tags.” | `edit_labels` adds or removes just those tags or contexts in a single undoable batch. |
| “Check for broken links and duplicate IDs.” | `workspace_health` checks the local task graph. It leaves files unchanged. |

For **repeat on completion** in Task Zen, set a task’s `recurrence` to `daily`, `weekdays`, `weekly`, `monthly` or `yearly`. Use Task Zen on the phone to sync the open task before completing it from another device. The phone creates the next occurrence on completion or sync.

For **scheduled batches** like the terminal’s `todo recurring` command, use `create_recurring` with a literal title, a pattern like `every Monday` and optional `max_occurrences` or `through`. `preview_recurring` shows up to 100 due tasks from all active schedules. Check the rows before passing its `review` value and the same `days` window to `generate_recurring`. Preview again to continue a large batch. Generation advances the schedules and has no single-step undo. `change_recurring` can pause, resume or remove a schedule. It leaves generated tasks in place.

## Remove the integrations

Quit Task Zen Search. Remove the MCP entry in the client where you added it. For Codex and the shared Mac companion, use the following commands before removing the CLI.

```sh
codex mcp remove task-zen
todo-zen spotlight uninstall
```

Use `todo spotlight uninstall` if you installed **Todo Search** too. The uninstaller leaves any personal development certificate in Keychain. Uninstalling clears that app’s Spotlight results and removes its bundle. The project Markdown, CLI profiles and backups stay in place. [Remove the CLI](../INSTALLATION.md#uninstall)
