# Use the local web interface

The terminal and the local web interface share a Markdown profile. The web server runs only while you keep the command running. Use it on a trusted computer. The local interface has no sign-in step and callers can change tasks and backups.

## Open a profile

```sh
todo web info
todo web start
```

Visit [the local interface](http://127.0.0.1:8000/) on the same computer. Keep the default loopback address. Press Ctrl+C in the terminal to stop. To use a different port, run `todo web start --port 8040` and open `http://127.0.0.1:8040/` instead.

For a trial run, use a [temporary profile](../INSTALLATION.md#try-a-separate-profile). With the same shell variable from that guide, run `todo --config "$demo/config.yaml" web start`. Use that same profile when checking the results from another terminal.

For the iCloud Drive workspace, start `todo-zen web start`. The phone delivers Task Zen alerts and connects paired Apple Reminders lists. [Try the three-way sync check](../ios/TaskZenGuide/TestFlight.md#use-an-existing-test-project).

## Edit tasks with a keyboard

- Press **Command+K** on a Mac or **Ctrl+K** on other keyboards to open Quick Capture. Type a title and use **Command+Enter** or **Ctrl+Enter** to save. Quick Capture keeps the words you type. To parse dates while typing, use `todo-zen add` or the iPhone app.
- In **Board**, use Tab to reach a card. Enter or Space opens the editor. Escape returns to the card without saving.
- Choose a due day to enable a local time, then choose an alert. To remove an alert and keep the time, choose **Off** in **Remind me in Task Zen**.
- **First context** changes one context. Other contexts added on the phone or in the terminal stay attached. The editor saves the fields you change.

## Back up and restore

Open **Backup** and choose **Create Backup**. In a second terminal, use `todo backup list` with the same profile, or `todo-zen backup list` for Task Zen. The web page and terminal use the same configured backup folder. Snapshots contain readable project data. Keep that folder private.

Choose **Refresh backups** to see new files. To restore, choose **Restore** next to a filename and confirm. If the connection drops, refresh and check the results before repeating any change.

Restoring replaces the projects in the selected file, keeps unrelated projects and resets undo history. The app checks every record before any change, then saves the current projects under a name ending in `pre_restore_safety.json`. Use that safety copy to undo a restore. For a preview in the terminal, use `todo backup restore FILENAME --dry-run`.

If the backup folder changed, check the path and refresh the page before trying again. The web app stops a restore if the safety copy exceeds 64 MiB or contains duplicate task IDs. See [backup and recovery](commands.md#back-up-and-restore) for checks you can run in the terminal.

Older web versions always wrote to `~/.todo/backups`. If a snapshot appears to be missing after updating, check that folder. Verify which profile it belongs to before copying it to another profile’s backup directory. The update leaves existing snapshots in place.

## Verify changes

Create a sample task, change its priority and mark it complete. In the terminal run `todo list --all --limit 0` with the same profile. Press `r` inside `todo tui` to see external edits. Refresh the page to see file changes. If the interface seems stale, verify that the server is still running and check [health](http://127.0.0.1:8000/health). Cached page assets alone cannot confirm a saved change.

The browser caches interface files only. Reads may retry after a connection failure. If saving times out, reconnect and refresh before making another change. A server can commit a change before the browser receives its reply. Close the old page before reusing a port for a different profile.

## Developer notes

`/api/tasks` lists tasks. `/api/projects`, `/api/tags` and `/api/contexts` expose related data. See the [local API schema](http://127.0.0.1:8000/docs) while the server is running. `todo web start --debug` enables development reload. For a checkout use `uv run --locked todo web start --debug`. Serve the browser and API from the same origin. URL parameters cannot redirect workspace requests to a different server. Local software can still access the listening port.

The CLI launches `todo_cli.web.server`. The separate authenticated `todo_cli.webapp` package and the iOS sources have their own entry points. They are outside this startup flow.

### Optional web services

The two development services below are independent of Task Zen’s iOS app, subscriptions, local web screen and Sign in with Apple. **Keep them on loopback.** Neither is needed for iCloud Drive or Reminders.

| Service | Persistent signing configuration | Session behavior |
| --- | --- | --- |
| HTML service in `todo_cli.webapp.app` | `TODO_WEB_SECRET_KEY` | A signed browser cookie requires a matching live database session. Sign-out ends that browser’s session. |
| API in `todo_cli.webapp.server.app` | `JWT_SECRET` | Each sign-in has an independent pair of credentials. Refresh replaces the pair once. Logout invalidates both. The refresh cookie requires HTTPS. |

The update requires a new sign-in. Each service generates a new private key in memory on startup if its variable is absent. Restarting then ends existing sessions. For persistent sessions or multiple workers, configure separate random keys in a private environment. The default HS256 algorithm needs at least 32 random bytes. The HTML service also accepts HS384 or HS512 through `TODO_WEB_JWT_ALG`, with 48 or 64 random bytes respectively. Keep keys out of source, logs, browser URLs and command history. Empty and short values stop startup.

New stores use `webapp.db` for the HTML service and `webapp-api.db` for the API. When `webapp.db` already contains the API schema, the API keeps it and the HTML service uses `webapp-ui.db`. No accounts are migrated between services. Back up the database before upgrading.

[Command guide](commands.md) · [Development](../WARP.md)
