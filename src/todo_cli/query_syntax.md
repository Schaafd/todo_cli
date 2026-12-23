# Search tasks

`todo search` (or `todo s`) searches every project, including closed tasks. Use `is:open` when you want the same population as `todo list`. In the full-screen dashboard, `/` is a simpler live filter within the selected view.

```sh
todo s 'is:open (is:overdue OR due:today)' --sort due
todo s 'is:open tag:print,design NOT project:archive'
todo s 'is:open context:office estimate:<=30'
todo s 'project:"Writing room" "annual report"'
todo s 'status:in_progress missing:due'
todo s 'is:completed modified:this-week' --sort created --reverse
```

Surround the full query with single quotes in Bash or Zsh so the shell leaves operators, stars and spaces alone. Put double quotes around a phrase inside the query. A bare word or phrase matches part of the title, description or notes, ignoring case. `text:proof` matches the whole title. Use `text:*proof*` to search within the title only.

## Combine filters

| Syntax | Meaning |
| --- | --- |
| `tag:print project:press` | Both must match. A space acts like `AND` |
| `(tag:print OR tag:art) NOT is:completed` | Group alternatives, then exclude completed tasks |
| `priority:critical,high` | Either value in the same field |
| `project:press*` or `tag:art?` | Zero or more characters, or exactly one character |
| `has:due`, `missing:tag` | Check whether a value is present |
| `due:<=today`, `estimate:>15` | Compare a calendar day or a number of minutes |
| `due:today..tomorrow`, `id:10..20` | Both ends of the range are included |

Use dates in `YYYY-MM-DD` format, `yesterday`, `today` or `tomorrow`. `this-week` spans Monday through Sunday. `due:today` includes closed tasks unless you specify `is:open`. `is:overdue` applies only to open tasks. The date ranges describe dates on the task. For example, `modified:this-week` means an edit this week, which can differ from completion time.

## Fields

| Group | Names |
| --- | --- |
| Text | `text`, `description`, `note` |
| Organization | `id`, `project`, `tag`, `context`, `assignee`, `stakeholder`, `waiting-for` |
| Planning | `priority`, `effort`, `energy`, `estimate` (minutes) |
| Dates | `due`, `start`, `created`, `modified` |
| State | `status`, `pinned`, `completed`, `archived` |
| Conditions | `is:open`, `is:active`, `is:pinned`, `is:overdue`, `is:today`, `is:tomorrow`, `is:yesterday`, `is:archived` or `is:` followed by a status |

Statuses are `pending`, `in_progress`, `completed`, `cancelled` and `blocked`. `is:active` excludes blocked and deferred work from open tasks. `@work` in natural-language capture is a context, so search for `context:work`. A leading `@` in a query refers to a saved query.

## Save a search

```sh
todo search 'is:open (due:today OR is:overdue)' --save agenda
todo queries --list
todo search @agenda --sort priority --limit 10
todo s @agenda --json
todo queries --delete agenda
```

Saved searches store the expression in `saved_queries.yaml` under the selected data folder. Dates are evaluated again on each use. Use `@name` as the entire expression. Choose a new name to keep an existing search. Sorting, project scope and limits are command options, so supply them each time.

Use `-p` to restrict a search to one project. `--sort` accepts `agenda`, `priority`, `due`, `created`, `project`, `status`, `text` and `id`. `-r` reverses the result. `--limit 0` returns all matches. `--json` gives an array, including `[]` when nothing matches. An invalid query exits with an error on standard error.
