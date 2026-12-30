# Using Todo CLI

[First session and keyboard controls](../README.md) · [Install and profiles](../INSTALLATION.md) · [Search](../src/todo_cli/query_syntax.md) · [Reports](analytics_guide.md)

Run `todo -h` for the command map. Both `todo help recurring create` and `todo recurring create -h` show arguments, options and defaults. Put profile and debugging options before the command, as in `todo --config ~/studio.yaml --verbose list`. Replace task IDs in examples with your own.

## Task Zen commands

Use `todo-zen --local` in front of a task command to work offline. Leave out `--local` for a connected folder. The same commands work on the standalone `todo` profile. [See the in-app Terminal commands](https://schaafd.github.io/todo_cli/commands.html) when working on iPhone or iPad.

| Try this from a shell | Expected result |
| --- | --- |
| `todo-zen --local tui` | Press **:** to search commands or **?** to see keys. |
| `todo-zen --local batch "Water plants; Order coffee"` | Preview two tasks. Append `--apply` to save them together. Use `--steps` to review subtasks under a parent. |
| `todo-zen --local repeat 12 weekdays` | Choose `daily`, `weekdays`, `weekly`, `monthly`, `yearly` or `off`. Completion creates the next occurrence. Use `undo` to reverse both changes. |
| `todo-zen --local reschedule 12` | Suggest a day for one task. Use `--start 2027-04-02` and `--fixed` for a specific day. |
| `todo-zen --local reschedule --overdue --weekdays --tasks 5 --minutes 240` | Spread overdue tasks over weekdays using count and time budgets. Review before `--apply`. Use `undo` to reverse the batch. |
| `todo-zen --local calendar event 12 -o time.ics --open-after` | Create a title-only time block in a new calendar file and review it in your calendar app. |
| `todo-zen --local style 12 bold --phrase "proofs"` | Format a unique phrase. Choose `--description` for notes. Try italic, highlight, underline, code, strike or clear. |
| `todo-zen --local export json -o tasks.json` | Save a copy. JSON retains the most fields. CSV, TSV, Markdown, plain text and ICS work for transfer too. |
| `todo-zen --local import tasks.json` | Preview additions. Existing matches are skipped. Use `--flatten` to separate steps. Use `--apply` only after review. |
| `todo-zen --local board` / `todo-zen --local week` | View tasks by status or compare remaining estimates over the next seven days. Both commands are free. |
| `todo-zen open voice --link` | Print a navigation link to a draft. A link never starts recording. |
| `todo-zen info` | Check which folder is connected. Both Terminal commands work without a plan. [Compare with the Apple app](https://schaafd.github.io/todo_cli/plus.html#free-terminal-commands). |

The web interface stays on the local computer by default. The standalone `todo web start --allow-lan --host ADDRESS` option exposes an unauthenticated server and should only be used on a trusted network. Task Zen and iCloud workspaces require a local connection. If the server reloads with a private profile, remote browsers lose access, including live updates.

## Capture

```sh
todo add "Check proofs #press @print @office +june ~high due tomorrow est:30m"
todo add "Pack film due Friday" --dry-run
todo add --interactive
todo quick "Show @home and #press literally" -p studio --due today
todo quick -- "--title beginning with dashes"
```

| Input to `add` | Stored field |
| --- | --- |
| `#press` | Project. Use `-p "Writing room"` for a name with spaces. An inline project takes precedence over `-p` |
| `@print` | Tag. Repeat for more tags |
| `@home`, `@work`, `@office`, `@phone`, `@computer`, `@errands`, `@online` | Context. Extra names come from `custom_contexts` in your config |
| `+june` | Local assignee label. Adding it sends no invitation |
| `~critical`, `~high`, `~medium`, `~low` | P1 through P4 |
| `due today`, `due tomorrow`, `due Friday`, `due 2027-04-12` | Due date. A task becomes overdue the day after its due date |
| `est:30m` or `est:2h` | Estimate in minutes |
| `energy:low`, `energy:medium`, `energy:high` | Energy level for recommendations |
| `[PIN]` | Pin to the top of the agenda |

For the [Task Zen beta](../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive), use `todo-zen` to work in iCloud Drive or `todo` for the regular profile. The same scheduling flags work with either command.

```sh
todo-zen add "Pay all my bills tomorrow at 4 pm" -p home
todo-zen add "On Friday at noon call Sam about the trip"
todo-zen quick "Call Sam" --due Friday --at "4 pm" --remind 30m
todo-zen edit 12 --at 16:30 --remind 1d
todo-zen edit 12 --remind none
todo-zen list --sort manual
```

Replace `12` with an existing ID. A time without a day uses its next occurrence. Try `Call Sam in 45 minutes` or `Order prints the day after tomorrow at noon`. On a named day, `morning` means 9 AM, `afternoon` means 2 PM and `evening` means 6 PM. `Tonight` means 7 PM unless you include a time. You can also use `this afternoon` for 2 PM today. Dates can go before, within or after the title. An explicit time wins over a phrase like `Monday morning`. For words you want to keep in the title, use `todo-zen quick "Read Tomorrow"`.

Supported values for `--remind` are `on-time`, `5m`, `15m`, `30m`, `1h`, `2h`, `1d`, `2d`, `1w` and `none`. `--at none` clears both the time and alert. The CLI writes this information to the project. [Task Zen or Apple Reminders delivers the alert](../ios/TaskZenGuide/README.md#capture-and-reminders) after sync. Use `s` in the dashboard to reach Manual, then Shift+↑ or Shift+↓ to reorder tasks. Press `u` to undo.

Use `--tag` (`-t`) or `--context` (`-c`) to choose which field stores a name. Repeat either option. `--due` and `--priority` override the parsed values. `quick` keeps the title literal and takes the same explicit options. `add --suggest` and `add --dry-run` leave tasks untouched.

## Check task status

~~~sh
todo brief
todo brief 12
todo brief --list overdue --project studio --json
todo brief --list open --limit 0
~~~

Replace 12 with a task number. Without one, the first three tasks in Today appear in agenda order. Choose a list with --list. Choices include open, today, overdue, pinned, upcoming, undated, progress, blocked, done, archived, cancelled and all. Zero removes the row limit. Add --project when the same number occurs in two projects.

The JSON result includes the list name (null for one task), total count before the limit, and a tasks array. Each entry contains the number, title, project, status, completion, priority, pin, due day, due time and estimated minutes left. Titles and project names can be private. Use this summary for a personal display and use the full show command for notes.

## Plan and review

```sh
todo
todo --no-banner
todo list --pinned
todo ls --today -p press
todo ls --status completed --sort created --reverse
todo ls --tag print --priority high --limit 10
todo show 12
todo projects
todo board --group-by status
todo recommend --context office --energy medium --time 30 --explain
```

The default order puts pins first, then earlier due dates and times, higher priorities and lower IDs. Undated tasks follow dated ones within each pin group. `--sort` accepts `agenda`, `manual`, `priority`, `due`, `created`, `project`, `status`, `text` and `id`. Use `-r` to reverse and `-l 0` to remove the row limit. `list --tag` checks tags and contexts. Search distinguishes them.

Use `todo block 12` to mark an open task as waiting. Use `todo unblock 12` to return a blocked task to Pending. Repeating either command is safe. The dashboard shortcut is **Shift+B**. These are status changes, so the task’s existing dependency links stay intact. See [the dependency commands](#organize-work) for prerequisites.

Open includes pending, in-progress and blocked work. `--status` accepts `pending`, `in_progress`, `blocked`, `completed` and `cancelled`. Use `--all` to include archived work. For a focused view, choose `--today` or `--overdue`. `board` can group by `priority`, `tag` or `context` as well as `status`.

## Change tasks

To make a command safe to repeat, set the pin explicitly. The original pin command without a flag still toggles. For an open task, set the status to pending, in_progress or blocked. Use done and reopen for completion.

~~~sh
todo pin 12 --on
todo pin 12 --off
todo edit 12 --status in_progress
~~~

```sh
todo e 12 Send the final cover
todo edit 12 --priority high --due Friday
todo edit 12 --due none
todo edit 12 --project studio
todo done 12
todo reopen 12
todo pin 12
todo delete 12
todo undo
```

Use `--text "Title"` or a positional title. For old files with the same ID in two projects, use `--from-project` on edit or `-p` on commands such as `show` and `done`. Use the dashboard editor for notes, dates, minutes, status and subtasks. Deleting a task with links or children requires resolving those relationships first.

```sh
todo bulk priority 12 13 --priority high
todo bulk project 12 13 --project press
todo bulk complete 12 13
todo undo
```

Move a parent and all its children together. Other bulk actions include `pin`, `unpin` and `delete`. The bulk `--confirm` flag skips prompts. Check the IDs before using it. A recorded group change takes one undo.

## Organize work

```sh
todo tag add 12 print
todo tag find print design --all-tags
todo tag rename print printing
todo tag stats
todo ctx add 12 office
todo ctx set office
todo ctx view
todo ctx set all
todo dep add 13 12
todo dep list --blocked-only
todo dep check
todo dep remove 13 12
```

`ctx view` includes tasks without a context. The saved selection applies to this command. `dep add 13 12` means task 13 needs task 12 first. Use `dep list -t 13` to inspect the relationship. `dep unblock 13 --force` marks its direct prerequisites complete. Use `dep remove` when you only want to unlink them.

## Repeat a task

```sh
todo recurring create "Review the print queue" weekly --preview
todo recurring create "Review the print queue" weekly -p press --max-occurrences 8
todo recurring list
todo recurring generate --days 7 --dry-run
todo recurring generate --days 7
```

Use `daily`, `weekly` or `monthly` for a basic schedule. `--end-date YYYY-MM-DD` limits its duration. Generation is explicit. Repeating a generation for the same window respects recorded occurrences. Use `recurring pause`, `recurring resume` or `recurring delete` with the schedule ID from `recurring list`. A schedule and a task have separate IDs.

## Use data in other tools

The [Task Zen channel](../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive) includes `todo mcp` and `todo spotlight`. Swap in `todo-zen` to work in the shared iCloud folder. Use `mcp --list-tools` to inspect available actions or `mcp --read-only --print-config` to connect a client without write tools. On a Mac, `spotlight status` checks for a separately installed search companion. [Setup, updates and removal](TaskZenSearch.md)

```sh
todo list --all --limit 0 --json
todo show 12 --json
todo dashboard --json
todo search 'is:open due:<=tomorrow' --json
todo export json -o tasks.json
todo export csv --no-completed -o open.csv
todo export md --group-by-project -o tasks.md
todo export ical -o dated-tasks.ics
```

List, search and show support plain text and JSON. Use `--plain` to avoid truncating titles in small panes or logs. `dashboard --json` includes `open`, `overdue`, `today`, `completed` and an array of open `tasks`. `recommend --json` includes scores and explanations. Diagnostics and save confirmations stay separate from JSON.

Exports support JSON, YAML, CSV, TSV, Markdown (`md`), HTML, PDF and iCalendar. Use `-p` for one project. An existing report needs `--force` to replace it. Keep exports outside the live projects folder. Use JSON or YAML with default metadata to retain all task fields. For spreadsheet imports treat title and notes columns as text. PDF uses a limited built-in character set. HTML keeps Unicode. The iCal export writes dated VTODO records. [Calendar sync](CALENDAR_SYNC.md) works with VEVENT records instead.

## Pair Apple Reminders on a Mac

Use one bridge per list. If you already paired a project in the Apple app, keep that connection and skip these commands. Running both bridges against one list can create duplicates.

To use only the Mac connector, start with a spare list and a backed-up local project. Run `todo-zen --local app-sync setup apple_reminders --interactive --no-auto-sync --conflict-strategy manual`. Allow access in macOS if prompted. Pair a single project with that list. Each list must have a unique name. Check the selections before running `todo-zen --local app-sync sync apple_reminders`, which can change both sides. Review unresolved items with `todo-zen --local app-sync conflicts`.

When you pair projects the connector syncs only those pairs. With no pairs, it uses the selected default list, Inbox and the local project named after that list. Keep other projects separate. Completed items can be included during setup. A failed read stops the transfer. Existing unselected links stay untouched. To pause this connector, run `todo-zen --local app-sync disable apple_reminders`.

## Back up and restore

```sh
todo backup create --name before-cleanup
todo backup list
todo backup verify
todo backup restore before-cleanup --dry-run
todo backup restore before-cleanup
```

Use the complete filename from `backup list` if several backups match. Preview first. Restore asks for confirmation, creates a safety snapshot, replaces projects present in the snapshot, keeps other projects and clears undo history. It stops on task ID collisions with retained projects. `--force` skips confirmation.

`todo backup clean --keep 10 --dry-run` previews removal of old snapshots. Omit `--dry-run` only after reviewing the list. `backup auto-setup` prints scheduling guidance. No scheduler runs at startup.

If a folder or snapshot changes during confirmation, reopen the workspace, run `todo backup list` and preview again. A safety copy must fit the 64 MiB restore limit. The terminal tries compact JSON before stopping an oversized restore. If you see a duplicate task ID, use `todo doctor validate` to locate it. Keep a separate copy of the original project files before repairing them.

Run `todo info` to confirm the active profile, data directory and number of projects. Use `todo doctor validate` to inspect data and `todo doctor stats` for counts and paths. `todo doctor fix-datetimes` reports potential repairs. Review a backup before applying `--fix`.

## Other commands

| Group | Start here |
| --- | --- |
| `theme`, `completion` | [Appearance](../README.md#choose-what-you-see) and [shell completion](../INSTALLATION.md#shell-completion) |
| `analytics`, `dashboard-mgr`, `focus` | [Reports, widgets and focus sessions](analytics_guide.md) |
| `notify` | `todo notify status` checks availability. Preview with `todo notify check --dry-run`. `notify test` and `notify check` can send notifications |
| `calendar`, `sync` | [Calendar files](CALENDAR_SYNC.md) and [device folders](BIDIRECTIONAL_SYNC.md) |
| `app-sync` | [Connect another app](MULTI_APP_SYNC_OVERVIEW.md) and review the scope before enabling writes |
| `web`, `collab` | [Local web interface](PWA_SETUP.md) and collaboration commands. Check `todo web info` and `todo help collab` before sharing data |
| `ai`, `voice` | Optional backends. Check `todo ai status` or `todo voice status` first. Cloud backends can transmit task or audio data |
| `demo` | Use sample data only in a [separate profile](../INSTALLATION.md#try-a-separate-profile) |

Voice capture previews the transcript and asks before saving. Use `todo voice add --provider local` for on-device transcription after setting up its dependencies. A confirmed voice task uses the same cross-project ID allocation and undo history as typed tasks.

Demo cleanup recognizes tasks generated with the current demo marker. Older tasks tagged `_demo` are left alone because a tag can also belong to a real task. Review those tasks yourself.

The terminal dashboard works without configuring any account, calendar, microphone, AI service or background worker.
