# Reports, focus sessions and reminders

[Command guide](commands.md) · [First session](../README.md)

## Pick a report

| Question | Run |
| --- | --- |
| What should I work on next? | `todo recommend --time 30 --energy high --explain` |
| What is due today? | `todo today` |
| Which projects need attention? | `todo analytics projects` |
| What is happening in one project? | `todo analytics projects --project studio` |
| How has work progressed recently? | `todo analytics overview --timeframe weekly` |
| How many focus sessions did I complete? | `todo focus stats --days 7` |
| Which hours have tracked time entries? | `todo analytics time --period week --heatmap` |

`analytics overview` accepts `daily`, `weekly`, `monthly`, `yearly` or `all`. Its JSON includes the exact start and end timestamps. The weekly window starts at midnight UTC seven days ago. Month and year start at the beginning of their respective UTC periods. All-time reports start at the earliest recorded creation, due date or completion in the past.

The overview includes tasks created, due or completed in the period. A task appears once even if it qualifies in several ways. The completion rate is the share of those tasks currently completed. `tasks_created` counts creations inside the window. The productivity score combines completion, velocity, focus, consistency, due dates and priorities. It is an estimate. For an exact current inventory use `todo list --all --limit 0 --json`.

The project report's progress column uses completed divided by all project rows. The splash compares completed with open plus completed and omits archives and cancellations. Those numbers can legitimately differ.

### How to read estimates

The project report converts estimated minutes to hours. Work without an estimate contributes one hour to the remaining effort calculation. A forecast needs a measurable completion rate. Where a project has no source for a budget, quality rating, scope change or team assignment, the report leaves that measurement empty or returns `null`. A blank forecast means there is too little evidence to estimate a date.

Time reports add up tracked durations within the selected period for each completed task with an estimate. The estimate counts as accurate if it is within 25% of the recorded duration. Entries without a matching task, duplicate task IDs and tasks without recorded time cannot establish accuracy. Check the number of comparable tasks alongside the percentage.

## Save a report

```sh
todo analytics overview --timeframe all --format json
todo analytics overview --format csv --export scores.csv
todo analytics export all --timeframe monthly --format json -o month.json
todo analytics export projects --format csv -o projects.csv
```

`overview` sends the report to the terminal unless you provide `--export`. Its CSV contains `metric,value`. `export` writes a file for `analytics`, `time`, `projects` or `all`. Its CSV contains `section,metric,value` with nested fields separated by dots. Use fresh filenames or `--force` to replace an existing report. For actual task records, use `todo export json`.

If another export creates the same file while this one runs, the first file stays in place. Pick a new filename to keep both. Use `--force` only when you intend to replace the report.

CSV reports put a tab in front of labels or notes that a spreadsheet could read as formulas, such as `@studio`. Numbers stay numeric. Choose JSON for a program that needs the exact original text.

## Build a dashboard

```sh
todo dashboard-mgr templates
todo dashboard-mgr show default
todo dashboard-mgr create Studio --template productivity
todo dashboard-mgr list
todo dashboard-mgr show Studio
todo help dashboard-mgr add-widget
```

Templates are `minimal`, `productivity`, `project` and `time_tracking`. Custom dashboards are separate from the startup agenda and `todo tui`. To build one interactively, use `todo analytics dashboard --create --name StudioReview`.

## Use the timer

```sh
todo focus config
todo focus config --focus-minutes 25 --short-break 5 --long-break 15 --sessions-before-long 4
todo focus start 12 --duration 15
todo focus history --limit 10
todo focus stats --days 7
```

Replace `12` with a task ID, or omit it for an unlinked session. The countdown runs in the foreground. Ctrl+C records an interruption. A completed focus session offers a break. Use `todo focus break` to start one separately. Durations are positive whole minutes. A one-off `--duration` leaves the saved defaults alone.

Focus history lives in `pomodoro_history.json` inside this profile. `analytics time` reads separate time-tracking entries. You can have focus history and zero tracked hours. Neither running the timer nor writing an estimate marks a task done.

## Check reminders before delivery

```sh
todo notify status
todo notify config --due-soon-hours 24 --overdue-hours 24 --quiet-start 22 --quiet-end 8
todo notify check --dry-run
todo notify history --limit 10
```

`notify check --dry-run` previews reminders that pass the timing and quiet-hour filters. `notify check`, `notify test` and `notify status --test` can send real notifications through enabled channels. Running `todo` never starts a notification service.

To configure email, set `--email-address`, `--smtp-server`, `--smtp-port`, `--smtp-username` and `--email` with `todo notify config`. Email always requires a verified encrypted connection. Use port 587 for STARTTLS or 465 for implicit TLS. Run `todo notify config --smtp-password` by itself for a hidden prompt. Saving requires a working system keyring. You can instead provide `TODO_SMTP_PASSWORD` to the process through your existing secret manager. Existing plaintext preferences remain on disk until you save settings with a working keyring. Do not share the data directory or include passwords in shell commands.
