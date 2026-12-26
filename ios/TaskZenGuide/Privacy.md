# Task Zen privacy policy

Effective December 23, 2026 · [Task Zen guide](README.md)

Task Zen works without a Task Zen account. The app stores tasks, notes, preferences, search history you save, focus data, undo history and local snapshots in its own storage on your device. There is no developer-operated task server, advertising, analytics SDK or cross-app tracking. The app processes natural-language entry and batch splitting on the device.

## Widgets and voice capture

**Widgets** read a protected display file in an App Group shared between Task Zen and its widget extension on this device. It contains counts, activity totals, the display mode and timer state. The file is excluded from device backup. **Show titles on widgets** is off by default. Turning it on adds a limited selection of task titles and identifiers, due dates and times, pin, status and priority indicators, project names and a linked Focus task title. The file contains no notes, sync connections or account credentials.

Titles may be visible to people who can see your screen. You can turn them off in **Settings → Widgets & Action Button**. Task Zen removes the shared copy and requests a new display without titles. The system controls when widgets refresh and may briefly display an older version. Removing a widget leaves the underlying tasks intact.

**Speak to Task Zen** is optional. It uses microphone access and Apple’s [on-device speech recognition](https://developer.apple.com/documentation/speech/sfspeechrecognitionrequest/requiresondevicerecognition) only while capturing a phrase in the foreground. Task Zen does not save audio or send recordings to a server. If local speech is unavailable, you can type instead. Review each transcript or opt into **Save after speaking** for a three-second countdown. A saved task follows your normal local storage, sync and alert choices. **Start a Pomodoro** does not require microphone access.

## Search, accounts and playback

**Sign in with Apple is optional.** Apple authenticates you and provides an app-specific identifier. Task Zen requests no name or email. A device-only Keychain entry stores that identifier, the display name you choose and a Home list. Signing out keeps the profile with a one-way identifier match for a return visit. A different Apple Account replaces the saved profile. **Settings → Account → Delete profile** removes this local record. You can also [disconnect Task Zen in Apple’s settings](https://support.apple.com/en-us/102571). Your tasks, file connections and purchases stay separate. Anyone with access to the unlocked app can see the same tasks.

**Siri and Shortcuts** can process spoken or typed requests. Apple handles speech and assistant processing under your device settings. With Plus, Task Zen can look up, read and update tasks without opening a list. Task automations require local device authentication. Results can include task identifiers and numbers, titles, projects, status, completion, priority, pin, due date and time, remaining estimates and timer information. Siri can speak titles or display an interactive card. A search can match a note, but task results exclude note contents and attachments. Other steps can send results to the apps you choose. Review your shortcuts before sharing them.

**Spotlight** indexing is optional and local to each device. It includes open task titles, project names, display numbers and match identifiers. Task notes are excluded. Turn off **Settings → Siri & Search → Show open tasks in Spotlight** to remove those entries.

**Built-in soundscapes** are bundled. If you enable playback while locked, iOS can show the mix title and artist in Now Playing. Task and project names stay out of playback information.

**My songs** is optional. The Music picker needs Media & Apple Music permission. Task Zen saves the titles, artists and identifiers you choose in local preferences and snapshots. You can remove a saved pick without changing your library. Only songs you select enter the app’s playback queue. Removing Music access in iOS Settings stops future library playback. Saved choices remain until removed.

## Planning and attachments

**Scheduling suggestions** use your task dates, remaining estimates and the limits you set. The planner runs on your device without reading Calendar. An event you save in Apple’s editor stays separate from the original task.

**Photo and video attachments** are optional. You choose individual items through Apple’s picker. Task Zen keeps protected copies in the app’s storage, including a resized still image for a photo. A video may retain original metadata. Device backup settings can apply. Undo, local recovery copies and snapshots can keep earlier attachments after you remove them from a task. The app periodically clears unused copies. It does not delete your originals.

**Web previews** are optional. Opening a task does not fetch the links in its description. A link may include private information or an access token. Share it only with people who should have access.

## What leaves the device

| Feature you choose | What happens |
| --- | --- |
| Add to Calendar | Task Zen sends the title and a proposed start and end time to Apple’s event editor. You decide whether and where to save the event. Your selected calendar provider and people with access to a shared calendar can see the saved details. |
| Mac terminal media | Adding a local photo or video keeps the file path and file identity in a private reference on that computer. Only a random ID and media type enter a task. Removing the attachment from the Mac clears its local reference. Removing a task or undoing an attachment may leave a reference in the local CLI profile. HTTPS links form part of a description and may sync. Using Open sends the URL to your browser. |
| Links and web media | Choosing Preview link, Load image or Load video can send the URL to the site and its media providers. Those services may receive your network address and request information. Direct media uses temporary files. Open hands the address to your browser or another app. |
| Files and iCloud Drive | Task Zen reads and writes project Markdown in your chosen folder. It can include titles, notes, assignments, schedules, project metadata, links, text formatting, opaque local attachment references and reminder match keys. Attached photos and videos stay out of the project folder. Your Files provider handles transfer, storage and sharing. Anyone with access to that folder may read the projects. |
| Import and export | Import reads one file for a preview. Confirmed tasks can sync to connected projects. Exports can contain readable titles, notes, schedules and assignments. The chosen destination controls storage and sharing. Exports exclude account data, music choices, local attachment references, attached media and sync identifiers. |
| Music and song links | Apple may stream songs you play through Music. Links are saved as song identifiers without tracking parameters. Tapping a link opens the song in Apple Music, Spotify or a browser. Those services handle playback and account information. Task Zen sends no task data to them. |
| Apple Reminders | Two-way sync needs full Reminders access. The app reads list names to let you choose a destination. It reads and writes reminders for projects you connect. A paired list can contain titles, a shared description or notes, due dates and times, compatible alerts, priority and completion state. Other people with access to a shared list can see that content. |
| Notifications | Task Zen gives iOS the title and timing of scheduled local alerts. The system can show previews on the Lock Screen. With **Settings → Hide task titles in alerts**, Task Zen uses a generic title and removes pending and previously delivered task alerts with visible titles. Optional Focus alerts never contain task names. Change Apple Reminders previews separately in iOS Settings. |
| Task Zen Plus and one-time packs | Apple processes payments and provides signed transaction information to the app through StoreKit. Task Zen uses that information on the device to check access. Task Zen does not send task text to the App Store with a purchase or receive your payment card details. |

The free `todo` and `todo-zen` commands work without a purchase record. Task Zen does not export Apple purchase data to Terminal or your projects.

Apple controls its own services and any diagnostics and feedback shared through TestFlight. See [Apple’s privacy policy](https://www.apple.com/legal/privacy/). If you choose a different Files provider, its privacy terms apply to that folder.

## Mac companion and MCP

**Desktop voice** is optional. Task Zen Search requests microphone and Speech Recognition access for on-device dictation on a supported Mac. The terminal uses a local Vosk model when you explicitly configure one and choose Record. Neither path stores a recording. Review your words before you add a task. The terminal’s display preferences and the companion’s layout, sounds and task effects stay on this Mac.

[Task Zen Search](../../docs/TaskZenSearch.md) reads the selected local workspace. Services sends selected text to a draft for review. When installed with an Apple Development identity, Mac Shortcuts can also read open titles and projects, add a task or complete one. These actions work with indexing off. Mac indexing is separate from the iPhone setting. Disable it in the companion to remove its results. Spotlight may independently index files in your shared folder.

The local MCP server starts on demand. Clients can read workspace data including notes, focus history, recurring templates and task history, and the full configuration permits changes. The server uses local pipes. Your chosen client may send results to its model provider. Review the client’s privacy settings and choose `--read-only` when write access is unnecessary.

## Your choices

When changing views, Task Zen can briefly hold an image of its own workspace in memory to draw the transition. It never writes this image to a file. It releases the image when the transition finishes or the app becomes inactive. Task Zen covers its window when iOS moves it to the background for the app switcher. This does not lock the app or prevent screenshots. You can also turn on **Settings → Hide task titles in alerts**. Device notification, backup and screen capture settings still apply.

You can use the app offline. In **Sync & backup**, disconnect a folder or list to stop future exchanges. Turn off system permissions in iOS Settings. Disconnecting leaves the files and reminders already copied to those services in place.

A local restore keeps the previous workspace so you can undo the restore. Task Zen keeps the manual snapshot separately and can retain an unreadable copy for recovery. A restore disconnects sync, clears the current Focus session and turns off Spotlight indexing. Cloud files, Reminders and Apple subscriptions stay unchanged.

Before deleting the app, export important work and delete the optional profile if you want to clear its Keychain entry. Deleting the app removes its local workspace and snapshots. Device backups, synced copies, CLI files, undo history on other devices and provider backups can remain. Remove copies from each location separately if you want them gone. Deleting Task Zen does not cancel a subscription. Manage your plan in **Settings → Apple Account → Subscriptions**.

For help or a privacy question, visit [Task Zen support](Support.md). Reports on the project’s issue tracker are public. Use a generic example and leave out personal task details, account information and screenshots containing private data.
