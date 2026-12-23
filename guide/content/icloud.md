# Set up iCloud Drive

Use iCloud Drive to share your projects across devices, including the Mac terminal. Task Zen stores a Markdown file for each project in a single folder. You choose that folder in Files. Signing in to a Task Zen profile is optional.

## Choose the right connection

| You want to | Use |
| --- | --- |
| Keep projects in sync on iPhone, iPad and Mac | One private folder in iCloud Drive. |
| See a particular project in Reminders | [Pair a Reminders list](reminders.md). You can do this with or without Drive. |
| Transfer tasks just once | [Import or export a file](files.md). |
| Take a safety copy before connecting | [Save a snapshot](recovery.md#save-a-local-snapshot) and export a separate copy. |

Every project in the workspace participates in Drive sync. Anyone who can read the folder can see your task titles, notes and project details. Start with a private folder and back up each existing workspace before joining them.

## Start on iPhone or iPad

1. In **Files → Browse → iCloud Drive**, create a folder named **Task Zen** at the top level. Already have a workspace? Use its existing folder.
2. In Calm, open **… → Sync & backup → iCloud Drive → Choose a folder in Files**.
3. Select **Task Zen**. It should be empty or contain the `projects` folder. If you see individual Markdown files, go up one level.
4. Review the incoming and outgoing changes. Check unexpected titles, deletions or conflicts. When the counts look right, tap **Connect and sync**. An empty folder gains its own `projects` directory.
5. In Files or Finder, choose **Keep Downloaded** where available. Let iCloud finish transferring before you edit on another device.

~~~folder
iCloud Drive
└── Task Zen             ← select this folder
    └── projects
        ├── daytrip.md
        └── inbox.md
~~~

On another iPhone or iPad, use the same iCloud account and select the same folder at step 2. If you’re also using Reminders, [link a given list on one phone only](reminders.md#pair-a-project-and-list).

## Connect a Mac

[Install the Task Zen commands](mac.md#install-or-update) first. For a folder created on your phone, wait for **Task Zen → projects** in Finder, then run these commands in Terminal.

~~~sh
todo-zen info
todo-zen list
~~~

Check the workspace path and task titles. Run `todo-zen tui` to open the keyboard dashboard. If you chose another folder name, [set its location](mac.md#choose-a-workspace) before running the commands.

Starting with the Mac instead? Choose **one** option below, only for a new destination. After the folder uploads, connect from the phone at step 2.

- Run `todo-zen --init` to create an empty workspace.
- Run `todo-zen --copy-from "$HOME/.todo"` to copy existing project Markdown once. The originals stay in place. The command refuses to overwrite an existing destination.

The regular `todo` command keeps using its existing local profile. Make future edits to the shared copy with `todo-zen`.

## Check that sync works

1. On the phone, add a distinctive test task to an unpaired project, such as `Choose a trail #daytrip`. Under **Sync & backup**, tap **Sync now**. Wait for iCloud to transfer the change.
2. Run `todo-zen list` on the Mac. In the dashboard, press **r** to reload. It also checks about every 15 seconds while idle.
3. Select the test task and press Space to finish it. Return to Task Zen and pull down on the list. Look in **Portals → Lists → Completed**. Tap the check to reopen it and verify it returns on the Mac.

Task Zen checks after edits, when you return and periodically while it’s open. A change on the Mac may need time to download before it appears on the phone. Settings, saved searches, the running timer, local Undo and device connections stay separate.

## Resolve a conflict

Separate changes can merge. If a Mac edits a title and a phone changes priority, both can survive. When both change the same field, use **Compare fields**. Choose the **complete task** to keep. If two unrelated tasks have the same number and no links prevent a split, **Keep both with separate IDs** can preserve them.

If a project file is missing, let it finish downloading. If Files reports competing versions, keep a separate copy and resolve them in Files or Finder first. A missing task may need a decision to restore it or keep the deletion. Cancel the review if you’re unsure. **Undo cannot reverse a sync.**

Large workspaces can need a smaller working copy. The limits are 16 MB per project, 64 MB across project files and 50,000 tasks. Keep the original backup intact. When offline, edit on one device until it catches up.
