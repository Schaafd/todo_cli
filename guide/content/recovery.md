# Backups and recovery

If you just made a mistake, tap **Undo** on the message. Already gone? In Calm or a board, open **…**. When there’s a change to reverse, **Undo** is first. In Terminal, press **u**. For a bigger change, a local snapshot can bring back an entire workspace. An exported file gives you a copy outside the app.

## Choose the least disruptive fix

| What happened | Start here |
| --- | --- |
| A task disappeared | [Clear filters and search All tasks](support.md#i-cant-find-a-task). |
| You just edited or imported the wrong thing | Tap **Undo** before the next edit. One Undo can reverse a batch or import. |
| Sync is showing unfamiliar deletions | Cancel the review. Check the original files and both devices. Undo can’t reverse a sync. |
| You need a copy for another device | [Export your entire workspace](files.md#save-a-copy) as JSON and verify it from Files before changing devices. |
| You want to return to a known point | Use **Sync & backup → Restore snapshot** if you saved a manual snapshot before the change. |

## Save a local snapshot

Before connecting accounts or reorganizing, go to **… → Sync & backup → Save snapshot**. The manual snapshot stays on this device until you replace it or delete the app. Save a separate export for protection if the device is lost.

On a Mac, you can also keep a separate project backup.

~~~sh
todo-zen backup create --name before-change
~~~

## Restore a workspace

**Restore snapshot** replaces your current workspace and keeps a safety copy of what you just left. **Undo last restore** brings that copy back. Later edits become the new safety copy. Your manual snapshot remains separate.

Restoring stops Focus, disconnects sync and turns off Spotlight indexing, [widget titles and hands-free saving](widgets.md#show-titles-or-keep-them-private). Files and Reminders stay unchanged. Inspect your restored tasks, reconnect each service and review the differences before applying them. Re-enable [Spotlight](siri.md#find-tasks-in-spotlight) if you want it.

If the recovery screen appears unexpectedly, unlock your device and open Task Zen again. Choose a previous version, manual snapshot or safety copy if the original still won’t open. Reinstalling can erase the copies you need.

## Reconnect carefully

1. Check a few titles, due times and completed tasks in **All tasks** across projects. If you need to undo the restore, do it before reconnecting.
2. If you used Drive, [select the original parent folder](icloud.md#start-on-iphone-or-ipad). Review incoming and outgoing changes. Cancel if you can’t explain each deletion.
3. On the phone that handles [Apple Reminders](reminders.md), pair the original project and list. Check the two names and how many items match before you confirm.
4. Verify a small edit in each direction. Then review notifications, Spotlight and other settings on the device.

A local snapshot disappears when you delete the app. Keep an independent copy before reinstalling. If your only remaining copy is a task export, [preview the import](files.md#try-a-practice-import) and check for duplicates before adding it.
