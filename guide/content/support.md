# Troubleshooting

[Contact support](#contact-support) for individual help or privacy questions.

Start with the symptom below. If tasks appear to be missing, leave the app installed while you check filters, connections and [local snapshots](recovery.md#save-a-local-snapshot). Deleting the app can remove the copy you need.

## I can’t find a task

Clear the search. Open **Portals → Lists → All tasks**, using **Across projects** if a project is open. Search for one distinctive word. Check the task’s **Due**, **Status** and **Archived** fields. If you checked it by mistake, open **Completed** and tap the check to reopen it.

For a recent edit, import or batch, tap **… → Undo** before the next edit. To keep finished work visible today, turn on [Keep completed in Today](lists.md#keep-completed-tasks-in-today).

## A photo or video is missing

Check the task on the device where you added it from Photos. Local attachments stay there. For a web clip, use a trusted direct HTTPS file link and tap **Load video**. A streaming page can open in your browser with **Open**. [Check supported files and limits](writing.md#add-a-photo-or-video).

## A planned date looks wrong

Open [Reschedule overdue](planning.md#reschedule-all-overdue-tasks) and check **Starting**, **Daily limits** and **Monday to Friday only**. A day can be busy because of other projects. The suggestion also leaves room for an early reminder. **Pick a date** sets a specific day. Calendar events are independent, so edit a saved event in Calendar.

## Changes haven’t arrived

1. On the paired device, open **… → Sync & backup** or **Tasks → Sync & Backup** on Mac. Stay online and choose **Sync now**. Stop and inspect **Compare fields** if it asks for a decision.
2. **Drive** — In Files and Finder, check you’ve selected the same parent folder containing `projects` and that its files have downloaded. In the Mac app, check the folder name under **iCloud Drive**. In Terminal, use `todo-zen info` to compare paths and **r** to refresh the dashboard. [Check the folder setup](icloud.md#check-that-sync-works).
3. **Reminders** — Check the project name after **Reminders ·** above the list. A list linked to Inbox won’t follow a task in a different project. Check **Sync both ways** and the account name. Pair that list on only one device. [Correct a pairing](reminders.md#change-a-pairing).
4. **Completed items** — Show completed reminders in the Reminders app. Check **Completed** in Task Zen. A checked item can leave both open lists even when sync worked.

If the preview suggests unexpected deletions or copies, cancel it and [export a backup](files.md#save-a-copy). If a Reminders list becomes read-only, fix its access and reconnect. Avoid repeating an import to force a refresh.

## An alert didn’t sound

Check the task’s **Due time** and **Remind me** value. Make sure the alert itself is still ahead of you. A 30-minute reminder for a task due in 10 minutes has already passed. Try a new unpaired task due a few minutes ahead with **On time** selected.

Check notification permissions for both Task Zen and Reminders. A matching alarm on a connected list comes from Reminders. System Focus modes and scheduled summaries can delay delivery. For a timer, turn on [Notify when Focus ends](focus.md#start-pause-and-return).

## There’s no music or chime

Play one built-in track. Check media volume, each active layer and the output device. Try Play again after a call or unplugging headphones. For Music library tracks, check Media & Apple Music access. Spotify links open in Spotify or a browser. [Soundscape help](music.md#if-it-sounds-silent).

If only one action is quiet, open **Settings → Task effects**. Turn **Task sounds** on, choose the action and check its **Sound**. Pick **Match effect**, tap **Preview** and raise media volume. Check **Play in Silent Mode** separately. [Try the recordings here](effects.md#try-it-here).

## The widget is missing or voice capture stopped

Open the updated app once. Check [widget settings](widgets.md#show-titles-or-keep-them-private), then [refresh the display or check permissions](widgets.md#if-something-looks-wrong). An interrupted recording requires review. You can always type a task.

## Siri can’t find an action or update a task

Open Task Zen once and finish any pending edit. In **Settings → Siri & Search**, check Plus access. Try the action in Shortcuts. If you expected buttons, put **Live Task Update** last in a named shortcut and run it on a device with a screen and system version 26 or later. [Check the Siri steps](siri.md#if-siri-cant-finish). The in-app microphone and Spotlight work without Plus.

## I can’t move the task list

Use a wide window in Calm or Terminal. An open Duo or an iPad in landscape gives you more space. Larger accessibility text may keep the single column. [Set your preferred side](lists.md#move-the-list-to-the-right-or-left) and Task Zen will use it when there’s enough room. A board keeps its status columns in order.

## The scene stays still

Check **Settings → Portal animation**. Choose two different [list backgrounds](scenes.md#set-a-scene-for-one-list) and tap **Preview transition**. System **Reduce Motion** overrides the effect. A task checkmark uses a [row effect](effects.md), so the background stays still.

## I skipped the tour or can’t see the trial

Open **… → Settings → Replay welcome**. The tour is optional and updates skip it. Check **Task Zen Plus** for the available plans. A trial appears when Apple confirms an eligible account and an active introductory offer. You can continue for free. [Check prices and eligibility](plus.md#plans-and-the-seven-day-trial).

## The folder is paused or the wrong list is open

Compare the folder in **Sync & backup** with the one Finder shows. The mobile app, `todo-zen --local`, `todo-zen` and `todo` can each have different workspaces. Run `todo-zen info` to check the shared path. A paused folder keeps local edits on your device until [Plus is restored](icloud.md#when-folder-sync-is-paused). Avoid connecting a second folder to fix a delay.

If `todo-zen` can’t find your files, check `todo-zen info` and use **Keep Downloaded** in Finder. Both Terminal commands are free. Only the [Apple app’s sync](icloud.md) uses Plus.

## Plus is missing

Choose **Settings → Task Zen Plus → Restore Purchases** with the original Apple Account. The same button also recovers [purchased packs](plus.md#restore-a-purchase). Check [TestFlight purchases](plus.md#purchases-in-testflight) in the beta.

If you see [Waiting for Apple](plus.md#if-checkout-is-paused), leave Task Zen running and look for an Apple sign-in prompt. You can close the shop. Retry only if Task Zen asks. Keep the app installed and avoid buying again. Restoring a workspace won’t change your plan.

## I restored the wrong snapshot

Open **… → Sync & backup → Undo last restore**. Check the workspace before reconnecting any folder or list. Turn Spotlight back on if you use it. [Recovery steps](recovery.md#restore-a-workspace).

## Contact support

For help, privacy questions or feature requests, email [schaafd@codingzen.co](mailto:schaafd@codingzen.co). No GitHub account is required.

Include the Task Zen version from **… → Settings** or the output of `todo --version`, your device, system version, what you expected and what happened. Use a made-up task. Keep private titles, screenshots, exports, receipts, account details and codes out of your report.

You can also [report a bug publicly on GitHub](https://github.com/Schaafd/todo_cli/issues/new). For a beta, open **TestFlight → Task Zen → Send Beta Feedback**. [Privacy policy](../../ios/TaskZenGuide/Privacy.md).
