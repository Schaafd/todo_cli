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

## Verify changes

Create a sample task, change its priority and mark it complete. In the terminal run `todo list --all --limit 0` with the same profile. Press `r` inside `todo tui` to see external edits. Refresh the page to see file changes. If the interface seems stale, verify that the server is still running and check [health](http://127.0.0.1:8000/health). Cached page assets alone cannot confirm a saved change.

## Developer notes

`/api/tasks` lists tasks. `/api/projects`, `/api/tags` and `/api/contexts` expose related data. See the [local API schema](http://127.0.0.1:8000/docs) while the server is running. `todo web start --debug` enables development reload. For a checkout use `uv run --locked todo web start --debug`.

The CLI launches `todo_cli.web.server`. The separate authenticated `todo_cli.webapp` package and the iOS sources have their own entry points. They are outside this startup flow.

[Command guide](commands.md) · [Development](../WARP.md)
