# Use the local web interface

The terminal and the local web interface share a Markdown profile. The web server runs only while you keep the command running. Use it on a trusted computer. The local interface has no sign-in step and callers can change tasks and backups.

## Open a profile

```sh
todo web info
todo web start
```

Visit [the local interface](http://127.0.0.1:8000/) on the same computer. Keep the default loopback address. Press Ctrl+C in the terminal to stop. To use a different port, run `todo web start --port 8040` and open `http://127.0.0.1:8040/` instead.

For a trial run, use a [temporary profile](../INSTALLATION.md#try-a-separate-profile). With the same shell variable from that guide, run `todo --config "$demo/config.yaml" web start`. Use that same profile when checking the results from another terminal.

## Verify changes

Create a sample task, change its priority and mark it complete. In the terminal run `todo list --all --limit 0` with the same profile. Press `r` inside `todo tui` to see external edits. Refresh the page to see file changes. If the interface seems stale, verify that the server is still running and check [health](http://127.0.0.1:8000/health). Cached page assets alone cannot confirm a saved change.

## Developer notes

`/api/tasks` lists tasks. `/api/projects`, `/api/tags` and `/api/contexts` expose related data. See the [local API schema](http://127.0.0.1:8000/docs) while the server is running. `todo web start --debug` enables development reload. For a checkout use `uv run --locked todo web start --debug`.

The CLI launches `todo_cli.web.server`. The separate authenticated `todo_cli.webapp` package and the iOS sources have their own entry points. They are outside this startup flow.

[Command guide](commands.md) · [Development](../WARP.md)
