# Test Task Zen on your iPhone

This beta is invitation only. You can test sync on an iPhone without Xcode, a cable or a Mac.

1. Install [TestFlight from Apple](https://apps.apple.com/us/app/testflight/id899247664).
2. On your iPhone, open the invitation for **Task Zen – Calm To-Do Lists**. Tap **View in TestFlight**, accept the invitation and tap **Install**. If you already accepted, open TestFlight, find Task Zen under Apps and tap **Update**. Keep the existing installation to preserve its local data.
3. Open **Task Zen**. It starts with a local workspace. Each connection below has its own preview and confirmation.

## Try Task Zen 1.4

**Update in place.** This build includes the timestamp fix for shared tasks. If your phone and Mac are already connected, keep the pairing and [try a second sync](#use-an-existing-test-project). You can test the rest locally.

### Watch the background change

[Watch a nine-second comparison](images/Reveal.mp4) of the two reveals and Today settings. The sample preview includes the Check chime mixed in at the tap.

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
4. **Check the rows.** In Terminal mode, switch from **Today** to **All open** and back. The titles should match the new list immediately, even while the drop is falling.

### Try the other changes

<p>
  <img src="images/Today.jpg" width="31%" alt="Today keeps a checked item and draws a line through its title">
  <img src="images/Focus.jpg" width="31%" alt="Tap the center of the Focus clock to start">
  <img src="images/Review.jpg" width="31%" alt="An import preview skips one duplicate and offers to add one new task">
</p>

These iPhone simulator examples use sample data. The pictured import skips a duplicate. The Daytrip file below has three tasks.

1. **Finish a test task.** Check a task in Today and watch the line cross it. Listen for [Check](../TaskZen/Media/Check.wav) or your chosen chime. After a brief pause the row should disappear. In **Today → sliders → Keep completed in Today**, bring it back. Reopen it with one tap and try the same steps in Terminal. You can change the behavior and sound in **Settings → When a task is done**.
2. **Tap the Focus dial.** Tap **25:00** once to start and again to pause. Close the sheet, switch mode and return to Focus. Tap the circle again to resume. Choose **End session** to log whole minutes or discard the time.
3. **Play a song.** Open **Focus → My songs → Choose from Apple Music**. Pick two songs, play one and pause it. Open **Soundscapes → My songs** and look for the same choices. Add a Spotify song with **Add a song link** and open it. You may need to tap Play in Spotify. Remove one pick and confirm it remains in your music library.
4. **Try a file.** Save [Daytrip.csv](examples/Daytrip.csv) to Files. Choose **… → Import & export → Import**. Preview three tasks in Daytrip with one complete. Use a new test project if that name is taken. Connected folders and lists can receive imported tasks. Confirm only if you want the sample. Export the full project as JSON outside your synced folder, preview it again, then cancel. Expect three duplicates to be skipped. Tap **… → Undo** to reverse the original import before making another edit. [Format guide](README.md#import-and-export)
5. **Check sync.** In **… → Sync & backup**, check the project name above your Reminders list. If it matches, use **Sync now**. For a new connection, follow [the trial steps below](#use-an-existing-test-project).

## Check the existing controls

1. **Sound** · In Calm, tap the music note. Press Volume Up and check the route in **… → Soundscapes**. Mix **Classical → Gymnopédie No. 1** with **Nature → Rain & distant thunder**. Remove the music layer to hear rain alone. Turn on **Keep playing when locked**, test the Lock Screen controls, then unplug headphones and check that playback pauses.
2. **Completion** · In **… → Settings → When a task is done**, preview Bowl and Drop. Complete a disposable task with Silent Mode on and off. Try **Chime in Silent Mode** with the mix paused.
3. **Accessibility** · On iOS 26 or later, compare the glass controls with **Reduce Transparency** enabled and disabled. Try a larger text size and listen for the selected portal style in VoiceOver.
4. **Siri** · Say “Add a task in Task Zen”, then “Order jasmine tea tomorrow at 4 pm”. Try “Show today in Task Zen” and “Find tasks in Task Zen”. Check the task once in the app before continuing.
5. **Search** · Under **… → Settings → Siri & Search**, enable Spotlight. From the Home Screen, search for `jasmine` and open the result. Rename it, then complete it. After indexing catches up, check that the old result is gone. Disable indexing to remove the remaining entries.
6. **Account** · In **… → Settings → Account**, sign in with Apple. Save a name and Home list. Sign out and sign back in. Confirm the profile returns and that tasks and sync settings remain unchanged. **Delete profile** should remove only local personalization.

## Use an existing test project

If the Task Zen folder and trial list are already set up, **skip creation**. The phone is the bridge between the Mac’s Markdown and Apple Reminders. Keep Task Zen open when testing. The first folder connection exchanges every project in both workspaces. A Reminders connection exchanges the entire selected project and list, including completed items. If the preview includes unexpected data, tap **Cancel review**.

1. On the Mac, run `todo-zen info`, then `todo-zen --plain list --project trial --all`. Check the trial tasks in **Reminders → Task Zen Test**. Wait until iCloud Drive and Reminders have delivered them to the iPhone.
2. On the iPhone, open **Task Zen → … → Sync & backup**. If the folder is already connected, use **Sync now**. Otherwise choose **Choose a folder in Files → iCloud Drive → Task Zen**. Select the parent of `projects`. Review the incoming rows and tap **Connect and sync**. Use **Keep Downloaded** in Files.
3. Under **Choose a Reminders list**, grant full access. Check that **Preview two-way sync** stays disabled until you choose both **Project → Trial** and **List → Task Zen Test**. Preview and check both names. With two identical tasks on each side and one extra completed task in Trial, expect 2 identical pairs, 1 outgoing and 0 incoming. Confirm, then verify the list appears under **Reminders · Trial**. If already paired correctly, use **Sync now**. Use one phone for this pairing.
4. On the Mac, run `todo-zen tui` and filter by `#trial`. After each test below, return to Task Zen to sync, wait for iCloud, then press `r` in the terminal. Look for a single copy in all three places. Complete a disposable task, note the completion time and sync again without editing. The timestamp should stay put. Check for unexpected conflict prompts, duplicate tasks or a second write when nothing changed. The app can show **Up to date** on an unchanged sync.

| Start here | Try this | Check the other two |
| --- | --- | --- |
| Mac | Rename a test task using `e` and save with Ctrl+S | The phone and Reminders show the new title |
| iPhone | Complete the other test task | Reminders shows it completed and the TUI shows it under `9` |
| Reminders | Reopen that task and change its due time | Task Zen shows it open with the new time. The Mac shows it under `1` |
| iPhone | In trial, add `Pay all my bills tomorrow at 4 pm`, then set **Remind me → 30 minutes before** | The Mac shows 16:00 and a 30-minute alert. Check the due time and alarm in Reminders |

For a short alert test, use a time a few minutes in the future and choose **On time**. Allow notifications in iOS Settings. A matching synced alarm goes through Apple Reminders. An unpaired task uses Task Zen's local notifications. Test one at a time.

## Starting from scratch

If you have no test workspace, begin with an empty installation or a workspace containing only test data.

1. Create one private folder called **Task Zen** in **Files → iCloud Drive** and one empty **Task Zen Test** list in Reminders.
2. In Task Zen, choose **+**, enter `Watch the sunrise #trial` and tap **Add**. Connect the folder and then the list using steps 2 and 3 above. Expect one outgoing task on each connection.
3. Rename the reminder, return to Task Zen and check the new title. Complete it on the phone and reopen it in Reminders. If you have a Mac, [install the beta commands](../../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive) and try `todo-zen --plain list --project trial --all`.

[How sync handles conflicts and offline edits](README.md#share-projects-through-icloud-drive)

## Test Plus

Use **… → Settings → Task Zen Plus**. The US plans cost $4.99 monthly and $49.99 annually. Check both plan prices. Eligible US testers should see a seven-day offer on either plan. Confirm that Apple’s sheet shows the test environment, selected period and applicable offer. A trial is available once per eligible subscription group. Try **Restore Purchases** after relaunch. Switching plans should not start a second trial. [Apple runs TestFlight purchases in the sandbox and accelerates renewals](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight). A beta purchase does not buy a production subscription.

After the test purchase, check all three features.

1. Choose **… → Scene & sound**. Give two lists different backgrounds, such as **Animals → White egret** and **Art → Water lilies**. Switch lists. Try **Prism warp**, then **Off**.
2. Choose **+ → Subtasks**. Enter `Plan dinner: choose a menu, invite Sam, buy groceries`. Check the parent and three steps in Review, then save. Open the parent again and check the steps.
3. Open the board. Hold a card’s title until it lifts and drag it to **Blocked** at the top. Return to the list to verify the new status.

Relaunch and check **Restore Purchases** if access is missing. If products do not load, check your connection and US storefront, then retry. You can test all three sync paths for free. If the subscription expires, check that you can still open and complete the steps you made.

## Updates, troubleshooting and cleanup

- **No app or no build** — Check the invitation on the intended Apple Account. The internal group needs an active build. A GitHub simulator download cannot be installed on your iPhone.
- **No folder or list** — Check that iCloud Drive is on and the folder is writable. In iOS Settings, check Reminders access for Task Zen. Open **Sync & backup** to see the last exchange or any error.
- **Wrong project above the list** — [Disconnect just that Reminders list](README.md#sync-with-apple-reminders), then select the intended project and list. Check the preview before connecting. Earlier copies remain in the previous project.
- **Send feedback** — In TestFlight, select Task Zen and use **Send Beta Feedback**. Include the device, iOS version, build, steps and what happened. Keep private tasks and account details out of screenshots.
- **Update** — Tap **Update** in TestFlight. Apple makes each build available for [up to 90 days](https://testflight.apple.com/). Back up important projects before switching builds.
- **Finish the sync test** — In **Sync & backup**, choose **Disconnect list**, then **Disconnect folder**. Existing tasks, files and reminders stay in place. Remove the test copies separately if you want. Deleting the app also removes its local-only data and snapshots.

[Task Zen guide](README.md) · [Preparing an internal build](Testing.md#internal-testflight-builds)
