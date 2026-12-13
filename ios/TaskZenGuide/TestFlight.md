# Test Task Zen on your iPhone

This beta is invitation only. You can test sync on an iPhone without Xcode, a cable or a Mac.

1. Install [TestFlight from Apple](https://apps.apple.com/us/app/testflight/id899247664).
2. On your iPhone, open the invitation for **Task Zen – Calm To-Do Lists**. Tap **View in TestFlight**, accept the invitation and tap **Install**. If you already accepted, open TestFlight and find Task Zen under Apps.
3. Open **Task Zen**. It starts with a local workspace. Each connection below has its own preview and confirmation.

## Try both directions with one task

Start with an empty Task Zen workspace. The folder receives **every project**. The Reminders connection exchanges **one project and its entire list**, including completed items. If you see personal tasks in a preview, tap **Cancel review**.

1. In **Files → iCloud Drive**, create an empty private folder named **Task Zen Test**. In Apple Reminders, create a new empty list with that name.
2. In Task Zen, tap **+**, enter `Watch the sunrise #trial`, check that the project is **trial** and tap **Add**. Find it under **Portals → Projects → trial**.
3. Open **… → Sync & backup → Choose a folder in Files**. Select **Task Zen Test** in iCloud Drive, check the outgoing task and tap **Connect and sync**. Look for `projects/trial.md` in that folder. Use **Keep Downloaded** in Files if needed.
4. Under **Sync & backup**, tap **Choose a Reminders list**, allow full Reminders access and select the **trial** project and **Task Zen Test** list. Tap **Preview two-way sync**, review the one outgoing task and tap **Connect and sync**. Pair this list on only one phone.
5. In Reminders, rename the new reminder to **Watch the sunset**. Return to Task Zen and tap **Sync now**. Check that the new title appears in both the app and the Markdown file.
6. Finish the task in Task Zen. Check completed items in Reminders and the checked box in `trial.md`. Reopen it in Reminders and return to Task Zen. The task should be open again, with no duplicate.

Task Zen checks for changes after edits, while open and when you return. Give iCloud time to deliver each edit before making the next one. If the copies disagree, use **Compare fields** before choosing what to keep. [More on how sync works](README.md#share-projects-through-icloud-drive).

### Optional Mac check

On a Mac using the same iCloud Drive, wait for the folder to download in Finder. From this checkout with [Todo CLI installed](../../INSTALLATION.md), run the following in a new Terminal window.

```sh
export TASK_ZEN_DIR="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Task Zen Test"
./ios/TaskZenTools/todo-zen list --project trial --all
./ios/TaskZenTools/todo-zen add 'From the Mac' --project trial
```

Return to Task Zen and sync. **From the Mac** should appear once in the project and once in the paired list. Finish it on the phone and repeat the **list** command after iCloud delivers the edit. The launcher keeps your usual CLI profile separate.

## Updates, troubleshooting and cleanup

- **No app or no build** — Check the invitation on the intended Apple Account. The internal group needs an active build. A GitHub simulator download cannot be installed on your iPhone.
- **No folder or list** — Check that iCloud Drive is on and the folder is writable. In iOS Settings, check Reminders access for Task Zen. Open **Sync & backup** to see the last exchange or any error.
- **Send feedback** — In TestFlight, select Task Zen and use **Send Beta Feedback**. Include the device, iOS version, build, steps and what happened. Keep private tasks and account details out of screenshots.
- **Update** — Tap **Update** in TestFlight. Apple makes each build available for [up to 90 days](https://testflight.apple.com/). Back up important projects before switching builds.
- **Finish the trial** — In **Sync & backup**, choose **Disconnect list**, then **Disconnect folder**. Existing tasks, files and reminders stay in place. Remove the test copies separately if you want. Deleting the app also removes its local-only data and snapshots.

[Task Zen guide](README.md) · [Preparing an internal build](Testing.md#internal-testflight-builds)
