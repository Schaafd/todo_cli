# Terminal commands

Tap **Terminal** in Task Zen, then the prompt at the bottom. With a hardware keyboard, press **:** or **⌘K** while viewing the list. Enter one command at a time. For the separate Mac shell, use the [Mac guide](mac.md).

## Add tasks

| Command | What it does |
| --- | --- |
| `add Choose a trail #daytrip due today --dry-run` | Preview a new task in the editor. Save or cancel. Without `--dry-run` it saves immediately. Short form for add is `a`. |
| `add Pay bills tomorrow at 4 pm` | Save with a due time and on-time reminder. |
| `add Send proofs #studio @print +Kai ~high est:25m [pin]` | Set a project, tag, assignee, priority, estimate and pin. [Field guide](capture.md#add-fields-while-you-type). |
| `add "Order paper" -p studio -t print -c home --priority high` | Set fields explicitly. Repeat `-t` or `-c` for more tags or contexts. An inline project takes precedence over `-p`. |
| `quick Keep @home in this title` | Keep the inline marks in the title. Options like `--project` and `--due` still work. |
| `quick -- --priority is an option` | Treat everything after `--` as literal title text, including leading dashes. |
| `batch Buy milk tomorrow at 4 pm then call Sam` | Open [multiple entry](capture.md#turn-a-note-into-tasks) for review. |
| `steps Plan dinner: invite Kai, buy bread, set the table` | Review a parent and three [subtasks](organize.md#break-a-task-into-steps) with Plus. |

## Find and filter

| Command | What it does |
| --- | --- |
| `list` | Show All open. Also `open`, `ls` or `l`. |
| `ls -p studio --pinned --sort priority` | Show pinned tasks in studio, highest priority first. |
| `list --today --priority high -t print` | Filter today by priority and tag or context. You can substitute `--overdue` for `--today`. |
| `list --status in_progress` | Choose a status. Other values are `pending`, `blocked`, `completed` and `cancelled`. |
| `list --all --sort manual` | Include closed and archived tasks. Other sorts are `agenda`, `priority`, `id` and `title`. |
| `sort` | Cycle the current order. |
| `projects` | Open the project picker. You can create a project here. |
| `project studio` | Open an existing project. Short form is `cd studio`. Put names with spaces in quotes. |
| `project ~` | Return to All open across projects. |
| `search` | Open the search field. Short forms are `find` and `s`. |
| `search is:open (due:today OR is:overdue)` | Search across projects using [filters](search.md). |
| `search @Quick wins` | Run a saved search by name. Without a matching name, this searches for a tag or context. |

## Switch lists

| Command | List |
| --- | --- |
| `today` | Today. Also `t` or `2`. |
| `overdue` | Overdue, or `3`. |
| `pinned` | Pinned, or `4`. |
| `week` | Next 7 days. Also `upcoming` or `5`. |
| `undated` | No date, or `6`. |
| `progress` | In progress, or `7`. |
| `blocked` | Blocked, or `8`. |
| `completed` | Completed, or `9`. |
| `archived` | Archived. |
| `cancelled` | Cancelled. |
| `all` | All tasks, including archived items. For All open use `1`. |
| `board` | Toggle the [board](organize.md#move-cards-on-a-board) with Plus. Also `boards`. |

## Edit a task by number

Replace **12** with the number in your list. Check it with `show` first. For actions such as `done`, leaving off the number acts on the selected task. Edits with fields take effect immediately.

| Command | What it does |
| --- | --- |
| `show 12` | Read details. |
| `edit 12` | Open the task editor. Short form is `e`. |
| `edit 12 Check the second proof` | Replace the title. You can also use `--text`. |
| `edit 12 --priority high` | Set critical, high, medium or low priority. |
| `edit 12 --from-project studio -p home` | Move from studio to home with its subtasks. The source check stops a move from the wrong project. |
| `pin 12` | Pin or unpin. |
| `done 12` | Mark complete. Short forms are `x` and `complete`. |
| `reopen 12` | Reopen a finished task. |
| `archive 12` | Move to Archived. To restore, open the editor and turn off **Archived**. |
| `delete 12` | Ask to delete. Check the title before confirming. |
| `block 12` | Mark an open task Blocked. |
| `unblock 12` | Return a blocked task to Pending. |
| `undo` | Reverse the last local edit. Also `u`. Sync decisions are separate. |

## Set dates and alerts

| Command | What it does |
| --- | --- |
| `add Pick up film --due tomorrow --at 16:00 --remind 30m` | Due at 4 PM with a 3:30 PM reminder. |
| `edit 12 --due tomorrow --at 16:00 --remind 1d` | Give a day’s notice. Check that the alert is still in the future. |
| `edit 12 --remind none` | Keep the due time but turn the alert off. |
| `edit 12 --at none` | Keep only the due day. |
| `edit 12 --due none` | Clear the day, time and alert together. |
| `reschedule 12` | [Find a day](planning.md#find-a-day-for-one-task) for this open task. |
| `reschedule overdue` | Preview a plan for past-due tasks across all projects. Choose **Apply** to save it. |
| `calendar 12` | Review a separate event in [Apple’s Calendar editor](planning.md#add-a-task-to-apple-calendar). |

Use `--remind` with `on-time`, `5m`, `15m`, `30m`, `1h`, `2h`, `1d`, `2d` or `1w`. Set a due time with `--at` first or in the same command.

## Open a screen

| Command | Destination |
| --- | --- |
| `help` | [Keyboard guide](keyboard.md). Also `?` or `--help`. |
| `calm` | Return to the landscape. Also `q`. |
| `terminal` | Open the numbered list. |
| `side` | [Swap the list and details](lists.md#move-the-list-to-the-right-or-left) on wide screens. |
| `speak` | [Speak a task or start a timer](widgets.md#speak-a-task-or-a-timer). |
| `effects` | [Preview task effects and sounds](effects.md). |
| `focus` | [Focus timer](focus.md). |
| `info` | [Activity and Week ahead](activity.md). |
| `sound` | [Soundscapes](music.md). Also `music`. |
| `scene` | [Scene & sound](scenes.md). |
| `sync` | [Sync & backup](icloud.md). Also `r` in the prompt. To sync immediately, press **r** on the list instead. |
| `import` | [Import tasks](files.md). |
| `export` | [Save a copy](files.md#save-a-copy). |
| `siri` | [Siri & Search](siri.md). Also `spotlight`. |
| `account` | [Apple profile](settings.md). |
| `plus` | [Task Zen Plus](plus.md). |
| `settings` | App settings. |

The app accepts a leading colon or the word `todo` followed by a space. It reads Task Zen commands only. Run installation, configuration, backup and [assistant commands](mac.md#connect-a-local-assistant) in a Mac terminal.
