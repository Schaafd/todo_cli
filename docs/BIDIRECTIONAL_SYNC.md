# Move tasks between two profiles

[Back to commands](commands.md) · [Calendar exchange](CALENDAR_SYNC.md)

Use `todo sync` for task snapshots in a shared folder or a dedicated Git checkout. `todo app-sync` is a separate integration with third-party task services. The folder workflow is explicit and creates no background process.

## Start with a shared folder

Use one populated profile and one empty profile for the first exchange. The folder must be private to the people who should see the tasks. Each device writes readable JSON with task fields, including notes. Do not use a public folder or the live projects directory.

On the first device, make a backup and push a snapshot.

```sh
todo backup create --name before-sync
todo sync setup --provider local_file --path "$HOME/Shared/Todo" --manual
todo sync status
todo sync now --direction push
```

On the other device, point the configuration at its local copy of the same shared folder. Wait for the folder provider to finish copying, then pull.

```sh
todo sync setup --provider local_file --path "$HOME/Shared/Todo" --manual
todo sync now --direction pull
todo list --all --limit 0
todo sync history
```

After both are initialized, `todo sync now` pulls first and then pushes. `-d push` and `-d pull` do just one direction. `--auto` records a preference only. Run sync yourself when you want an exchange.

## What gets exchanged

The CLI sends open and completed tasks, including old tasks. Archived tasks are excluded by default. Project settings, credentials, saved searches, history, reports and recurrence templates stay local. The folder contains one `todos_DEVICE.json` per device. Device identity lives in the profile's `sync` directory. Keep separate identities on each device.

IDs identify tasks across projects. Multiple copies of the same task are compared by creation and modification time. A new task created independently with the same numeric ID can require review. Start by pulling existing work before adding tasks on another device.

This workflow does not propagate deletion. A copy still present on another device can reappear. Mark work complete when you want a portable closed state. Keep backups separate from the exchange folder.

## Resolve conflicts

Setup accepts `--conflicts newest_wins` (default), `manual`, `local_wins` or `remote_wins`. Independent creations with colliding IDs need review. When source files disagree on the identity of a task, reconcile the sources first.

```sh
todo sync conflicts
todo show 12
todo sync conflicts --resolve 12 --using local
todo sync now -d push
```

Use `--using remote` to apply the incoming copy instead. If the local task has changed since the pull, inspect it and pull again. Take a backup before resolving collisions and keep both copies if they represent different work.

## Optional Git transport

Use an existing private working checkout with a configured upstream. This is a directory path. A repository URL or bare repository will not work.

```sh
todo sync setup --provider git --path "$HOME/Repositories/private-tasks" --manual
todo sync status
```

A Git pull uses fast-forward only. A push stages and commits the device file, then publishes to the configured upstream branch. Unrelated staged paths are excluded. The command stops if the checkout already has unpublished commits or local edits to the snapshot. Check `git status` in that checkout after a network failure. Inspect and resolve any outstanding commit before trying another push.

The Git transport has been tested against a local file origin. Authentication, hosted remotes and third-party folder services depend on your setup.
