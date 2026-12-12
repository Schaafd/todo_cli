# Exchange dates with a calendar

[Commands](commands.md) · [Folder sync](BIDIRECTIONAL_SYNC.md) · [Try a separate profile](../INSTALLATION.md#try-a-separate-profile)

For a one-time file of dated tasks, use `todo export ical -o tasks.ics`. That writes iCalendar VTODO records for task clients. For events that appear on a calendar, use `todo calendar`. It works with VEVENT records.

## Start with a file

Try this in a separate profile or back up your projects first. Choose a new file in a private folder. The following example writes open tasks with due dates from all projects. It won't import events.

```sh
todo backup create --name before-calendar
todo calendar add --name Studio --type ical --path "$HOME/Studio.ics" --sync export_only
todo calendar list
todo calendar sync --name Studio
todo calendar status --name Studio
```

Open the file with a calendar client that supports iCalendar. Importing a copy in another app may create a separate calendar there. Changes in that copy won't automatically reach this file.

Each connection has a unique name. `ical` and `local_file` both use a regular local `.ics` file. A file must exist to import from it. Sync runs only when requested. Omitting `--name` runs every configured calendar in turn.

## Choose the direction

| `--sync` setting | Behavior |
| --- | --- |
| `export_only` | Write eligible dated tasks and update linked events |
| `import_only` | Read events into the default project without writing to the calendar |
| `bidirectional` (default) | Accept edits from either side and export eligible tasks |

Use a dedicated calendar. Import reads the full calendar, including older events. The exchange skips recurring events and recurrence exceptions. It uses the event UID to recognize an event on later runs. Fields include the title, description, location, start date and, for timed events, duration when available. A date without a time becomes an all-day event. Tags, pin state, priority and completion stay in Todo CLI.

Sync does not mirror deletion. Completing a task or clearing its date leaves an existing event in place. A deleted event may be created again from an eligible task. Keep a separate copy of the calendar and the profile, including `calendar_sync_history.json`. Project backups alone don't preserve event links.

## Review simultaneous edits

For a two-way calendar, choose `--conflicts manual` at setup to stop when a linked task and its event both change. The default `newest_wins` compares the event's last-modified time to the task's change time, favoring the task if the event lacks that timestamp. `todo_wins` and `calendar_wins` always prefer the named side on conflicts.

```sh
todo calendar add --name Planning --type ical --path "$HOME/Planning.ics" --sync bidirectional --conflicts manual
todo calendar sync --name Planning
```

If sync reports a conflict, inspect the task with `todo show ID` and check the event in your calendar. Save copies of anything you want to keep. To take the task version for **all conflicts in that named calendar on this run**, use `todo calendar sync --name Planning --prefer todo`. To take the calendar versions, use `--prefer calendar`. Your saved policy stays the same.

## Apple Calendar on macOS

Create a private test calendar in Calendar with a unique name. The Mac may request permission for your terminal to control Calendar. Start with export only. A shared calendar can expose task titles and notes to its members.

```sh
todo calendar add --name "Todo Trial" --type apple_calendar --sync export_only
todo calendar sync --name "Todo Trial"
todo calendar status --name "Todo Trial"
```

The native script was compiled on macOS and tested with simulated Calendar responses. Live account access and Apple permission prompts were not tested. If a write fails partway through, check Calendar before retrying. File exchange is also available for services that accept `.ics` files. This command does not sign into a Google or Microsoft account directly.

## Disconnect

`todo calendar remove Studio` removes that connection and its local tracking information. It leaves tasks, events and the file in place. Reconnecting without the original mappings can import duplicates, so keep your backup and inspect the first sync.
