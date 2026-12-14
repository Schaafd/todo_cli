# Task Zen privacy policy

Effective December 14, 2026 · [Task Zen guide](README.md)

Task Zen works without a Task Zen account. The app stores tasks, notes, preferences, search history you save, focus data, undo history and local snapshots in its own storage on your device. There is no developer-operated task server, advertising, analytics SDK or cross-app tracking. The app processes natural-language entry and batch splitting on the device.

## Search, accounts and playback

**Sign in with Apple is optional.** Apple authenticates you and provides an app-specific identifier. Task Zen requests no name or email. A device-only Keychain entry stores that identifier, the display name you choose and a Home list. Signing out keeps the profile with a one-way identifier match for a return visit. A different Apple Account replaces the saved profile. **Settings → Account → Delete profile** removes this local record. You can also [disconnect Task Zen in Apple’s settings](https://support.apple.com/en-us/102571). Your tasks, file connections and purchases stay separate. Anyone with access to the unlocked app can see the same tasks.

**Siri and Shortcuts** can process spoken or typed requests. Apple handles speech and assistant processing under your device settings. Task Zen provides task titles, projects and task results to the actions you run. Other steps in a shortcut can use those results. Actions require device authentication. **Spotlight** indexing is optional and local to each device. It includes open task titles, project names, display numbers and match identifiers. Task notes are excluded. Turn off **Settings → Siri & Search → Show open tasks in Spotlight** to remove those entries.

**Built-in soundscapes** are bundled. If you enable playback while locked, iOS can show the mix title and artist in Now Playing. Task and project names stay out of playback information.

**My songs** is optional. The Music picker needs Media & Apple Music permission. Task Zen saves the titles, artists and identifiers you choose in local preferences and snapshots. You can remove a saved pick without changing your library. Only songs you select enter the app’s playback queue. Removing Music access in iOS Settings stops future library playback. Saved choices remain until removed.

## What leaves the device

| Feature you choose | What happens |
| --- | --- |
| Files and iCloud Drive | Task Zen reads and writes project Markdown in your chosen folder. It can include titles, notes, assignments, schedules, project metadata, links and opaque reminder match keys. Your Files provider handles transfer, storage and sharing. Anyone with access to that folder may read the projects. |
| Import and export | Import reads one file for a preview. Confirmed tasks can sync to connected projects. Exports can contain readable titles, notes, schedules and assignments. The chosen destination controls storage and sharing. Exports exclude account data, music choices and sync identifiers. |
| Music and song links | Apple may stream songs you play through Music. Links are saved as song identifiers without tracking parameters. Tapping a link opens the song in Apple Music, Spotify or a browser. Those services handle playback and account information. Task Zen sends no task data to them. |
| Apple Reminders | Two-way sync needs full Reminders access. The app reads list names to let you choose a destination. It reads and writes reminders for projects you connect. A paired list can contain titles, a shared description or notes, due dates and times, compatible alerts, priority and completion state. Other people with access to a shared list can see that content. |
| Notifications | Task Zen gives iOS the title and timing of scheduled local alerts. The system can show previews on the Lock Screen. You can hide previews or disable notifications in Settings. |
| Task Zen Plus | Apple processes payments and provides signed transaction information to the app through StoreKit. Task Zen uses that information on the device to check access. Task Zen does not send task text to the App Store with a purchase or receive your payment card details. |

Apple controls its own services and any diagnostics and feedback shared through TestFlight. See [Apple’s privacy policy](https://www.apple.com/legal/privacy/). If you choose a different Files provider, its privacy terms apply to that folder.

## Mac companion and MCP

[Task Zen Search](../../docs/TaskZenSearch.md) reads the selected local workspace. Services sends selected text to a draft for review. When installed with an Apple Development identity, Mac Shortcuts can also read open titles and projects, add a task or complete one. These actions work with indexing off. Mac indexing is separate from the iPhone setting. Disable it in the companion to remove its results. Spotlight may independently index files in your shared folder.

The local MCP server starts on demand. Clients can read workspace data including notes, focus history, recurring templates and task history, and the full configuration permits changes. The server uses local pipes. Your chosen client may send results to its model provider. Review the client’s privacy settings and choose `--read-only` when write access is unnecessary.

## Your choices

You can use the app offline. In **Sync & backup**, disconnect a folder or list to stop future exchanges. Turn off system permissions in iOS Settings. Disconnecting leaves the files and reminders already copied to those services in place.

Before deleting the app, export important work and delete the optional profile if you want to clear its Keychain entry. Deleting the app removes its local workspace and snapshots. Device backups, synced copies, CLI files, undo history on other devices and provider backups can remain. Remove copies from each location separately if you want them gone. Deleting Task Zen does not cancel a subscription. Manage your plan in **Settings → Apple Account → Subscriptions**.

For a privacy question, use the TestFlight feedback channel or [the project's issue tracker](https://github.com/Schaafd/todo_cli/issues). Issues are public. Leave out personal task details, account information and screenshots containing private data.
