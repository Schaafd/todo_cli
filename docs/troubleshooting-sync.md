# Troubleshoot sync

First check which copy of the CLI and which task folder you are using. Use the same `--config` path for every command if you work in a separate profile.

```sh
todo --version
todo doctor stats
todo doctor validate
todo backup list
todo backup verify
```

## Identify the connection

| What you connected | What to inspect | Instructions |
| --- | --- | --- |
| A second CLI installation | `todo sync status`, `todo sync history`, `todo sync conflicts` | [Device sync](BIDIRECTIONAL_SYNC.md) |
| An app account | `todo app-sync list`, `todo app-sync status --detailed`, `todo app-sync conflicts` | [Provider setup](MULTI_APP_SYNC_OVERVIEW.md) |
| A local calendar file or Apple Calendar | `todo calendar list`, `todo help calendar sync` | [Calendar setup](CALENDAR_SYNC.md) |

## Common problems

| Symptom | Next step |
| --- | --- |
| An expected task is missing | Run `todo list --all --limit 0`. Confirm project, profile, completion state and the source account. Reload the terminal dashboard with `r` |
| A provider is listed but setup fails | Check whether guided setup is available. For Apple integrations, check the Mac's app permissions. For Todoist, check whether the environment or system keyring supplies the credential |
| A change stays in one place | Run the relevant status command. Sync is manual in the CLI. For two devices, allow the folder provider to finish copying before pulling. Check that the devices have different identities |
| Two copies disagree | Make a snapshot of each side. Compare IDs, titles, dates and notes. Use the relevant conflict list before choosing a side. An app sync may have applied other changes before returning an error |
| A task reappears | A second device can still hold the task. Deletion is not inferred from an incomplete listing. Use completion for a closed state that other devices can see |
| The Git folder has other changes or diverging history | Keep the sync repository dedicated to snapshots. Resolve its history with normal Git tools before the next exchange |
| Something went wrong after a restore | Stop sync. Review the safety snapshot and compare retained projects. [Preview a restore](commands.md#back-up-and-restore) before replacing files |

Keep the profile, snapshots and external account backups separate. A local restore cannot roll back remote writes. Remove task content, account information, paths and secrets before sharing diagnostics.
