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

On macOS 14 or later, install [Apple’s Command Line Tools](https://developer.apple.com/xcode/resources/) if necessary with `xcode-select --install`. Once the tools are ready, run these commands.

```sh
todo-zen spotlight install
todo-zen spotlight open
```

The first command builds **Task Zen Search** in `~/Applications`, signed locally on this Mac. Launch it again with **⌘Space**, type `Task Zen Search` and press Return. The regular `todo` profile installs a separate **Todo Search** app. Each app is tied to one workspace. To change profiles, uninstall with the original profile first.

| Action | How |
| --- | --- |
| Find a task | **⌘F** and type part of the title, a project, or `#42` for task 42. Press Return to select the first match. |
| Create a task | **⌘N**, type `Pay bills tomorrow at 4 pm #home`, then Return. Escape leaves the draft in the app until you return or quit. |
| Capture from another app | Select text and use **Services → Add to Task Zen**. Review the draft and click **Add**. In supported apps the command is also in the selection’s context menu. |
| Complete | Select a task and press **⌘Return** or click its circle. To undo your latest edit, run `todo-zen undo`. |
| Refresh | Press **⌘R**. The window also checks the folder for changes while open and refreshes when you return. |

If a service is missing, open the companion once, check **System Settings → Keyboard → Keyboard Shortcuts → Services**, then reopen the source app. Some apps don’t expose text services.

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

Read-only mode publishes the first 11 tools and the `taskzen://help/search` resource. Full mode adds 16 actions. Use these only with a client you trust to change your data. The server exposes Task Zen operations within a single workspace. It cannot run shell commands, switch profiles, read credentials, install software or call external providers.

| Purpose | Read and preview |
| --- | --- |
| Workspace and projects | `workspace_info`, `list_projects`, `get_project` |
| Search, inspect and plan | `list_tasks`, `get_task`, `get_board`, `list_labels`, `recommend_tasks` |
| Preview, filters and history | `preview_task`, `saved_searches`, `recent_changes` |

| Purpose | Additional tools with write access |
| --- | --- |
| Create | `create_project`, `add_task`, `add_tasks` |
| Edit | `update_task`, `set_task_status`, `bulk_update`, `append_note`, `log_time` |
| Organize | `set_dependencies`, `move_task`, `reorder_task` |
| Save and recover | `save_search`, `delete_search`, `backup_project`, `undo_last`, `delete_task` |

Ask for a preview before making a batch change. One `add_task` can include a `subtasks` array. `add_tasks` and `bulk_update` accept up to 100 rows per call. The batch saves together and has one undo step. `list_tasks` defaults to open tasks. Use `view="all"` to include closed work and `next_offset` to request another page. [Search examples](../src/todo_cli/query_syntax.md)

For edits, read `get_task` first and send its `modified` value as `expected_modified` where supported. For deletion, confirm the task and send the exact current title and modification timestamp. A deletion makes a project backup first. To reverse the latest reversible local change, check `recent_changes` and pass that operation’s ID to `undo_last`. If another client edited the file, reload before continuing.

## Remove the integrations

Quit Task Zen Search. Remove the MCP entry in the client where you added it. For Codex and the shared Mac companion, use the following commands before removing the CLI.

```sh
codex mcp remove task-zen
todo-zen spotlight uninstall
```

Use `todo spotlight uninstall` if you installed **Todo Search** too. Uninstalling clears that app’s Spotlight results and removes its bundle. The project Markdown, CLI profiles and backups stay in place. [Remove the CLI](../INSTALLATION.md#uninstall)
