# Building and checking Task Zen

[User guide](README.md) · [GitHub workflow](../../.github/workflows/task-zen.yml) · [Shared Xcode scheme](../TaskZen.xcodeproj/xcshareddata/xcschemes/TaskZen.xcscheme)

From a checkout on macOS, use **Xcode 27.1 or later** for iPhone Duo. Select the TaskZen scheme. ⌘R launches the app and ⌘U runs its hosted tests and interface flows. To run the portable checks without Xcode, install the Command Line Tools and [uv](https://docs.astral.sh/uv/) and run from the repository root.

```sh
uv run --locked sh ios/TaskZenTools/check-core.sh
```

The script builds a temporary Swift executable. A Python fixture sends real `ProjectMarkdownFormat` output to Swift, then checks the result with the shipping Python models. A second test invokes the installed `todo` through the bridge with a synthetic home, edits a Swift-created task on the CLI, then checks the original Reminders link in Swift. These tests leave the normal CLI profile alone.

The [Actions workflow](https://github.com/Schaafd/todo_cli/actions/workflows/task-zen.yml) selects available simulators with `simctl`. The phone and Duo run in separate jobs. Each job captures example screens from the compiled app, runs unit and UI tests, then uploads previews. The Duo job also builds an unsigned Release for physical devices and packages a Debug simulator app. No private signing keys are required by CI.

The Duo presents two screens to the screenshot utility. The workflow requests both, so an inactive screen can yield a black image. Separately, the layout test renders the same workspace at compact and regular sizes in both modes, checking selection and content across changes. Its `task-zen-layouts` artifact contains SwiftUI renders at the tested sizes. The simulator UI test also drives the [Duo hinge](https://developer.apple.com/documentation/xcuiautomation/xcuihinge) across displays, captures each mode, and verifies that an unsaved edit survives the change. CI checks that both open-display screenshots exist. This test is only compiled for the iOS 27 simulator SDK and never moves a physical hinge.

## Where to look

| Files | Responsibility |
| --- | --- |
| [Item](../TaskZen/Core/Item.swift), [Book](../TaskZen/Core/Book.swift), [Vault](../TaskZen/Core/Vault.swift) | Task fields, parent and dependency constraints, repeats, targeted undo, local storage and snapshots |
| [Capture](../TaskZen/Core/Capture.swift), [Agenda](../TaskZen/Core/Agenda.swift), [Query](../TaskZen/Core/Query.swift), [ConsoleCommand](../TaskZen/Core/ConsoleCommand.swift) | Quick add, counts, sorting, filters and the console |
| [Markdown](../TaskZen/Core/Markdown.swift), [DriveFiles](../TaskZen/Core/DriveFiles.swift), [Merge](../TaskZen/Core/Merge.swift) | Project files, coordinated folder access and conflict plans |
| [ReminderSync](../TaskZen/Core/ReminderSync.swift), [Reminders](../TaskZen/Apple/Reminders.swift), [Library](../TaskZen/Apple/Library.swift) | Reminders reconciliation, EventKit adapter, foreground sync and local commit |
| [Desk](../TaskZen/UI/Desk.swift), [Workspace](../TaskZen/UI/Workspace.swift) | Shared selection, keyboard controls, panels, lifecycle and adaptive layout |
| [Atmosphere](../TaskZen/UI/Atmosphere.swift), [Sound](../TaskZen/Apple/Sound.swift) | The visual transition, completion wave, chime and music |
| [Core tests](../TaskZenChecks/ZenCheck.swift), [iOS tests](../TaskZenChecks/AppleTests.swift), [UI tests](../TaskZenChecks/FlowTests.swift) | Checks for parsing, disk safety, reconciliation, audio resources and complete user actions |

## Data contract

The authoritative exchange files are `projects/<name>.md` in a user-selected folder. Task IDs must be positive integers unique across the workspace. Task Zen generates IDs above the highest one it has seen. A task can have one parent in its project. Dependency and blocking references are reciprocal. Broken references and cycles pause the operation.

A project uses YAML front matter followed by prose and checkbox rows. Names use 1–240 UTF-8 bytes, with no leading dot, slash, backslash or control character. Wrapped project descriptions, including prose that looks like a checkbox, stay separate from the task rows. Checked titles support 1–500 single-line characters. The visible checkbox, inline tokens and HTML metadata must travel together. Leave the `<!-- id:… -->` and `<!-- todo:… -->` comments intact. A task date is a calendar label. The original time and offset are retained when changing a day. Timestamps for edits and completions represent instants.

Task Zen uses `custom_fields.zenReminder` for a SHA-256 digest of the external reminder ID when available. The raw local EventKit identifiers and each route’s previous shared fields are stored in the app. `zenUseDescription` keeps a previously shared description from falling back to separate notes if the description is cleared in any of the three editors. `zenManagedRepeat` and `zenNextID` prevent repeated creation of an occurrence. The CLI preserves these custom fields.

An atomic local file in Application Support stores the current book, up to 100 reversible changes, preferences, searches, focus data, a Drive bookmark and synchronization bases. A previous version and a manual snapshot are separate files. Recovery saves a copy of the current file and disconnects external services. The format version is checked on load.

The folder uses the [directory picker and security-scoped access](https://developer.apple.com/documentation/uikit/providing-access-to-directories). Files may be on iCloud Drive or another writable provider. The app coordinates access, checks for unresolved provider conflicts, uses the CLI write lock when writing, compares the original bytes and reads back its proposed Markdown before replacing files. Multi-file updates attempt rollback if a write fails. File coordination and a local lock cannot serialize concurrent edits on separate offline devices.

[EventKit full access](https://developer.apple.com/documentation/eventkit/accessing-the-event-store) is requested only from the list chooser. Each connection targets one writable calendar. The app refetches before committing a reviewed batch. Existing Reminders alarms and repeat rules remain owned by the system. File and EventKit commits are independent. Sync can be retried after interruption. Avoid sharing a list with more than one active bridge.

## Test boundaries

Debug launch flags `--zen-sample`, `--zen-terminal`, `--zen-projects` and `--zen-scene=Grove` use example tasks in a simulator. `--zen-blank` uses a separate temporary test folder. `--zen-reset` only resets that test folder when combined with `--zen-blank`. Device releases exclude those fixtures. The optional Mac preview always uses the temporary sample data. The preview and sample workspaces cannot connect external folders or lists.

The EventKit integration test requires a disposable simulator. The hosted workflow pre-grants access there and writes a marker in the test app’s container. The test creates a unique calendar on a local source, reads only that calendar, and removes it at teardown. It also reloads the saved links, edits project Markdown separately, changes a reminder in a second EventKit store and checks that all three copies agree. A timed reminder exercises preservation of a time, time zone, alarm and URL after changing its due day. It skips on an ordinary local run and is excluded on physical devices. Folder tests use temporary directories and the real file coordinator. They do not sign in to a cloud account.

## Before distributing a signed build

Use two test devices and disposable projects. Keep personal tasks out of screenshots, console logs and test reports.

1. Run the [Apple device setup](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices). Check the app icon, launch, safe areas and rotation. With an unsaved editor open, switch between Closed, Partially Open and Open in [Device Hub](https://developer.apple.com/documentation/xcode/interacting-with-your-app-in-device-hub). Check focus order with VoiceOver and a hardware keyboard.
2. Try large text, Increase Contrast, Reduce Motion, Reduce Transparency and Silent Mode. Switch scenes with music playing, then background the app and return.
3. Choose a fresh iCloud Drive folder on the first phone. Add a task on the Mac and verify its arrival on the phone. Complete it there, wait for Files to deliver it, then reopen it in the TUI.
4. Disconnect the network. Edit different fields of the same task on two devices, reconnect and verify the merge. Repeat with conflicting titles and verify that neither is replaced before review.
5. Pair a disposable Reminders list on one device. Test permissions denied, granted and revoked, a time-specific due date, an existing alarm, edits on both sides, completing, reopening, deletions and cancellation. Check that a second list is unchanged.
6. Restore a snapshot. Check that external services remain disconnected and the shared copies are unchanged until a new review.

The project includes a [privacy manifest](../TaskZen/PrivacyInfo.xcprivacy). The file timestamp reason covers metadata read from a folder the user specifically selected. Recheck the [Apple reason definitions](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons) when changing storage or adding SDKs.
