# Task Zen

One workspace, two ways to use it. Start with a quiet landscape in Calm, or switch to Terminal for a numbered list, a command prompt and keyboard shortcuts. Both modes edit the same tasks. You can capture, search and finish tasks offline. Sync, Sign in with Apple and Task Zen Plus are optional.

[Completion options](#finishing-tasks) · [Import and export](#import-and-export) · [My songs](#my-songs) · [Focus timer](#start-a-focus-session) · [Preview a transition](#try-a-transition) · [Try Siri or Spotlight](#siri-and-spotlight) · [Mix music and nature](#soundscapes) · [Your Apple profile](#optional-apple-profile) · [Search and MCP on desktop](../../docs/TaskZenSearch.md)

[Install the beta](TestFlight.md) · [Capture and reminders](#capture-and-reminders) · [Boards](#lists-and-boards) · [Plus](#task-zen-plus) · [Try it on a Mac](#try-it-on-a-mac) · [Build for iPhone](#run-on-iphone) · [Prebuilt simulator app](#use-the-simulator-download) · [Connect the CLI](#share-projects-through-icloud-drive) · [Connect Reminders](#sync-with-apple-reminders) · [Keyboard guide](#use-a-keyboard) · [Recovery](#recover-a-workspace)

<p>
  <img src="../../docs/images/task-zen/Calm.jpg" width="31%" alt="Today over the lake in Calm, with four tasks left and two completed">
  <img src="../../docs/images/task-zen/Projects.jpg" width="31%" alt="Round portals into Personal, Studio and Weekend">
  <img src="../../docs/images/task-zen/Terminal.png" width="31%" alt="The same four tasks in Terminal, with numbered views and the command line">
</p>

Captured on the iPhone 17 simulator with example tasks. [Browse the other landscapes and hear the music](#landscapes-and-music).

## Get the source

[Download the source ZIP](https://github.com/Schaafd/todo_cli/archive/refs/heads/codex/task-zen.zip) and open the extracted folder on a Mac. For easy updates, you can also use Git to get the [codex/task-zen branch](https://github.com/Schaafd/todo_cli/tree/codex/task-zen).

```sh
git clone --branch codex/task-zen --single-branch https://github.com/Schaafd/todo_cli.git task-zen
cd task-zen
```

In Terminal, run the remaining commands from the extracted folder or the Git checkout. There are no Swift package downloads, backend, API keys or app account to set up. The older `TodoCLI.xcodeproj` is a separate client for a web server.

## Try it on a Mac

To work with your **real** projects, install [Task Zen Search](../../docs/TaskZenSearch.md#mac-search) or run `todo-zen tui`. **⌘N** captures a task in the Mac app. The [developer-signed Mac companion](../../docs/TaskZenSearch.md#mac-shortcuts-and-siri) also supports four native Shortcuts actions. Turn on Spotlight there to search open tasks from **⌘Space**. [Connect a local MCP client](../../docs/TaskZenSearch.md#local-mcp-server) for the same folder.

### Explore an isolated preview

With recent Apple Command Line Tools on a Mac, run this to build and open an interactive preview.

```sh
./ios/TaskZenTools/mac-preview.sh
```

The preview uses sample tasks and simulated Plus access in memory, so you can try a project, complete a task or start a focus session without changing your own lists. Drag the window narrower for a phone layout or wider for two panes. Try **Import & export → Import → Try a sample file** or **Focus → My songs → Choose sample songs**. Purchases, notifications, real files, your music library and sync are disabled. The preview uses the iPhone portal effects when the Metal compiler is installed. With Command Line Tools alone it uses a soft fade. You can also [load the matching Mac shader](Testing.md#check-portal-motion) from a successful build. Quit and reopen to reset. You can reopen it from `dist/TaskZen/Task Zen Preview.app`. This is a local build for the Mac that compiled it.

## Run on iPhone

Have a private TestFlight invitation? [Install directly on iPhone and try both sync connections](TestFlight.md). You can skip Xcode and the source download.

To build from source, use the steps below. The app targets iOS 17 and later. Use Xcode 27.1 or later for iPhone Duo and its two display sizes. See [Apple’s iPhone Duo guide](https://developer.apple.com/videos/play/tech-talks/111461/).

1. Install Xcode, open it once and let the components finish installing. In **Xcode → Settings → Components**, install the **Metal Toolchain** for portals and an iOS runtime for Simulator.
2. Run `open ios/TaskZen.xcodeproj` and choose the **TaskZen** scheme.
3. For a simulator, select the device and press **⌘R**. For your phone, connect it to your Mac, add your Apple Account in Xcode settings and select the phone. On the **TaskZen** target under **Signing & Capabilities**, choose your team and set a unique bundle identifier. Leave automatic signing enabled.
4. Press **⌘R** and follow any trust or Developer Mode prompts on your devices. The first real launch opens an empty, local workspace. Choose **+** to make your first task.

For a simulator you can also skip the project window.

```sh
./ios/TaskZenTools/run.sh
./ios/TaskZenTools/run.sh "iPhone Duo" --sample
./ios/TaskZenTools/run.sh "iPhone 17" --terminal
```

The optional flags start with temporary examples and simulated Plus access on a Debug simulator. Purchases, notifications and external sync are disabled for these examples. A personal build with a different bundle identifier has no access to the official App Store products. Run without them for the simulator’s persistent workspace. On a narrow display, the list fills the available width. On a wide display, tap a different task to select it, then tap it again to edit. The second pane shows the selection and its actions. At accessibility text sizes Task Zen uses one larger pane. In Terminal, tap the mint list name to switch views. The priority moves below each task to leave more room for the title.

### Use the simulator download

If you have Xcode with an iOS simulator runtime, you can try the compiled app without building it. This download runs in Simulator only. For a real phone, use a [TestFlight invitation](TestFlight.md) or the signing steps above.

1. Open a successful [Task Zen build](https://github.com/Schaafd/todo_cli/actions/workflows/task-zen.yml?query=branch%3Acodex%2Ftask-zen). In **Artifacts**, download **task-zen-simulator**. GitHub may ask you to sign in. The archives are kept for 14 days.
2. Extract the artifact and then `TaskZen-simulator.zip`. The app bundle is called `TaskZen.app`.
3. Start an iPhone simulator in Xcode. If only one is booted, open Terminal in the folder containing the app and run the following.

```sh
xcrun simctl install booted TaskZen.app
xcrun simctl launch --terminate-running-process booted com.schaafd.TaskZen --zen-sample
```

For several booted devices, replace `booted` with the identifier from `xcrun simctl list devices booted`. Leave off `--zen-sample` to use a persistent workspace. The regular app ID opens the same local workspace after an update.

## iPhone Duo

<p>
  <img src="../../docs/images/task-zen/Duo-Calm.jpg" width="31%" alt="Today on the Duo outer display">
  <img src="../../docs/images/task-zen/Duo-Projects.jpg" width="31%" alt="Project portals on the Duo outer display">
  <img src="../../docs/images/task-zen/Duo-Terminal.png" width="31%" alt="The compact terminal with a numbered list and keyboard shortcuts">
</p>

On the outer display, you get one list. Open the Duo for a side-by-side view. In Calm the selected task sits over the landscape. In Terminal its details and shortcuts appear on the right. Both modes keep the same selection. Board view shows more columns as the display widens.

<p>
  <img src="../../docs/images/task-zen/Duo-Inner-Calm.jpg" width="98%" alt="Open Duo showing the selected task over a mountain lake on the left and the Today list on the right">
  <img src="../../docs/images/task-zen/Duo-Inner-Projects.jpg" width="48%" alt="The open Duo’s project portals">
  <img src="../../docs/images/task-zen/Duo-Inner-Terminal.png" width="48%" alt="The open Duo’s Terminal with task details beside the list">
  <img src="../../docs/images/task-zen/Duo-Inner-Aurora.jpg" width="48%" alt="Polar sky and the Today list on the inner display">
  <img src="../../docs/images/task-zen/Duo-Inner-Board.jpg" width="48%" alt="To do, In progress and Blocked on the Rice terraces board">
</p>

Captured on the outer and inner displays of the iPhone Duo simulator using example tasks.

## First five minutes

1. Tap **+** and enter `Send proofs #studio @print due Friday ~high est:20m [pin]`. Check the preview and tap **Add**. Turn off **Recognize fields** if the marks are part of the title.
2. Tap the circle to finish. The title gets a line through it, the check sounds and the row lingers for a moment. Tap **Undo** on the message or use **… → Undo**. Visit **Portals → Lists → Completed** to reopen older work.
3. Tap a title to edit. Add notes, dates, a repeat schedule, dependencies or time estimates. With Plus, add subtasks. When the keyboard is open, tap **Subtask** to jump to the next subtask field. **Save** commits the parent and staged subtasks together. Touch and hold a row for details, focus, pin, archive or delete.
4. Tap the heading or **Portals**. **Lists** has the dashboard views and saved searches. **Projects** has a landscape for each project. Choose **+** there to make an empty project. Within a project, the Lists tab offers both project-only and global views. Swipe the landscape horizontally to cycle lists.
5. Tap the music note to play or pause. Hold it and choose **Soundscapes** to mix tracks. **… → Scene & sound** changes the landscape. From a project you can assign a separate scene. Tap the reflection to read another. Playback pauses when you leave unless you enable **Keep playing when locked**.
6. Tap **Terminal** for the console. Tap **calm** or type `calm` at the prompt to return. The selected task, list and search carry across.

Use the sliders beside the progress ring to sort, filter or select multiple tasks. Tap the progress ring for **Activity**, including a week of completions, time logged and suggestions that fit your time and energy. Activity dates use your local time zone. A task’s due date stays on the calendar day you chose when you travel.

## Finishing tasks

Tap the empty circle in Calm or the brackets in Terminal. The change saves immediately, so you can keep moving through the list. Watch the line cross the title and listen for the [Check sound](../TaskZen/Media/Check.wav). If you chose a different chime, your choice stays in place. Tap the check again while it’s visible to reopen the task. **Undo** also works after it disappears.

To see what you’ve accomplished alongside what’s left, open **Today**, tap the sliders above the list and turn on **Keep completed in Today**. This includes tasks finished today from other lists or synced devices, even if they were due earlier or had no date. Project and search filters still apply. At local midnight the finished rows leave Today. Open **Portals → Lists → Completed** for the history. The badge counts only open work. On boards, finished cards move into their own column.

In **… → Settings → When a task is done**, you can change the same setting, choose a chime or turn off sound, haptics and the completion ripple independently. Reduce Motion gives a static strike.

## Import and export

Open **… → Import & export** in Calm, or enter `import` or `export` at the Terminal prompt. Both modes share the same files and review. For continuous sync, [connect your iCloud Drive folder](#share-projects-through-icloud-drive) instead.

### Bring tasks in

1. Choose **Import → Choose a file**. For a quick test, save [Daytrip.csv](examples/Daytrip.csv) to Files and choose it. You can also paste one title per line and tap **Review list**. Start completed lines with `[x]`.
2. Review **Destination**. Keep the projects in the file, send everything to an existing project or create a new one. Missing project names go to Inbox. The Daytrip example has three tasks, one already complete.
3. Leave **Skip likely duplicates** on for the first import. A matching title, project, due day, time and parent title counts as a possible duplicate, even if the notes differ. Turn it off to keep intentional copies. Check the preview for missing relationships, alerts and any connected Reminders lists.
4. Tap **Import** and confirm **Add tasks**. To reverse the whole batch, tap **Undo** on the confirmation. If it disappears, choose **… → Undo** in Calm or press **u** in Terminal before your next edit. Changes to connected projects follow the usual sync rules. Cancel before confirmation to leave the workspace untouched.

Every added task gets a new number. Links between imported tasks follow their new numbers. If a referenced task is missing or skipped, you’ll see a warning before the link is left out. Plus lets you bring in subtasks with their parent relationships. You can also import them as separate tasks for free.

### Save a copy

Choose **Export**, then **Current view** for the filtered list, a **Full project** or **Entire workspace**. The last two include completed and archived tasks. Pick a format, check the count and tap **Save to Files**. Choose a private location outside the live `projects` folder. Exports can contain notes and assignments. Account details, music choices, sync keys and undo history stay out of task files.

| Choose | Useful for |
| --- | --- |
| **CSV** | Spreadsheets. Start with a `title` or `text` column. Other useful headings include `project`, `priority`, `due_date` (YYYY-MM-DD), `due_time` (HH:mm), `reminder_minutes` and `completed`. TSV files also import. |
| **JSON** | Moving the most task detail between Task Zen and the CLI, including repeat settings and manual order. Accepts a task array or a `todos` or `tasks` array inside an object. [Example](examples/Daytrip.json) |
| **Markdown** | Checklists grouped by project, with task details in comments. Project prose belongs in the synced workspace. |
| **Plain text** | Titles and checkbox states, one per line. Choose a destination when the file has no project. |
| **iCalendar tasks** | Calendar apps that support `VTODO` in `.ics` files. Includes compatible due dates, times and alarms. Recurring entries become individual tasks. Events, invites and unsupported alarms are ignored. |

Use UTF-8 and keep each file within 10 MB and 10,000 tasks. Split larger transfers by project. For text like “Pay the bills tomorrow at 4 pm” with automatic date recognition, use **+** or **Add multiple tasks**.

## Siri and Spotlight

Open **… → Settings → Siri & Search**. Tap the Shortcuts link to browse actions or say one of these phrases to Siri. Task Zen opens in the foreground and requires an unlocked device. You can use the actions with Spotlight indexing off.

| Say to Siri | What to expect |
| --- | --- |
| “Add a task in Task Zen” | When asked, say “Pay bills tomorrow at 4 pm”. Check the due date and the on-time alert. |
| “Show today in Task Zen” | Opens Today. You can choose another list in Shortcuts. |
| “Find tasks in Task Zen” | Enter a word, tag or filter to search across projects. |
| “Open a project in Task Zen” | Pick a project and see its tasks. |
| “Open a task in Task Zen” | Choose the task to see its details. |
| “Complete a task in Task Zen” | Choose an open task. You can undo the change in Task Zen. |
| “Start focus in Task Zen” | Starts 25 minutes. Customize the duration or task in Shortcuts. |

In **Shortcuts**, create a shortcut, search for **Task Zen**, then choose an action. For a capture button, choose **Add a Task**, set the task to **Ask Each Time** and optionally select a project. Add the shortcut to your Home Screen, Control Center or a supported iPhone’s Action button. You can pass the result of **Find Tasks** to another action. [Apple’s Shortcuts guide](https://support.apple.com/guide/shortcuts/welcome/ios)

To capture selected text in other apps, create a shortcut with **Add a Task**. Turn on **Show in Share Sheet** in the shortcut’s Details. Choose **Text** as the accepted input and set the task field to **Shortcut Input**. Select a single line in another app and tap **Share**, then your shortcut. It saves immediately. [Apple’s Share Sheet instructions](https://support.apple.com/en-lamr/guide/shortcuts/apd163eb9f95/10.0/ios/27)

For task results, turn on **Show open tasks in Spotlight**, swipe down from the middle of the Home Screen and search for a task title or project. Tap a result for details or continue your search in the app. Indexing includes open titles, project names and match information. Notes stay out of the index. Closed tasks leave it. If a result is stale, open **Siri & Search → Rebuild search index**. Turn off the switch to remove Task Zen’s entries from this device.

## Optional Apple profile

Open **… → Settings → Account** and choose **Sign in with Apple**. Choose your display name and a Home list, then **Save changes**. Open **… → Home** in Calm to jump to that list. The profile belongs to this device. Launch still returns to your last view.

Apple verifies your identity. Task Zen requests no name or email. **Sign out** keeps the profile for a return visit. **Delete profile** removes the saved profile and identifier from this device’s Keychain. To also disconnect Apple, use [Apple’s Sign in with Apple settings](https://support.apple.com/en-us/102571).

Everyone who can open Task Zen on this device can see the same workspace. A profile is optional personalization. Sign-in, sign-out and profile deletion leave tasks, Reminders connections, iCloud Drive and Plus purchases alone.

## Capture and reminders

<p>
  <img src="images/Reminder.jpg" width="31%" alt="Pay all my bills due tomorrow at 4 PM. Changing Remind me to 30 minutes before shows an alert at 3:30 PM.">
  <img src="images/Batch.jpg" width="31%" alt="Review tasks shows a timed task to buy stamps and a separate task to call Kai. Both can be edited before saving.">
  <img src="images/Plus.jpg" width="31%" alt="The optional Task Zen Plus screen compares monthly and yearly plans for subtasks, backgrounds and boards.">
</p>

The first screen shows a reminder moved 30 minutes earlier. The second shows two tasks ready to add together. The last is the [Plus](#task-zen-plus) preview with example US prices. Purchases are disabled in these simulator examples.

**Single** shows the title, destination, due time and alert before you tap **Add**. Try one example at a time.

| What you type | What you get |
| --- | --- |
| `Pay all my bills tomorrow at 4 pm` | Pay all my bills, due tomorrow at 4 PM with an alert at 4 PM |
| `Call Kai tomorrow at 4 pm, remind me 30 minutes before` | A 4 PM deadline and a 3:30 PM alert |
| `Book train on Friday at noon a day before` | A Friday noon deadline and a Thursday noon alert |
| `On Friday at 4 pm pick up film` | Pick up film, due Friday at 4 PM |
| `Buy stamps this afternoon` | Buy stamps, due today at 2 PM |
| `Stretch in 45 minutes` | An alert and deadline 45 minutes from now |
| `Read #studio @print due Friday ~high [pin]` | A pinned high-priority task in Studio, tagged print, with a due day |

A time by itself uses its next occurrence. A day by itself has no automatic alarm. If you ask for an alert without specifying a time, the default due time is 9 AM. Morning, afternoon and evening on a date mean 9 AM, 2 PM and 6 PM. Tonight means 7 PM unless you include a time. The [terminal commands](../../docs/commands.md) also understand delays like `in 45 minutes` and dates like `the day after tomorrow`. Review the preview when a word like “Friday” belongs in a title. Turn off **Recognize fields** to keep the words literally.

When a time appears in **Single**, use **Remind me** below the preview to adjust the alert. For a saved task, open it, pick a due date, turn on **Due time** and choose **Remind me**. Options include Off, On time, 5, 15 or 30 minutes, 1 or 2 hours, 1 or 2 days and 1 week before. Day and week presets keep the wall time across daylight saving changes. A time in the past won't produce a late alert. Remove the time to clear its alert.

Allow notifications when prompted or go to **… → Settings → Reminders**. Task Zen schedules the next 60 local alerts at most and replenishes the queue as you use the app. If more are waiting, open the app regularly. Tap an alert to reach its task. A matching alarm on a connected list is delivered by Apple Reminders after sync. Check notification permissions for both apps. Keep Task Zen open long enough to receive changes from another device.

### Turn a note into tasks

1. Tap **+ → Multiple**. Paste one item per line, separate items with semicolons, or type `Call Kai tomorrow at 4 pm then book a train on Friday`. Bullet lists and common action phrases work too.
2. Tap **Review**. Check the split, titles and dates. Edit lines or use **…** to move or remove one. **Back** returns the edited lines to the input area. To split strictly by lines, disable **Recognize fields** before review.
3. Tap **Add** with the count. You can add up to 100 rows at once. One **Undo** reverses that save.

**Subtasks** in Plus treats the first line as the parent. Try `Plan dinner #home: choose a menu, invite Sam, buy groceries`. Check that the first row is the parent before you save. For an existing parent, open it and choose **Subtasks → Generate steps from text**, review the suggestions, tap **Stage** and save the parent. The steps share the parent's project. Splitting runs on the device and uses the actions in your text.

## Lists and boards

<p>
  <img src="../../docs/images/task-zen/Board.jpg" width="31%" alt="Today as a board with two tasks in To do and five drop targets above the cards">
  <img src="../../docs/images/task-zen/Egret.jpg" width="31%" alt="Today as a list with the White egret scene from Animals">
  <img src="../../docs/images/task-zen/Waves.jpg" width="31%" alt="The same list with Indigo waves from Prints">
</p>

For a custom order, tap the sliders beside the progress ring and choose **Sort by → Manual**. In Terminal, tap the current sort until it reads **manual**. Both modes keep the same order.

Hold the three-line handle until the task lifts. Drag to the upper or lower half of another row and release at the insertion line. To move one place, tap the handle and choose **Move up** or **Move down**. You can change the sort and come back to Manual without losing your arrangement.

With Plus, tap the three-column button beside the list controls or type `board` in Terminal. Swipe sideways for **To do**, **In progress**, **Blocked**, **Done** and **Cancelled**. Tap a status at the top to jump to that column.

1. **Hold a card’s title** until it lifts. A quick tap opens the editor.
2. Drag to a status at the top to move the card to that column, even if it’s offscreen. Release when the status lights up.
3. To reorder, drag over the upper or lower half of another card. The line shows where the card will land.

Tap **…** on a card or use VoiceOver actions for the same moves. Tap the list icon to switch back. At large text sizes, press and hold a status button to read its name.

The board keeps your project, date, pins and search filters. Project and date boards include matching completed and cancelled tasks so you can bring them back. A status-specific view like Blocked only shows matching cards. When a move takes a task outside the filter, open **Portals → All open** or **All tasks** to find it. Moving to Done also runs your normal repeat rule. Use **Undo** for an accidental move.

## Task Zen Plus

The free iPhone app includes Calm and Terminal, lists, projects, the four Essentials scenes, portal animations, music, ordinary batch entry, reminders, focus, manual sorting, iCloud Drive and Apple Reminders sync.

**Task Zen Plus** unlocks seven more background packs, adding and generating subtasks, and boards. Choose **… → Settings → Task Zen Plus**. US pricing is **$4.99 per month** or **$49.99 per year**, billed for the full period. The two plans unlock the same features. The initial subscription catalog is set up for the US storefront. Confirm the price and period in Apple's purchase sheet. [TestFlight purchases use Apple's sandbox](TestFlight.md#test-plus).

Eligible US customers see **Start 7-day free trial**. Pick a plan and confirm the offer, renewal date and amount on Apple’s sheet. The full Plus feature set is available during the trial. It renews at the selected price unless cancelled. Both plans share [one introductory offer per eligible subscription group](https://developer.apple.com/help/app-store-connect/manage-subscriptions/set-up-introductory-offers-for-auto-renewable-subscriptions/). Switching plans or reinstalling does not reset eligibility. Check **Manage Subscription** to review the trial or cancel.

To recover access on a new device, use **Restore Purchases** with the same Apple Account. Wait for **Restoring purchases…** to finish. If the purchase was recent and no plan appears, check your Apple Account’s subscriptions and try restoring again. You don’t need to buy the plan twice.

A live subscription renews until cancelled through **Manage Subscription** or **Settings → Apple Account → Subscriptions**. Deleting the app does not cancel it. If access ends, tasks, relationships and manual order are retained. Existing subtasks still sync and can be edited and completed. Your premium scene assignments are saved and an available background appears until access returns. The standalone CLI continues to work independently.

[Privacy policy](Privacy.md) · [Terms of use](https://www.apple.com/legal/internet-services/itunes/dev/stdeula/)

## Start a focus session

<p>
  <img src="images/Focus.jpg" width="31%" alt="The 25-minute Focus dial with a Start button inside the circle">
  <img src="images/Soundscapes.jpg" width="31%" alt="Gymnopédie No. 1 and rain playing together in Soundscapes">
  <img src="images/My-Songs.jpg" width="31%" alt="My songs shows two sample library picks and a Spotify song link">
</p>

*Focus and Soundscapes share My songs. The simulator uses sample titles. On your phone, tap **Choose from Apple Music** to pick your own songs.*

Tap **Focus** and choose a task, or use **Open focus** to track time without a task. Tap the duration to pick a preset from one minute to two hours. Use **−** and **+** for one-minute adjustments. To change the default, go to **… → Settings → Focus**.

Tap the **25:00 circle** to start, tap again to pause and tap once more to resume. The buttons below the dial do the same thing. To finish early, choose **End session** and log whole minutes or discard the time.

- **Listen while you work.** Choose [My songs](#my-songs) or a built-in [soundscape](#soundscapes). The music and timer work independently.
- **Put the clock away.** Tap **Done**, switch modes or leave the app. The timer keeps running. Open **Focus** to see it again.
- **Review your time.** Finished sessions appear in **Activity** the next time the app checks its clock. Task minutes appear in its details and sync with the CLI. **Activity → Focus on this device** counts sessions and keeps open focus minutes separate.

In **… → Settings**, adjust contrast, compact rows, reflections, chimes, haptics and ripples. Task Zen also follows iOS text size, Reduce Transparency and Reduce Motion. On iOS 26 and later, supported controls use Liquid Glass. Higher contrast and Reduce Transparency give controls a solid backing. On a small screen or at larger text sizes some dock buttons use icons alone. VoiceOver announces each action and task state. Use the Actions rotor on a task in either mode to edit it, read details, pin it, start focus, archive it or ask to delete it.

## Landscapes and music

<p>
  <img src="../../docs/images/task-zen/Grove.jpg" width="31%" alt="Late afternoon sun entering a cedar grove">
  <img src="../../docs/images/task-zen/Tide.jpg" width="31%" alt="The moon over the ocean at dusk">
  <img src="../../docs/images/task-zen/Dune.jpg" width="31%" alt="A soft sunset behind amber dunes">
</p>

Open **… → Scene & sound**. Choose **This list** for the current view, **Project** for the project you have open or **Default** for any view without a more specific choice. Choose a pack and tap a tile to apply it. A list inside a project has its own setting, separate from the same list across all projects. **Use inherited background** removes an override. Imported projects get an Essentials scene until you change or clear it.

| Pack | Scenes |
| --- | --- |
| Essentials · Free | Stillwater, Cedar light, Moon tide, Amber dunes |
| Landscapes · Plus | Polar sky, Rice terraces |
| Animals · Plus | White egret, Snow fox |
| Art · Plus | Vermilion sun, Water lilies |
| Prints · Plus | Indigo waves, Rose linen, Contours |
| Graphic design · Plus | Orbit, Atelier, Solstice |
| Gradients · Plus | Afterglow, Lagoon, Apricot sky, Raincloud, Glacier |
| Colors · Plus | Black, Denim, Plum, Cedar, Terracotta, Petrol |

### Try a transition

<p>
  <img src="../../docs/images/task-zen/Ripple.jpg" width="31%" alt="Tidal ripple bends the treeline and reveals the sea below the mountains">
  <img src="../../docs/images/task-zen/Vortex.jpg" width="31%" alt="Vortex curls the seascape around a sunlit forest">
  <img src="../../docs/images/task-zen/Portal.jpg" width="31%" alt="Prism warp refracts a band of color between the forest and desert">
</p>

<p>
  <img src="images/With-motion.jpg" width="48%" alt="With motion on the unfolded Duo. The sunlit dunes are already visible inside the wave, with the lake still outside it.">
  <img src="images/After-motion.jpg" width="48%" alt="After motion on the unfolded Duo. The lake stays visible across both panes while the wave passes.">
</p>

Both images show the switch from **Today** to **All open** on the Duo simulator. On the left, **With motion** reveals the dunes inside the ripple. On the right, **After motion** keeps the lake until the ripple settles. You can use the new task list right away in either case.

[Compare both reveals and completion options](images/Reveal.mp4) · 9 seconds, MP4. Recorded in the Mac preview with sample tasks. The Check chime was added at the tap.

[Watch all four transitions](images/Portals.mp4) · 11 seconds, MP4. The video and stills use Task Zen’s shader over example iPhone screens. The three portraits above show Tidal ripple, Vortex and Prism warp.

1. In Calm, go to **… → Settings → Portal animation**. You can also find these controls under **Scene & sound**.
2. Turn on **Vary backgrounds by list** for automatic changes. **All open** keeps the base scene. Other lists draw from the same pack and, for smaller packs, Essentials. A background set for **This list** always wins. Existing custom defaults stay in place unless you enable variation.
3. Choose **Tidal ripple** and tap **Preview transition**. Try both **Reveal background** options. **With motion** shows the new landscape inside the widening wave. **After motion** lets the old image settle first, then fades to the destination over 0.62 seconds at Natural speed. These options also work with Vortex and Prism warp on devices with the shader. Choose a speed or tap **Replay**. The preview saves your choices and leaves your tasks, list and soundscape alone.
4. To compare two fixed scenes, open **Today → … → Scene & sound → This list** and pick **Stillwater**. Switch to **Next 7 days** in **Portals** and choose **Moon tide** for that list. Both scenes are free. Switch back to Today.

| Portal animation | What you’ll see | Natural speed with motion |
| --- | --- | --- |
| Tidal ripple | A drop falls for 0.44 seconds. The impact bends the view as the next landscape appears. | 3.15 seconds |
| Vortex | A slow swirl reveals the new scene. | 1.90 seconds |
| Prism warp | A lens sweeps diagonally across the screen, splitting the light into colors. | 1.65 seconds |
| Soft fade | The scenes blend without bending the image. | 0.70 seconds |
| Off | The destination opens immediately. | Instant |

Choose **Brisk**, **Natural** or **Unhurried**. The time next to **Preview transition** updates with your choice. You can tap, scroll or use the keyboard before a transition finishes. iOS **Reduce Motion** turns off both portals and completion ripples without changing the saved settings.

The shorter ripple when you finish a task has its own switch under **Settings → When a task is done → Ripple**. Use **Higher contrast** to make tasks stand out over bright artwork.

## Soundscapes

Open **… → Soundscapes** or hold the music note and choose **Soundscapes**. All built-in sounds play offline on the free plan.

1. Pick **Classical → Gymnopédie No. 1**, then **Nature → Rain & distant thunder**. Tap a track to start it. Adjust each layer with its own slider. The minus button removes a layer.
2. Try **Nature** on its own for Pacific swells, dawn birds, a stream, crickets or a fire. **Originals → Follow the scene** changes music with the landscape. Choosing a specific piece lets it continue across projects.
3. Tap **Timer** for 15, 30, 45, 60 or 90 minutes. Turn on **Keep playing when locked** for background playback and Lock Screen controls. Playback pauses if you disconnect headphones.
4. Under **Settings → When a task is done**, choose **Check**, **Bloom**, **Drop** or **Bowl** and tap **Preview chime**. Turn on **Chime in Silent Mode** if you also want completion feedback when the phone is silenced. During a soundscape, chimes use the same media output.

### My songs

From **Focus** or **… → Soundscapes**, tap **My songs**. Both places show only your saved picks.

- **Choose from Apple Music** opens the library picker after you grant access. Select one or more songs from your Music library. Tap a pick to play the library songs in order from there. Tap again to pause or resume. The music note in Calm controls the same player. Cloud tracks may need a connection and active access to the music.
- **Add a song link** saves a shortcut. In Spotify or Apple Music, use **Share → Copy Link** on a song. Give it a name, paste the link and tap **Save song**. Tap the shortcut to open that song in the music app or browser. Press Play there if needed. External playback uses that app’s controls. Links stay out of the automatic queue.
- Swipe a pick to remove it or use **… → Remove from My songs**. Your original library stays intact. Picks stay on the device and never appear in task exports.
- To switch back, open **Soundscapes** and tap **Return to mix** or play a built-in track. The built-in mixer can blend its own music with nature. The personal queue plays separately.

**No sound?** Start a track, press Volume Up and check the output shown under the track name. Check Bluetooth or AirPlay if you expected the phone speaker. Raise at least one layer’s slider. Previews and manually started mixes use media volume even in Silent Mode. If a call or a route change paused playback, tap Play.

[Recording credits and sources](Sound.md) · [Sample classical music](../TaskZen/Media/Satie.m4a) · [Sample the coast](../TaskZen/Media/Coast.m4a) · [Listen to Check](../TaskZen/Media/Check.wav) · [Sample the bowl](../TaskZen/Media/Bowl.wav)

## Share projects through iCloud Drive

The exchange format is the CLI’s `projects/*.md`. Choose a private folder you control. Everyone who can read that folder can read your tasks, notes and project metadata. You can start on either device.

### Starting on iPhone

1. Create a folder called **Task Zen** at the top of **iCloud Drive** in Files.
2. In Calm choose **… → Sync & backup → Choose a folder in Files**. Select **Task Zen**. For an existing workspace, choose the folder containing `projects`, one level above the Markdown files.
3. Review the counts and any conflicts, then tap **Connect and sync**. Connecting a new empty folder creates its `projects` directory. In Files or Finder, choose **Keep Downloaded** for the workspace.
4. When **projects** is available on your Mac, run `todo-zen info` to check the folder. The desktop commands below use that same workspace.

### Starting on a Mac

Install the [Task Zen beta of Todo CLI](../../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive) first. The optional `todo-zen` launcher picks an isolated profile. Your normal `todo` command continues to use its existing location.

Choose **one** way to create a new folder. Skip this part if you already have a shared folder.

| Goal | Command |
| --- | --- |
| Start with no tasks | `todo-zen --init` |
| Copy your existing Markdown once | `todo-zen --copy-from "$HOME/.todo"` |

A copy leaves the originals in place and refuses to overwrite an existing destination. It includes project Markdown only. Wait for the destination to finish uploading and follow steps 2 and 3 in Files. Use `todo-zen` for future work on that copy.

```sh
todo-zen info
todo-zen list
todo-zen tui
```

For a different location, set `TASK_ZEN_DIR` to the **absolute path** of the folder containing `projects`. The default is `$HOME/Library/Mobile Documents/com~apple~CloudDocs/Task Zen`. The beta installer adds `todo-zen` alongside `todo`.

The launcher keeps profile settings and backups in `~/Library/Application Support/Task Zen/CLI`. The CLI can also write its history, saved searches and other side files beside `projects` in the shared folder. iOS reads only the project files. iOS preferences, search shortcuts, timer state, local Undo history and device links stay in the app.

### How updates reach the other device

The phone checks the folder when Task Zen becomes active, after edits, and periodically while it stays open. Pull down on the task list or use **Sync now** for an immediate check. Wait for iCloud to download changes before switching devices. The shared desktop dashboard checks for changes every 15 seconds while idle. Press `r` to reload immediately. Choose Manual with `s` to see the same order and use Shift+↑ or Shift+↓ to move the selection.

Independent fields can merge. For example, the CLI can rename a task while the phone changes its priority. When both edit the same field, open **Sync & backup → Compare fields** to see the competing values and choose the version to keep. If a task number was reused, Task Zen asks which version to keep. For unrelated tasks with the same ID, **Keep both** is available when there are no relationships or Reminders links to split. A missing project file pauses sync. A missing task on Drive is reviewed before it is removed locally. Deleting a task locally and confirming that action normally removes it from its Markdown file at the next sync.

Use one writer at a time when offline. Files can delay delivery or report conflicting versions. Resolve those in Files or Finder before retrying. The app checks that the files are unchanged before replacing them. Keep independent backups, especially before joining two populated workspaces.

## Sync with Apple Reminders

1. For a first test, create an empty list in Reminders and a small project in Task Zen. Both can be populated, but connecting them exchanges **the entire list and project**, including completed items. Anyone sharing the list can see what you export.
2. Choose **… → Sync & backup → Choose a Reminders list**. Allow full Reminders access when iOS asks. Task Zen needs read and write access for two-way sync and only fetches task details for the lists you choose.
3. Choose both **Project** and **List**. Tap **Preview two-way sync**. Check the two names first. **Incoming** counts changes from Reminders, **Outgoing** counts changes from Task Zen, and **Identical pairs** links matching tasks without copying them. Review the titles and notes, resolve any conflicts, then tap **Connect and sync**.
4. Change a title or check off a reminder. Return to Task Zen and confirm the change. Make another edit in Task Zen, then check Reminders. You can always use **Sync now**.

Pair each project with one list, on **one phone** per shared workspace. That phone carries edits between Reminders and the Markdown folder. Other devices can use the folder alone. Keep the phone online and open Task Zen to finish pending transfers.

If you paired the wrong project, look for **Reminders · [project name]** above the list. Tap **Disconnect list** in that section and leave iCloud Drive connected. This keeps existing copies on both sides. Pair the intended project and check the preview before confirming. Review any earlier copies separately.

| Shared field | How it travels |
| --- | --- |
| Title and notes | The description becomes the Reminders note. If there has been no shared description, additional notes can supply the text. Clearing a shared description keeps those separate notes out of Reminders. |
| Due day and time | A date and local time travel both ways. A day-only edit keeps an existing Reminders time zone and seconds. |
| Alarm | A single relative alarm with a supported offset can sync. Keep absolute, multiple, location-based and other custom alarms in Reminders. Change those there before replacing the alert in Task Zen. |
| Priority | P1–P4 map to EventKit priorities 1, 3, 5 and 9. An unset Reminders priority reads as medium. |
| Completion | Finish or reopen on either side. Other Task Zen statuses stay in Markdown. |
| New tasks and deletion | Unique identical rows can pair on first connection. Different rows can create new tasks on both sides. Missing linked items require a decision to restore or delete. Use **Compare fields** to review conflicts. |

Markdown also keeps tags, contexts, pinning, subtasks, dependencies, effort, dates, time and other CLI fields. Manual order and parent links travel through Markdown. Reminders URLs and native repeat rules stay in Reminders. Use a single repeat rule for each task. Task Zen creates the next occurrence for its own rules when you finish a task, including when it receives the completion from Reminders or a connected Markdown folder. Importing older completed tasks does not generate a backlog. CLI templates remain managed by the CLI.

New cancelled and archived tasks stay out of Reminders. To move a linked task or its parent to another project, disconnect the original list first. Pausing keeps its links. Disconnecting leaves the original reminder in place. If the new list has no match, review the request to create a new reminder there or cancel the transfer. A missing match on a new list can’t delete your task.

If access is lost or a list becomes read-only, reconnect from **Sync & backup** after fixing access.

## Use a keyboard

| Keys | Action |
| --- | --- |
| ↑ ↓ or `k` `j` | Move the selection |
| ← → or `h` `l` | Switch lists |
| `1` … `9` | All open, Today, Overdue, Pinned, Next 7 days, No date, In progress, Blocked, Completed |
| `g` / `G`, Home / End, Page ↑ / ↓ | Jump to the top, bottom or seven rows away |
| `a` / `n` or ⌘N | Quick add / full editor |
| Shift+A | Add multiple tasks |
| `b` | Switch board and list |
| Shift+↑ / Shift+↓ | Reorder a card or a task in Manual sort |
| Shift+← / Shift+→ | Move a card to the previous or next status |
| Return or `e`, `i` | Edit / read details |
| Space or `x`, `p` | Complete or reopen / toggle pin |
| `d` or Delete | Ask to delete |
| `u`, ⌘Z or Ctrl+Z | Undo a local change |
| `/`, ⌘F or Ctrl+F, `s` | Search / cycle sort |
| `v` / `m` | Portals / switch modes |
| `:` or ⌘K or Ctrl+K | Command prompt |
| `r` / `?` or F1 | Sync / keyboard guide |
| Esc / `q` | Back out of a filter or project / return to Calm from Terminal |
| ⌘S or Ctrl+S, Ctrl+N | Save in the editor / focus the subtask field |

The command prompt accepts task commands, including short aliases, without running a system shell. Try these one at a time. Substitute an actual ID for `12`.

```text
add Read proofs #studio @print +Kai due Friday ~high est:25m [pin]
quick Keep @home in this title
batch Buy milk tomorrow at 4 pm then call Sam
steps Plan dinner: invite Kai, buy bread, set the table
board
todo add "Order paper #studio" --due tomorrow --priority high -t print --dry-run
quick Take five --project "Writing room" -c home
ls -p studio --pinned --sort priority
project studio
today
search is:open (due:today OR is:overdue)
show 12
edit 12 Check the second proof
edit 12 --due tomorrow --at 16:00 --remind 30m
edit 12 --priority high --due none
pin 12
done 12
reopen 12
undo
calm
```

**Command tips**

| Goal | Syntax |
| --- | --- |
| Open a screen | `siri` and `spotlight` open Siri & Search. Use `account`, `plus`, `sound`, `scene`, `settings`, `sync`, `import`, `export` or `focus` to jump directly to that screen. |
| Set fields | `add` reads inline fields. `quick` keeps inline marks literal. Both accept `-p` or `--project`, `--priority`, `--due`, `--at`, `--remind`, repeatable `-t` tags and `-c` contexts. An inline project wins over the default. |
| Schedule | Try `add Pick up film --due tomorrow --at 16:00 --remind 30m`. A new time defaults to an on-time alert. Choose `on-time`, `5m`, `15m`, `30m`, `1h`, `2h`, `1d`, `2d` or `1w`. Use `--remind none` to keep the time without an alert, `--at none` to keep only the day, or `--due none` to clear the schedule. |
| Review first | Append `--dry-run` to open the filled editor. Choose Save to add it or Cancel to leave it out. |
| Change one task | `edit 12` opens the editor. A title, `--text`, `--priority`, `--due`, `--at`, `--remind` or `-p` applies immediately. Use `--from-project` to check the source. A project move includes subtasks. |
| Include quotes or flags | Quotes group a name or phrase. Try `quick -- --priority is an option` for a title that starts with a flag. |
| Find a slice of a list | Use `list` or `ls` with `--today`, `--overdue`, `--pinned`, `--all`, `--status`, `--priority`, `-p` and `-t`. Use `--sort` with `agenda`, `priority`, `id`, `title` or `manual` to change the ordering. |
| Run a saved search | Type `search @Short reads` for a saved search called Short reads. A name without a matching saved search works as a tag or context. |

The prompt handles everyday task and list commands. Use **Sync & backup** for local snapshots. Run desktop backup and CLI configuration commands on the Mac.

Search starts in the current view and narrows results as you type. Choose **All projects** to include other projects and closed tasks. Tap a result to select it, or press Return to keep the whole filtered list. Clear the filter with **×** or Esc.

Search understands plain words, quotes, parentheses, `AND`, `OR`, `NOT`, dates, comparisons, wildcards and field filters. Try `project:studio tag:print`, `estimate:<=20 is:active` or `due:today..tomorrow`. Use **Save search** for a named search across projects. Find it again in **Portals → Lists**.

## Recover a workspace

**Sync & backup → Save snapshot** creates a local restore point. **Restore** makes a safety copy of the current data, disconnects sync, stops focus and brings back the saved workspace. If a local file becomes unreadable, opening the app offers the previous saved version when available. Restoring locally does not rewind shared files or Reminders. Reconnect and review the differences.

Use `todo-zen backup create --name before-change` on your Mac for a separate project backup. A local phone snapshot disappears with the app. Wait for sync and check the project files before deleting an installation.

## Update or uninstall

For a beta update, open TestFlight and tap **Update** next to Task Zen. For an update from source, download a fresh copy or pull the latest branch with `git pull --ff-only` and run the same Xcode scheme again using the same team and bundle ID. Keep local signing changes separate from incoming project changes. Rebuild the Mac preview with `./ios/TaskZenTools/mac-preview.sh`.

To remove Task Zen, finish pending sync, verify your backups and disconnect the folder and lists. Use **Remove App → Delete App** on iPhone. The shared folder and Apple Reminders items remain. To remove the simulator build and its local data, delete it from that simulator’s Home Screen. To remove just the Mac preview, move `dist/TaskZen/Task Zen Preview.app` to Trash. To remove both installed commands, use `./install.sh uninstall` in the checkout or follow the [uninstall guide](../../INSTALLATION.md#uninstall). Keep its local backups until you have verified another copy.

[Privacy](Privacy.md) · [Developer checks and format details](Testing.md) · [Artwork](Artwork.md) · [Sound sources and licenses](Sound.md) · [Original scores](../TaskZenTools/compose.py) · [CLI reference](../../docs/commands.md)
