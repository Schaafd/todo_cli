# Set up iCloud Drive

**Task Zen Plus** keeps task files in sync across iPhone, Duo, iPad and Mac. Task Zen compares edits, merges compatible changes and asks you about conflicts. You bring your own iCloud storage. A Task Zen profile is optional.

## Choose the right connection

| You want to | Use |
| --- | --- |
| Keep all projects current on several devices | One private iCloud Drive folder and [Plus](plus.md) in each Apple app. The separate Terminal commands are free. |
| See a particular project in Reminders | [Pair a Reminders list](reminders.md). You can do this with or without Drive. |
| Transfer tasks just once | [Import or export a file](files.md). |
| Take a safety copy before connecting | [Save a snapshot](recovery.md#save-a-local-snapshot) and export a separate copy. |

Every project in the workspace participates in Drive sync. Anyone who can read the folder can see your task titles, notes and project details. Start with a private folder and back up each existing workspace before joining them.

## Start on iPhone or iPad

1. In **Files → Browse → iCloud Drive**, create a folder named **Task Zen** at the top level. Already have a workspace? Use its existing folder.
2. In Calm, open **… → Sync & backup → iCloud Drive**. If you see **Sync with iCloud Drive** with a Plus badge, tap it to see plans or restore a purchase. Once active, choose **Choose a folder in Files**.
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

On another iPhone or iPad, use the same iCloud account and select the same folder at step 2. If you’re also using Reminders, [pair each list on a single device](reminders.md#pair-a-project-and-list).

## Connect a Mac

Open **Finder → iCloud Drive** with the same Apple Account as your other device. Wait for **Task Zen → projects** to download. Choose **Keep Downloaded** where available. For a private test, open the matching practice folder instead.

**Using the Mac app?** [Install Task Zen](mac.md#try-the-mac-app). Open **Tasks → Sync & Backup → iCloud Drive**. If asked, restore Plus. Choose the folder containing `projects` and check the titles and counts before choosing **Connect and sync**. [Test both directions](#check-that-sync-works). You can skip all the Terminal steps.

**Starting on Mac?** You can create an empty private folder in iCloud Drive, connect it from the app, then choose the same folder on your other device. Don’t create a second folder with the same name.

**Using Terminal?** [Install the free commands](mac.md#install-or-update). Only the Apple app needs Plus to sync. For the default **Task Zen** folder, run these commands.

~~~sh
todo-zen info
todo-zen list
~~~

Check the workspace path and task titles. Run `todo-zen tui` to open the keyboard dashboard. If you chose another folder name, [set its location](mac.md#choose-a-workspace) before running the commands.

For a new destination in Terminal, choose **one** option below. Skip both if the folder already exists. After the files upload, connect from the app.

- Run `todo-zen --init` to create an empty workspace.
- Run `todo-zen --copy-from "$HOME/.todo"` to copy existing project Markdown once. The originals stay in place. The command refuses to overwrite an existing destination.

The regular `todo` command keeps using its existing local profile. Make future edits to the shared copy with `todo-zen`.

## Check that sync works

1. On the phone, add a distinctive test task to an unpaired project, such as `Choose a trail #daytrip`. Under **Sync & backup**, tap **Sync now**. Wait for iCloud to transfer the change.
2. In the Mac app, open **Tasks → Sync & Backup → Sync now**. Use **⌘F** to find the task. If you use Terminal, run `todo-zen list` or press **r** in the dashboard. It also checks about every 15 seconds while idle.
3. Select the test task and press Space to finish it. Return to the phone and pull down on the list. Look in **Portals → Lists → Completed**. Tap the check to reopen it and verify it returns on the Mac.

Task Zen checks after edits, when you return and periodically while it’s open. A change on the Mac may need time to download before it appears on the phone. Settings, saved searches, the running timer, local Undo and device connections stay separate.

## Reopen a folder on Mac

After you connect, quit Task Zen with **⌘Q**. Reopen the app and choose **Tasks → Sync & Backup → Sync now**. Check **Last exchange** and confirm a practice task appears on both devices.

If the Mac app can’t save or reopen your folder, [update the app](install.md#update-in-place) and check that Finder can open the original folder. If **Folder sync paused** appears, [check your plan first](#when-folder-sync-is-paused).

Still stuck? [Export a local copy](files.md#save-a-copy) outside the shared folder. In **Tasks → Sync & Backup**, disconnect just the folder if it is still listed. Choose the same folder containing *projects* and review the proposed changes. Stop if you see unexpected deletions or extra copies. Disconnecting leaves the project files in place.

## When folder sync is paused

If Plus expires, the app keeps its local data and remembers the folder. It pauses transfers until you renew or restore. Under **Sync & backup**, use **Renew or restore sync** or disconnect the folder. Disconnecting leaves the files intact. Check the next preview carefully if you edited both copies while apart.

The free `todo-zen tui` command can still edit the files in your iCloud folder. Those edits reach the paused Apple app when you resume and review sync. Use `todo-zen --local tui` for a separate local workspace. To bring tasks over once, [import a copy](files.md). For a shared shopping list, [Apple Reminders](reminders.md) works on the free plan.

## Resolve a conflict

Separate changes can merge. If a Mac edits a title and a phone changes priority, both can survive. When both change the same field, use **Compare fields**. Choose the **complete task** to keep. If two unrelated tasks have the same number and no links prevent a split, **Keep both with separate IDs** can preserve them.

If a project file is missing, let it finish downloading. If Files reports competing versions, keep a separate copy and resolve them in Files or Finder first. A missing task may need a decision to restore it or keep the deletion. Cancel the review if you’re unsure. **Undo cannot reverse a sync.**

Large workspaces can need a smaller working copy. The limits are 16 MB per project, 64 MB across project files and 50,000 tasks. Keep the original backup intact. When offline, edit on one device until it catches up.
