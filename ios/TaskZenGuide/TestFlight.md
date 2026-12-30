# Test Task Zen on iPhone, iPad and Mac

This beta is invitation only. You can test sync on an iPhone or iPad without Xcode, a cable or a Mac.

1. Install [TestFlight from Apple](https://apps.apple.com/us/app/testflight/id899247664).
2. On your iPhone or iPad, open the invitation for **Task Zen – Calm To-Do Lists**. Tap **View in TestFlight**, accept the invitation and tap **Install**. If you already accepted, open TestFlight, find Task Zen under Apps and tap **Update**. Keep the existing installation to preserve its local data.
3. Open **Task Zen**. It starts with a local workspace. Each connection below has its own preview and confirmation.

## Try task automations

1. Update in place, including on Mac. From a list open **… → Settings → Siri & Search** or press **⌘,** on Mac. Try the two sample rows on system version 26 or later. Your task count should stay the same.
2. With no active plan, try **Show a List** in Shortcuts. Task Zen should ask you to check Plus, with no task details or checkout. Check that the in-app microphone, Spotlight and widgets still work.
3. With Plus, say **“Add a task to Task Zen”** and answer **“Pick up film tomorrow at 4 pm.”** Try **“Check task status in Task Zen”** and **“Mark a task as done in Task Zen.”** Ask again for the status. Check for one completed item.
4. [Set up Live Task Update](https://schaafd.github.io/todo_cli/siri.html#see-and-change-tasks-in-siri) with **All open**. On a supported screen pin and complete a disposable task. Confirm the card and app agree. Test the [15-minute Focus shortcut](https://schaafd.github.io/todo_cli/siri.html#turn-15-spare-minutes-into-a-focus-session). Use **Manage Focus** to check, pause, resume and finish.
5. If the sandbox plan expires, retry a saved shortcut. Task results and edits should require Plus again. Leave your existing purchases and account settings in place. Use only no-charge TestFlight tests.

## Try this build first

1. Use **Update** in TestFlight and leave the previous installation in place. Open **Settings → Replay welcome** and tap the example twice. Check that the task count stays the same.
2. Before a test purchase, check **Sync & backup**. A saved folder should show **Folder sync paused** if you have no plan. Local tasks and Apple Reminders still work. Try a board, a new subtask and Week ahead. Each should offer Plus.
3. [Try Plus](#test-plus), then connect a new private practice folder. Change a due time, close and reopen Task Zen, and verify it on the other device. A subscription should leave unowned scene and sound packs locked.
4. Preview a pack and complete **one** sandbox purchase. Check that the other two still show their prices. Try Restore Purchases. Never proceed if Apple’s confirmation doesn’t show the test environment.
5. After a test subscription expires, check that existing steps can be finished and exported. New steps, folder sync and task automations should require Plus again. Your purchased pack should still work.

## Try the interface update

Use the newest build marked **Testing** in Task Zen Private. Keep the installed app and use **Update**. Use disposable tasks for the steps below. Edits can reach a connected workspace.

1. **Capture.** Tap the microphone in Calm, Terminal or a board. Try “Water the plants tomorrow at four PM” and review the date before saving. Cancel a second recording. The music note starts and stops playback. Its slash should disappear only during playback.
2. **Home Screen.** Hold Task Zen and try Add a Task, Speak a Task, Open Today and Open Focus. Test once after quitting and once with the app in the background. None should discard an unfinished edit.
3. **Choose a side.** On a wide iPad or open Duo, select a task, tap the split-pane button, switch modes and rotate. Check that your selection stays in view. Choose **Settings → Workspace → Task list on wide screens → Automatic** to restore the original layout.
4. **Travel.** Use Tidal ripple with **With motion**. Go from Calm to Terminal, back to Calm, then into a board with Plus. Try changing lists twice quickly. Watch for old text left on top of new controls. Repeat with **After motion**, **Off** and system **Reduce Motion**.
5. **Try each row.** Choose **Settings → Task effects**. Set Done to Ash wash, Delete to TV blink and Blocked to Freeze. Preview each. Complete, block and delete disposable tasks, then undo each action. Only the affected task should animate. Try a Silent action and leave the other sounds on.
6. **Welcome.** Open **Settings → Replay welcome**. Review the free option and displayed price. On a fresh installation you can skip the tour. Existing installations keep their tasks and settings. Use [Test Plus](#test-plus) for eligibility checks.

## Try the planning beta

Use **Update** on the build whose [What to Test notes](WhatToTest.txt) mention **Reschedule overdue**. Try the following with disposable tasks.

1. **Spread the work.** Add two tasks due yesterday and one with a time already missed today. Open **… → Reschedule overdue**. Set a limit of one task per day. Check the proposed dates, exclude one task, then **Apply → Undo**. Verify the dates and reminder offsets in each connected app.
2. **Choose a day.** Set a short estimate. In the editor choose **Find a day** or **Reschedule**, then **Use date → Save**. Open **Add to Calendar**. Cancel once, then save to a test calendar. Confirm the title and duration. Moving the task later should leave the event alone. Remove the event in Calendar after the test.
3. **Write and reopen.** In **Aa**, highlight a few words including an emoji. Put bold text and a trusted HTTPS link in the description. Attach a photo and a short clip from Photos. Preview and play them, save, close and reopen. Check the plain wording in Reminders. On a second device expect links and attachment placeholders.
4. **Try the packs.** In **… → Settings → Scene & sound packs**, preview Rainlit Kyoto, Alpine Air and Cosmic Drift. Try each separately using Apple’s test sheet. A short preview is available without a purchase.
5. **Change displays.** Fold and unfold while editing, use Split View on iPad and try larger text. Report the device, build, steps and actual result through TestFlight. Leave personal tasks and media out of reports.

## Try the widget beta

Use the widget beta or a newer build. Use sample tasks for these checks. [Illustrated widget guide](https://schaafd.github.io/todo_cli/widgets.html)

1. **Choose a size.** Add **Agenda**, **Next up** and **Focus** to the Home Screen. Try a small, medium and large layout. On iPad try extra large, and on Duo check the inner and outer screens. Try tinted icons, larger text and VoiceOver.
2. **Choose visibility.** Check that names start hidden. Turn on **… → Settings → Widgets & Action Button → Show titles on widgets**. Hold Agenda, tap **Edit Widget**, choose a project and check it against the app. Try **Terminal** on a second copy. Turn titles off and check both copies after they refresh.
3. **Work on a task.** With titles enabled, tap a task to open it. On **Next up**, pin a task, start Focus on it and use the circle to complete a test task. Check **Undo** in the app. For a paired project, reopen Task Zen, sync and check the same change in Reminders and the terminal.
4. **Check the clock.** Set a short duration on **Focus**. Start, pause and resume it. Check the time in the app and on the Lock Screen. Try **Start a Pomodoro** while it’s running. The remaining time should stay intact. Log the finished session and check **Activity**.
5. **Try voice.** Use a free **Quick action** widget, or with Plus assign **Speak to Task Zen** to the Action Button. After granting access, try “Buy tea tomorrow at 4 pm” and “Focus for 15 minutes”. Repeat offline. Check the typing option with permission off. With **Save after speaking** enabled, edit during the countdown, then try locking the device before it ends. Neither should save automatically.
6. **Explore.** Try the collections in **Launchpad**, including **Manage** and **Focus & sound**. Try **Add a task** from Control Center on iOS or iPadOS 18 and later. Start a draft, leave the app and try a different action. Your draft should survive.

## Try Task Zen 1.5

[Read the new test notes](WhatToTest.txt) after installing a 1.5 build. Use **Update** in TestFlight to keep your existing data. Check the build number before trying changes. A build in App Store Connect appears in TestFlight on your device only after it is available to your test group.

1. **Private alerts.** Set an alert a few minutes ahead on a task outside a paired Reminders list. Turn on **… → Settings → Reminders → Hide task titles in alerts**. Lock the phone. The alert should say “Task reminder”. Open the app switcher with the editor visible and check that your task is covered.
2. **Focus.** Enable **Notify when Focus ends** and tap the dial to begin a short session. Pause it, wait past the original finish and check that no alert arrives. Tap the dial to resume, then lock the phone. Expect one alert at the new finish.
3. **Week ahead.** After a [Plus test purchase](#test-plus), check the remaining estimate in Activity. Make sure you can still reach free **Next 7 days** with no subscription.
4. **Recovery.** In a disposable workspace, save a local snapshot. Add a task, restore the snapshot, then use **Undo last restore** to recover the newer task. Sync and Spotlight should stay off after either restore. Reconnect only after reviewing your files.

The transition and sync checks below also apply to 1.5.

## Try Task Zen 1.4

**Update in place.** This build includes the timestamp fix for shared tasks. If your phone and Mac are already connected, keep the pairing and [try a second sync](#use-an-existing-test-project). You can test the rest locally.

### Watch the background change

[Watch a nine-second comparison](images/Reveal.mp4) of the two reveals on Duo. [See the four transitions](images/Portals.mp4) between Calm, Terminal and a board. Both are silent demonstrations using sample tasks.

In Calm, go to **… → Settings → Portal animation**. Turn on **Vary backgrounds by list**, choose **Tidal ripple**, set **Speed → Natural**, then tap **Preview transition**. The preview uses the scenery alone so you can watch the drop without changing lists or editing tasks.

<p>
  <img src="images/Tidal-Drop.jpg" width="31%" alt="A clear drop falls toward the tree in Stillwater">
  <img src="images/Tidal-Impact.jpg" width="31%" alt="Small beads and reflections appear where the drop hits">
  <img src="images/Tidal-Ripple.jpg" width="31%" alt="The wave bends the Today heading and task rows as the northern lights appear">
</p>

The iPhone 17 simulator shows the fall, splash and spreading wave during a list transition. [See it across both panes on Duo](images/Tidal-Duo.jpg) or [watch all four effects](images/Portals.mp4).

1. **Compare the reveals.** Choose **With motion** to see the next background spread inside the wave. Switch to **After motion** to let the water settle before the new scene fades in. Try both during the preview. Then switch from Today to All open and check that the destination stays visible.
2. **Choose a pace.** In the preview, change **Natural** to **Brisk** or **Unhurried**. The preview plays again and saves the speed. Use **Replay** to watch again. Close the preview to try **Prism warp**, **Vortex**, **Soft fade** or **Off**. iOS **Reduce Motion** takes priority over these choices.
3. **Switch lists.** [Give two lists different backgrounds](README.md#try-a-transition). Try scrolling, switching again or opening a task while the water is moving. On Duo, open or fold the phone mid-transition. You should stay on the selected list.
4. **Check the rows.** In Terminal, switch from **Today** to **All open** and back. The old list stays visible during the drop. The expanding wave reveals the new titles and counts. At the end, only the destination should remain.

### Try the other changes

<p>
  <img src="images/Today.jpg" width="31%" alt="Today keeps a checked item and draws a line through its title">
  <img src="images/Focus.jpg" width="31%" alt="Tap the center of the Focus clock to start">
  <img src="images/Review.jpg" width="31%" alt="An import preview skips one duplicate and offers to add one new task">
</p>

These iPhone simulator examples use sample data. The pictured import skips a duplicate. The Daytrip file below has three tasks.

1. **Finish a test task.** Check a task in Today and watch the line cross it. Listen for [Check](../../guide/media/Check.wav) or your chosen chime. After a brief pause the row should disappear. In **Today → View → Keep completed in Today**, bring it back. Reopen it with one tap and try the same steps in Terminal. You can change the behavior and sound in **Settings → Task effects**.
2. **Tap the Focus dial.** Tap **25:00** once to start and again to pause. Close the sheet, switch mode and return to Focus. Tap the circle again to resume. Choose **End session** to log whole minutes or discard the time.
3. **Play a song.** Open **Focus → My songs → Choose from Apple Music**. Pick two songs, play one and pause it. Open **Soundscapes → My songs** and look for the same choices. Add a Spotify song with **Add a song link** and open it. You may need to tap Play in Spotify. Remove one pick and confirm it remains in your music library.
4. **Try a file.** Save [Daytrip.csv](examples/Daytrip.csv) to Files. Choose **… → Import & export → Import**. Preview three tasks in Daytrip with one complete. Use a new test project if that name is taken. Connected folders and lists can receive imported tasks. Confirm only if you want the sample. Export the full project as JSON outside your synced folder, preview it again, then cancel. Expect three duplicates to be skipped. Tap **… → Undo** to reverse the original import before making another edit. [Format guide](README.md#import-and-export)
5. **Check sync.** In **… → Sync & backup**, check the project name above your Reminders list. If it matches, use **Sync now**. For a new connection, follow [the trial steps below](#use-an-existing-test-project).

## Check the existing controls

1. **Sound** · In Calm, tap the music note. Press Volume Up and check the route in **… → Soundscapes**. Mix **Classical → Gymnopédie No. 1** with **Nature → Rain & distant thunder**. Remove the music layer to hear rain alone. Turn on **Keep playing when locked**, test the Lock Screen controls, then unplug headphones and check that playback pauses.
2. **Task feedback** · In **… → Settings → Task effects**, choose an action, then preview Bowl and Drop. Complete a disposable task with Silent Mode on and off. Try **Play in Silent Mode** with the mix paused.
3. **Accessibility** · On iOS 26 or later, compare the glass controls with **Reduce Transparency** enabled and disabled. Try a larger text size and listen for the selected portal style in VoiceOver.
4. **Siri with Plus** · Say “Add a task in Task Zen”, then “Order jasmine tea tomorrow at 4 pm”. Try “Show today in Task Zen” and “Find tasks in Task Zen”. Check the task once in the app before continuing.
5. **Search** · Under **… → Settings → Siri & Search**, enable Spotlight. From the Home Screen, search for `jasmine` and open the result. Rename it, then complete it. After indexing catches up, check that the old result is gone. Disable indexing to remove the remaining entries.
6. **Account** · In **… → Settings → Account**, sign in with Apple. Save a name and Home list. Sign out and sign back in. Confirm the profile returns and that tasks and sync settings remain unchanged. **Delete profile** should remove only local personalization.

## Use an existing test project

Reuse your testing workspace only after confirming that its data can be changed. If it holds personal tasks, use a fresh folder instead. The phone bridges iCloud Drive and Apple Reminders. Pair each Reminders list on one device only.

1. Open **Sync & backup** on the phone. Restore the [test subscription](#test-plus) if necessary, check the exact folder name and tap **Sync now**.
2. Check that **Reminders · Trial** names the correct list. A pairing with Inbox sends different tasks. Stop and preview the right project if necessary.
3. If the test Mac has the private launcher, use **Settings → Task Zen Plus → Use in Terminal**. Save the purchase file privately and run `todo-zen-beta plus import FILE` with the path to that file. Then remove the transfer file. This command uses only **Task Zen Beta** in iCloud Drive. Do not move existing production data to test it.
4. Add one uniquely named test task. Edit its title in Reminders and finish it on the phone. After the phone syncs, look for the completed title in Reminders and run `todo-zen-beta list --all`. The same task should appear once. Reopen it and check again.

## Starting from scratch

1. Create an empty **Task Zen Test** list in Reminders. Make a **Trial** project in Task Zen. Apple Reminders sync works without a subscription.
2. To test iCloud too, [activate sandbox Plus](#test-plus). Create an empty **Task Zen Beta** folder at the top of iCloud Drive. In **Sync & backup**, choose the folder and review what Task Zen will send. The folder includes every project, so use a sample workspace.
3. Under **Apple Reminders**, select **Trial** and **Task Zen Test**. Preview the proposed matches and transfers, then connect. Add one task to Trial and follow the checks above.

[How sync handles conflicts and offline edits](README.md#share-projects-through-icloud-drive)

## Test Plus

Use **… → Settings → Task Zen Plus**. The US plans cost $4.99 monthly and $49.99 annually. Check both plan prices. Eligible US testers should see a seven-day offer on either plan. Confirm that Apple’s sheet shows the test environment, selected period and applicable offer. A trial is available once per eligible subscription group. Try **Restore Purchases** after relaunch. Switching plans should not start a second trial. [Apple runs TestFlight purchases in the sandbox and accelerates renewals](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight). A beta purchase does not buy a production subscription.

After the test purchase, check each Plus feature.

1. Choose **… → Scene & sound**. Give two lists different backgrounds, such as **Animals → White egret** and **Art → Water lilies**. Switch lists. Try **Prism warp**, then **Off**.
2. Choose **+ → Add task → Subtasks**. Enter `Plan dinner: choose a menu, invite Sam, buy groceries`. Check the parent and three steps in Review, then save. Open the parent again and check the steps.
3. Open the board. Hold a card’s title until it lifts and drag it to **Blocked** at the top. Return to the list to verify the new status.
4. In 1.5 or later, give a task a 45-minute estimate and a due date of tomorrow. Open **… → Activity → Week ahead**. Tap tomorrow, select the task and log 20 minutes. Return to the day and check that the remaining estimate fell to 25 minutes. Tasks without an estimate have a separate count.

Relaunch and check **Restore Purchases** if access is missing. If products do not load, check your connection and US storefront, then retry. You can test all three sync paths for free. If the subscription expires, check that you can still open and complete the steps you made.

## Updates, troubleshooting and cleanup

- **No app or no build** — Check the invitation on the intended Apple Account. The internal group needs an active build. A GitHub simulator download cannot be installed on your iPhone.
- **No folder or list** — Check that iCloud Drive is on and the folder is writable. In iOS Settings, check Reminders access for Task Zen. Open **Sync & backup** to see the last exchange or any error.
- **Wrong project above the list** — [Disconnect just that Reminders list](README.md#sync-with-apple-reminders), then select the intended project and list. Check the preview before connecting. Earlier copies remain in the previous project.
- **Send feedback** — In TestFlight, select Task Zen and use **Send Beta Feedback**. Include the device, iOS version, build, steps and what happened. Keep private tasks and account details out of screenshots.
- **Update** — Tap **Update** in TestFlight. Apple makes each build available for [up to 90 days](https://testflight.apple.com/). Back up important projects before switching builds.
- **Finish the sync test** — In **Sync & backup**, choose **Disconnect list**, then **Disconnect folder**. Existing tasks, files and reminders stay in place. Remove the test copies separately if you want. Deleting the app also removes its local-only data and snapshots.

[Task Zen guide](README.md) · [Customer support](Support.md)
