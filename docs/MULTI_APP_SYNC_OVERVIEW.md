# Connect another task app

The terminal works without an account. Use `app-sync` only if you want the CLI to exchange task data with a separate application. For a second copy of this CLI, use [device folders](BIDIRECTIONAL_SYNC.md). For dates on a calendar, see [calendar files and Apple Calendar](CALENDAR_SYNC.md).

## Before you connect

```sh
todo app-sync list
todo app-sync status --json
todo help app-sync setup
todo backup create --name before-app-sync
todo backup verify
```

Guided setup covers Todoist and [Apple Reminders](APPLE_REMINDERS_SYNC.md). Other entries in the list are adapters for separately configured installations. Their presence does not confirm a working account connection. Status describes the current configuration. Operation history on the manager is in memory, so a new process can report no recent sync.

Try a [separate CLI profile](../INSTALLATION.md#try-a-separate-profile) and a test account first. A profile separates task files, settings and task links. Credentials in the OS keyring and environment belong to the user account. An empty local profile can still access a real remote account. A project mapping controls how items are assigned. Unmapped items can also be included.

## Todoist

```sh
todo app-sync setup todoist --interactive --no-auto-sync --conflict-strategy manual
```

The prompt hides the token. A typed token requires a functioning system keyring. For a managed environment, supply `TODO_CLI_TODOIST_API_TOKEN` through your secret manager before setup and for subsequent commands. It takes precedence over a saved token. Avoid putting secrets in command arguments. Setup contacts the provider, can save credentials and mappings, and offers a first sync. Decline the first sync if you want to inspect settings before exchanging tasks.

The adapter uses the [Todoist API v1](https://developer.todoist.com/api/v1/), including cursor pagination for task lists. Lists can omit closed or inaccessible items. Back up remote data separately. Local backups cover the projects on this computer.

## Run and review

```sh
todo app-sync status --detailed
todo app-sync sync todoist --strategy manual
todo app-sync conflicts --provider todoist
```

Sync can create or edit tasks on both sides. There is no general preview of a live provider sync. `manual` reserves conflicts for review while other changes can proceed. `--all` contacts every enabled provider. Use a single provider for a first run. No background scheduler starts when you open the terminal dashboard.

If both versions are available, `todo app-sync conflicts --provider todoist --resolve` offers local, remote, skip or quit. Review the actual task in both applications before choosing. Failed writes keep the conflict open. If one side is missing, inspect permissions, filters, completed items and the provider's own history before making changes.

An absent task in a listing does not trigger automatic deletion of its counterpart. Provider-specific fields can be lossy. Treat project links and task links as part of the profile when moving data. Review any cleanup with `todo app-sync cleanup todoist --dry-run` first.

## Stop using a provider

`todo app-sync disable todoist` takes that provider out of enabled sync operations. Use `todo app-sync enable todoist` to enable its saved settings again. Disabling leaves credentials, links and both copies of your tasks intact. Use the provider or system keyring to revoke access separately.

[Sync troubleshooting](troubleshooting-sync.md) · [Command guide](commands.md)
