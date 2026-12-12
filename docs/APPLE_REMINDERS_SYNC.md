# Apple Reminders on macOS

Use this optional adapter for task lists. For calendar events, use [Apple Calendar](CALENDAR_SYNC.md).

## Prepare

Start with a [separate profile](../INSTALLATION.md#try-a-separate-profile) and a test environment. The adapter uses AppleScript and the Reminders app on the Mac running `todo`. It can read lists accessible to that user. A local profile alone does not isolate the Mac's Reminders account.

```sh
todo backup create --name before-reminders
todo app-sync setup apple_reminders --interactive --no-auto-sync --conflict-strategy manual
todo app-sync status --detailed
```

macOS may ask whether the terminal can control Reminders. Review the request and which lists are available. If setup cannot reach Reminders, check the account and the terminal's access in System Settings under Privacy & Security. Retry setup from the same terminal. You can decline the initial sync.

Choose a default list and review project mappings. A mapping controls the destination of an item. It does not restrict the adapter to a single list. Work with copies before exchanging important tasks.

## Exchange tasks deliberately

```sh
todo app-sync sync apple_reminders --strategy manual
todo app-sync conflicts --provider apple_reminders
```

These operations can create or update items on the Mac and in the CLI. Check one task and its completion state in both places before repeating the operation. Task fields specific to this CLI, nested work and list-specific metadata may have no equivalent in Reminders. The provider's cloud replication is separate from these commands.

Use `todo app-sync disable apple_reminders` to stop including the adapter in sync operations. Existing tasks, lists and local mappings remain.

[App sync overview](MULTI_APP_SYNC_OVERVIEW.md) · [Troubleshooting](troubleshooting-sync.md)
