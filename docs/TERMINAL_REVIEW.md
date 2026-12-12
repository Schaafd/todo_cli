# Terminal review · 0.3.0

The fastest way to check the changes is to [try a separate profile](../INSTALLATION.md#try-a-separate-profile). Run `todo` for the day's agenda and `todo tui` for the keyboard workspace. The dashboard in these examples uses fictional projects.

![The keyboard dashboard with nine views, the active task list, a task inspector and a persistent shortcut strip.](images/dashboard.png)

## Audit and changes

| Area | What could go wrong | What changed |
| --- | --- | --- |
| First run and startup | A simple help or list request imported unrelated features. Command registration was duplicated and some shortcuts reached obsolete handlers | A single command map loads groups on demand. The splash shows the date, open, overdue, due today, progress and next actions. It returns control without an animation or timer |
| Finding work | List output, date groups, search and interactive views gave different clues about priority and due dates | Pins, due dates, priority and ID determine the agenda. Local calendar days determine overdue state. Nine views, a live filter, visible sorting and a task inspector make the selection and its context visible together |
| Editing | Keys were hard to discover. A dialog could act on a stale selection or lose a field edited elsewhere | Arrows, Tab, Enter, Escape, Space, Undo and a contextual key strip work together. The editor stages subtasks and checks the latest file before saving. Delete needs confirmation |
| Accessibility | An icon, a color or a clipped title could carry the only useful information | Text priorities and dates, a visible selection bar, full task details, compact layouts, high contrast, colorblind-safe palettes, plain output and JSON provide multiple ways to read a task. No special font is needed |
| Project files | Rewriting a checklist could lose notes, timestamps, dependencies or user-authored content. A custom config could fall back to the wrong data directory | The Markdown reader handles older files and current metadata, skips fenced examples and retains additional prose and front matter. Explicit profiles fail clearly. Writes use locks and atomic file replacement |
| IDs, undo and recovery | Reused IDs across projects could target the wrong task. An undo could overwrite later work. A restore could collide with retained tasks | New IDs span projects, including voice captures and tasks added through the older entry point. Ambiguity stops the operation. Multi-task edits record a shared undo step. Restore verifies the snapshot, checks retained IDs and creates a safety copy |
| Search and planning | Ambiguous filters, quoted text, incomplete expressions and recurring dates were hard to predict | Search checks syntax and supports grouping, exclusions and date ranges. Recurrence generation has a preview, limits and persisted progress. Dependency changes update both ends |
| Reports and exports | Some values were placeholders. Large reports repeated scans. Long or special titles could break output | Measured time, dates and completion drive the reports. Unknown indicators remain empty. Project summaries and recommendation lookups reuse indexes. Eight export formats have regression checks. Existing output needs explicit replacement |
| Sync and secondary interfaces | Incomplete listings could look like deletions. Sync errors could report success. Web edits could reuse an ID or reopen the wrong profile | Device and app sync keep missing items safe, record conflicts and surface failed operations. The Todoist adapter handles [API v1](https://developer.todoist.com/api/v1/) pagination and field names. Local web edits use the same storage rules as the CLI. Reload preserves the selected profile |
| Installation | A checkout could work while a built wheel lacked styles and themes. Installation steps varied across guides | A single installer works directly from GitHub or a checkout. It verifies a temporary uv download when necessary and refuses to replace unrelated executables. The source archive includes the lockfile, installer, completion helper and guides. A wheel check compares the packaged code and assets to source bytes |

## Upgrade behavior

Make a snapshot and copy your data directory before the first edit with the new version. The installer leaves projects alone. Saving an older file can normalize headings, reorder free-form prose above task sections and add metadata comments. Keep those comments when editing by hand. A backup of projects alone excludes account settings, history, mappings and recurrence templates.

`todo list` defaults to the first 50 open tasks. For every task, including closed tasks, use `todo list --all --limit 0 --json`. When scripting, use IDs from that profile and check the process exit status. For a line-oriented interface, start with `todo --plain` and `todo list --plain`.

A local profile cannot isolate a system keyring or a signed-in account. Provider sync is optional. Missing results do not authorize deleting the corresponding task. See [provider behavior](MULTI_APP_SYNC_OVERVIEW.md) before enabling a connection.

## Verification

The [startup benchmark](performance_baseline.md) compares four commands in fresh processes with 0, 100, 1,000 and 10,000 tasks. The [developer guide](../WARP.md) gives the exact commands to rerun the automated checks.

| Check | Coverage |
| --- | --- |
| Automated suite | Markdown round trips, malformed profiles, concurrent writes, stale changes, recovery, CLI parsing, keyboard interactions, reports, recurrence, exports, API routes and provider simulations |
| Pseudo-terminal | Start the installed executable, change views, open help, capture, edit, filter, complete, undo, resize through 80×24, 130×32 and 52×16, quit and verify the shell screen and saved records |
| Visual review | [Splash](images/splash.png), [wide dashboard](images/dashboard.png), [small pane](images/compact.png), [editor](images/editor.png), built-in themes and accessibility settings |
| Distribution | Build from source, compare package files, install in an isolated home with spaces in its path, update, install and remove completion, uninstall and compare the project and configuration bytes |
| Optional workflows | Two temporary file profiles, local Git clones, temporary calendar files, a loopback web server, simulated HTTP and Apple app responses, simulated email delivery |

## Boundaries of the checks

This review used macOS and disposable task data. The automated workflow also targets Linux. Windows terminals, physical screen readers, live third-party accounts, real Apple app permissions and delivery to a real mailbox were outside the local checks. Plain output and keyboard tests help with accessibility but cannot establish screen-reader compatibility.

Atomic replacement protects an individual file. The application can roll back a failed grouped edit, but a power loss during a multi-file save can still require restoring a backup. Keep separate copies of important data. PDF export uses a limited built-in font. Use HTML for wider character coverage.

[Return to the quick start](../README.md) · [Guide index](PROJECT_STATUS.md)
