# Building and checking Task Zen

[User guide](README.md) · [GitHub workflow](../../.github/workflows/task-zen.yml) · [Shared Xcode scheme](../TaskZen.xcodeproj/xcshareddata/xcschemes/TaskZen.xcscheme)

From a checkout on macOS, use **Xcode 27.1 or later** for iPhone Duo. Install the [Metal Toolchain](https://developer.apple.com/documentation/xcode/downloading-and-installing-additional-xcode-components) for portal shaders and the matching iOS runtime. Select the TaskZen scheme. ⌘R launches the app and ⌘U runs its hosted tests and interface flows. To run the portable checks without Xcode, install the Command Line Tools and [uv](https://docs.astral.sh/uv/) and run from the repository root.

```sh
uv run --locked sh ios/TaskZenTools/check-core.sh
```

The script builds a temporary Swift executable. A Python fixture sends real `ProjectMarkdownFormat` output to Swift, then checks the result with the shipping Python models. A second test invokes the installed `todo` through the bridge with a synthetic home, edits a Swift-created task on the CLI, then checks the original Reminders link in Swift. A real stdio MCP client changes the title and reminder offsets on that task while a simulated Reminders row marks it complete. The check reloads the result from Markdown and verifies the shortcut identity, Spotlight removal, completion and alarm in both clients. Repeating the merge must produce zero writes. These tests leave the normal CLI profile alone. The Swift and Python suites also use [the same capture examples](../TaskZenChecks/SharedPhrases.json) with the clock fixed at local noon on December 12, 2026. Each example checks the exact title, calendar day, time and reminder. A [separate client check](../TaskZenChecks/LegacyClient.swift) exercises the original HTTP app’s dates, queued edits and in-memory Core Data cache in six time zones. It verifies that time, reminder, manual position and parent survive reopening and that the old tag format still loads.

The [upgrade fixture](../TaskZenChecks/Legacy-1.0.json) was encoded by the 1.0 build 2.1 code (`b2a500d`). It uses invented tasks, opaque example identifiers and a dummy folder bookmark. The check opens that workspace with the current app, imports a time from a linked reminder and checks that the links survive another save and reload.

For a longer offline check, run `uv run --locked sh ios/TaskZenTools/check-core.sh --stress`. The [stress test](../TaskZenChecks/SyncStress.swift) changes independent fields across 13 tasks for 500 sync cycles. It reopens the encoded workspace after each exchange, checks the shared and private fields, and requires the next sync to have zero writes. This test simulates the remote rows. The iOS tests below cover EventKit itself.

## Check portal motion

On a Mac with Metal, run the [GPU check](../TaskZenChecks/PortalGPU.swift) from the repository root. It compiles the app’s shader with a synthetic texture sampler and checks 510 frames. It measures the accelerating drop and the outward travel of the reflections, rejects solid outlines, checks color and sampling bounds and verifies clean first and last frames. It runs without Xcode or a task workspace.

```sh
work="$(mktemp -d)"
xcrun swiftc -O ios/TaskZenChecks/PortalGPU.swift -o "$work/check-portals"
"$work/check-portals"
```

The [Mac preview](README.md#explore-an-isolated-preview) compiles the same source with the [Metal compiler](https://developer.apple.com/documentation/metal/building-a-shader-library-by-precompiling-source-files) when installed. With only Command Line Tools, you can use the **task-zen-preview-metal** artifact from a successful [Task Zen run](https://github.com/Schaafd/todo_cli/actions/workflows/task-zen.yml) for your checkout. Extract it, then run the following command with the directory containing `source.sha256` and `default.metallib`. The script checks that the shader source matches before building.

```sh
TASKZEN_PREVIEW_METAL="$HOME/Downloads/task-zen-preview-metal" ./ios/TaskZenTools/mac-preview.sh
```

The app captures the destination controls over the previous background in memory. It applies the [layer effect](https://developer.apple.com/documentation/swiftui/view/layereffect(_:maxsampleoffset:isenabled:)) to that image so live UIKit controls keep working. On iOS 18 and later it [prepares the shader](https://developer.apple.com/documentation/swiftui/shader/compile(as:)) in the background. Try scrolling or switching projects while the wave travels. The new interaction should take effect immediately.

## Phone and Duo tests

The [Actions workflow](https://github.com/Schaafd/todo_cli/actions/workflows/task-zen.yml) runs the iPhone 17 and iPhone Duo jobs separately. On the beta branch a newer push keeps the active run and replaces any older queued revision. Duo uses Xcode 27.2, matching the TestFlight archive. The iPhone 17 job also runs the Python tests for capture, CLI profiles, MCP, the Mac bridge and web edits. These jobs work without private signing keys.

| Check | What to look for |
| --- | --- |
| Screenshots | The phone and folding jobs capture the running app after the interaction tests. The [pixel check](../TaskZenTools/verify-previews.swift) rejects missing text and SwiftUI warning tiles. The phone freezes Prism warp, Vortex and Tidal ripple at 37% progress between Stillwater and Polar sky. It also captures the drop in flight and just after impact. The unfolded Duo captures the wave over both panes. At the same crest, the pixel check compares With motion and After motion. The final image must converge on the destination landscape. |
| Terminal rows | The phone switches from Today (four rows) to All open (seven) and back. During the fall, the text in each destination should match its settled state. The check compares the left side of the rows in each image so it catches hidden or overlapping titles even when VoiceOver can find the right tasks. |
| Data and navigation | Create, edit and undo tasks. Keep a chosen reminder through relaunch, review a batch, recover a draft from a locked upgrade and add a subtask with the keyboard. Preview and replay a transition on the free plan. Try project selection, commands, large text, the tappable Focus dial and switching modes with a paused session. Verify the timed strike and the option to keep today’s completions in both modes. |
| Drag and tap | In the free workspace, drag the third row above the second in both Calm and Terminal. Tap the handle and move the row down. On a Plus board, reorder a card, tap to edit and move a card to an offscreen column. Check cancellation when a task changes during a drag. |
| Search | Check that editing a task, changing a query or scope, or reaching a timed deferral invalidates earlier results. |
| File exchange | Check CSV, JSON, Markdown, plain text and iCalendar round trips, malformed records, duplicate handling, private field filtering, fresh task IDs, parent and dependency remapping and a single undo. The simulator reviews a sample spreadsheet. On a phone also exercise the Files provider, cancellation, a second preview and a save outside the sync folder. |
| Sound | Decode all 20 assets and check duration and signal. Exercise playback, solo layers, stale requests, session modes, chimes and the sleep timer. A fake player checks that only picks enter the queue and a cancelled request cannot start later. The sample UI saves links without opening them. Confirm library access, a cloud track, app handoff, speaker volume, headphone disconnect, lock behavior and Silent Mode on a physical device. |
| Account | Exercise sign-in state, revocation, return visits, device-only Keychain access and sample isolation. Use a physical device for Apple’s sign-in sheet. |
| Shortcuts and Spotlight | Exercise seven App Intents, task identity, search continuation, opt-in, edits and deletion during an index update. Try voice recognition on a device. |
| Downloads | The phone job saves all phone layouts in `task-zen-phone-layouts`. The Duo folding job also builds an unsigned device release and packages a Debug simulator app. |

Each Duo group runs on a fresh Mac with its own simulator. A reboot alone can leave the accessibility and display services short of memory. All four groups must pass on the same commit. XCTest saves stills to limit recording overhead.

| Duo group | Checks | Screenshots |
| --- | --- | --- |
| Folding and previews | The unsaved draft, both displays and the background reveals | `task-zen-duo-layouts` and `task-zen-previews-duo` |
| Storage and services | The isolated Reminders calendar, local StoreKit, audio, file handling and different text sizes | `task-zen-duo-hosted-layouts` |
| Editor and boards | Compose, batch, schedule, focus, undo and drag | `task-zen-duo-editor-layouts` |
| Lists and sound | My songs, Soundscapes, file review, Today, previews and Terminal | `task-zen-duo-lists-layouts` |

The Duo exposes two displays. The workflow folds or opens the simulator and captures the active panel in each pose. The UI test opens the simulator, changes selection and mode, and folds it back with an unsaved edit. CI captures the active inner display during the test, rejects blank frames and verifies the saved title and selection on the outer display. Separately, a layout test renders the same workspace at compact, narrow and regular sizes in both modes with different text sizes.

The [native XCTest hinge control](https://developer.apple.com/documentation/xcuiautomation/xcuihinge) was added in [Xcode 27.3](https://developer.apple.com/documentation/xcode-release-notes/xcode-27_3-release-notes). The iOS 27.3 simulator SDK enables that path for local UI tests. Earlier local SDKs omit that specific test. GitHub’s Duo runner uses a [pinned MIT simulator helper](https://github.com/artemnovichkov/hinge/tree/06cb720276281da7f1aadd3874acb0d0ae5eb2b5) compiled after a SHA-256 check. Only the disposable CI simulator runs it. It uses simulator-specific APIs and is never linked into Task Zen or its downloadable builds.

## Where to look

| Files | Responsibility |
| --- | --- |
| [Item](../TaskZen/Core/Item.swift), [Book](../TaskZen/Core/Book.swift), [Vault](../TaskZen/Core/Vault.swift) | Task fields, parent and dependency constraints, repeats, targeted undo, local storage and snapshots |
| [Capture](../TaskZen/Core/Capture.swift), [Agenda](../TaskZen/Core/Agenda.swift), [Query](../TaskZen/Core/Query.swift), [ConsoleCommand](../TaskZen/Core/ConsoleCommand.swift) | Quick add, counts, sorting, filters and the console |
| [Markdown](../TaskZen/Core/Markdown.swift), [DriveFiles](../TaskZen/Core/DriveFiles.swift), [Merge](../TaskZen/Core/Merge.swift) | Project files, coordinated folder access and conflict plans |
| [ReminderSync](../TaskZen/Core/ReminderSync.swift), [Reminders](../TaskZen/Apple/Reminders.swift), [Library](../TaskZen/Apple/Library.swift) | Reminders reconciliation, EventKit adapter, foreground sync and local commit |
| [Desk](../TaskZen/UI/Desk.swift), [Workspace](../TaskZen/UI/Workspace.swift) | Shared selection, keyboard controls, panels, lifecycle and adaptive layout |
| [Atmosphere](../TaskZen/UI/Atmosphere.swift), [Sound](../TaskZen/Apple/Sound.swift) | The visual transition, completion wave, chime and music |
| [Schedule parser](../TaskZen/Core/SchedulePhrase.swift), [Batch capture](../TaskZen/Core/BatchCapture.swift), [Alerts](../TaskZen/Apple/TaskAlerts.swift) | Local interpretation, review, batch insertion, notification reconciliation and tap handling |
| [Scenes](../TaskZen/Core/Scenes.swift), [Portal shader](../TaskZen/UI/Portal.metal), [Board](../TaskZen/UI/Board.swift) | Scene selection, full-screen transitions and the five status columns |
| [Task movement](../TaskZen/UI/TaskMovement.swift), [Task order](../TaskZen/Core/TaskOrder.swift) | Grip and card gestures, visible drop targets and manual ranking. Drag data stays in the current workspace |
| [Plus](../TaskZen/Apple/PlusStore.swift), [Membership](../TaskZen/UI/Membership.swift) | Verified StoreKit access, purchase, restore and management |
| [Core tests](../TaskZenChecks/ZenCheck.swift), [iOS tests](../TaskZenChecks/AppleTests.swift), [UI tests](../TaskZenChecks/FlowTests.swift) | Checks for parsing, disk safety, reconciliation, audio resources and complete user actions |

### Desktop entry points

Run `uv run --locked pytest tests/test_mcp_server.py tests/test_spotlight.py` for the stdio client, read-only tool list, shared edits, undo, stale-result guards and data limits. On macOS, `TASK_ZEN_TEST_INDEX=1 uv run --locked python scripts/check_install.py` builds a separate search companion for a temporary profile, sends synthetic titles to the system index, checks the result count after completion and removes the entries before uninstall. Leave that environment variable unset to skip actual indexing. Set `TASK_ZEN_TEST_ACTIONS=1` as well for a Mac window, Services capture, four native App Intents, entity lookup, draft preservation and stale-result rejection. Both checks use disposable profiles.

The [Mac companion](../../src/todo_cli/macos/TaskZenSearch.swift) and [MCP server](../../src/todo_cli/cli/mcp_server.py) use the same [workspace operations](../../src/todo_cli/application/task_tools.py). [User setup](../../docs/TaskZenSearch.md)

#### Refreshing the Mac action catalog

With `--identity`, the installer compiles both Swift files locally under the `TaskZenSearch` module name and copies the data-only `Metadata.appintents` catalog generated by Xcode into the signed app. The standard ad hoc build omits the provider and catalog because macOS requires a team identity for registration. The [Mac workflow](../../.github/workflows/task-zen-mac.yml) checks that its actions, entities and phrase templates match the bundled copy.

After changing [MacActions.swift](../../src/todo_cli/macos/MacActions.swift), build a new catalog with full Xcode from the repository root.

```sh
catalog=$(mktemp -d)
python3 -I macos/build_shortcuts.py "$catalog"
shasum -a 256 -c "$catalog/sources.sha256"
cp "$catalog"/Metadata.appintents/{extract.actionsdata,version.json} src/todo_cli/macos/Metadata.appintents/
grep 'macos/MacActions.swift$' "$catalog/sources.sha256" > macos/shortcuts.sha256
python3 -I macos/build_shortcuts.py --verify "$catalog"
TASK_ZEN_TEST_ACTIONS=1 uv run --locked python scripts/check_install.py
```

With only Command Line Tools, use the **task-zen-mac-shortcuts** artifact from the Mac workflow for the exact revision. Verify both source hashes before copying those two JSON resources. Automated tests call the actions in-process. To check system registration, [install with an Apple Development identity](../../docs/TaskZenSearch.md#mac-shortcuts-and-siri), launch once and look for **Task Zen Search** in Shortcuts. A Siri voice test needs an unlocked Mac with Siri enabled.

## Data contract

The authoritative exchange files are `projects/<name>.md` in a user-selected folder. Task IDs must be positive integers unique across the workspace. Task Zen generates IDs above the highest one it has seen. A task can have one parent in its project. Dependency and blocking references are reciprocal. Broken references and cycles pause the operation.

A project uses YAML front matter followed by prose and checkbox rows. Names use 1–240 UTF-8 bytes, with no leading dot, slash, backslash or control character. Wrapped project descriptions, including prose that looks like a checkbox, stay separate from the task rows. Checked titles support 1–500 single-line characters. The visible checkbox, inline tokens and HTML metadata must travel together. Leave the `<!-- id:… -->` and `<!-- todo:… -->` comments intact. A task date is a calendar label. The original time and offset are retained when changing a day. Timestamps for edits and completions represent instants.

For creation, edit and completion timestamps, use a full ISO 8601 date and time with a zone. Version 1.4 writes UTC with a `+00:00` offset and keeps the CLI’s six fractional digits when needed. It reads whole seconds too. The parser matches the [fractional seconds setting](https://developer.apple.com/documentation/foundation/date/iso8601formatstyle/includingfractionalseconds) to each timestamp so older versions of Foundation can read both forms. The round-trip test checks the exact completion time in Python after an edit in Swift.

The Swift and Python models share these optional Markdown `custom_fields`. Older tasks can omit every field.

| Field | Meaning |
| --- | --- |
| `zenDueTime` | Local wall-clock `HH:mm` on the task's existing due day |
| `zenAlertMinutes` | Minutes before due. Zero means on time. Absent means no alert. Supported values are 0, 5, 15, 30, 60, 120, 1440, 2880 and 10080 |
| `zenOrder` | Signed integer for the manual list and board order. Missing values default to `min(id, 4000000000) × 1048576`. Equal ranks use task ID. Moving usually adjusts one row |

The app reschedules local alerts after edits, undo, sync, restoration and significant clock changes. An open task with a confirmed matching native alarm is excluded. Local alerts for a day or week use calendar arithmetic across daylight saving changes. EventKit relative offsets are measured in seconds.

Task Zen uses `custom_fields.zenReminder` for a SHA-256 digest of the external reminder ID when available. The raw local EventKit identifiers and each route’s previous shared fields are stored in the app. `zenUseDescription` keeps a previously shared description from falling back to separate notes if the description is cleared in any of the three editors. `zenManagedRepeat` and `zenNextID` prevent repeated creation of an occurrence. The CLI preserves these custom fields.

An atomic local file in Application Support stores the current book, up to 100 reversible changes, preferences, searches, focus data, a Drive bookmark and synchronization bases. A previous version and a manual snapshot are separate files. Recovery saves a copy of the current file and disconnects external services. The format version is checked on load.

The folder uses the [directory picker and security-scoped access](https://developer.apple.com/documentation/uikit/providing-access-to-directories). Files may be on iCloud Drive or another writable provider. The app coordinates access, checks for unresolved provider conflicts, uses the CLI write lock when writing, compares the original bytes and reads back its proposed Markdown before replacing files. Multi-file updates attempt rollback if a write fails. File coordination and a local lock cannot serialize concurrent edits on separate offline devices.

[EventKit full access](https://developer.apple.com/documentation/eventkit/accessing-the-event-store) is requested only from the list chooser. Each connection targets one writable calendar. The app refetches before committing a reviewed batch. One relative, supported time alarm round-trips through the shared fields. The app preserves custom, multiple, absolute and location-based alarms and native repeat rules. File and EventKit commits are independent. Sync can be retried after interruption. Avoid sharing a list with more than one active bridge.

## Test boundaries

Debug launch flags `--zen-sample`, `--zen-terminal`, `--zen-open`, `--zen-projects`, `--zen-board`, `--zen-manual`, `--zen-transition`, `--zen-vortex`, `--zen-ripple`, `--zen-fall`, `--zen-impact`, `--zen-switch`, `--zen-after`, `--zen-arrived` and `--zen-scene=Grove` use example tasks in a simulator. `--zen-blank` uses a separate temporary test folder. `--zen-reset` only resets that test folder when combined with `--zen-blank`. Device releases exclude those fixtures. The optional Mac preview always uses the temporary sample data. The preview and sample workspaces cannot connect external folders or lists.

The EventKit integration test requires a disposable simulator. The hosted workflow pre-grants access there and writes a marker in the test app’s container. The test creates a unique calendar on a local source, reads only that calendar, and removes it at teardown. It also reloads the saved links, edits project Markdown separately, changes a reminder in a second EventKit store and checks that all three copies agree. A timed reminder exercises preservation of a time, time zone, alarm and URL after changing its due day. It skips on an ordinary local run and is excluded on physical devices. Folder tests use temporary directories and the real file coordinator. They do not sign in to a cloud account.

## StoreKit checks

`TaskZenTests` contains [Plus.storekit](../TaskZenChecks/Plus.storekit). A local `SKTestSession` tests both subscriptions with the app’s transaction listener running. The test catalog is excluded from the release archive. No switch in a device build grants access.

- **Both devices** check that each plan starts with one free week for an eligible customer. Buying the monthly plan consumes group eligibility for the yearly plan. Before showing a trial or starting checkout, the app checks [StoreKit eligibility](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/iseligibleforintrooffer) and looks for an introductory purchase in the current customer’s [verified history](https://developer.apple.com/documentation/storekit/transaction/all). This catches a just-expired trial while eligibility catches up. The tests check purchase, restore, expiration and restore after expiration. A pending approval, a cancelled purchase or an expired history must leave Plus locked. A second checkout and a simultaneous restore cannot interrupt a purchase.
- **The iPhone 17** buys each plan in the active app scene. The headless tests prefer a runtime outside iOS 26.3 through 26.5 because those simulators can reject the catalog from the command line ([Apple issue FB22237318](https://developer.apple.com/forums/thread/826971)).
- **The hosted Duo** hangs presenting checkout on iOS 27.1 and 27.2. The test exercises [StoreKit’s outside-the-app purchase](https://developer.apple.com/documentation/storekittest/sktestsession/buyproduct(identifier:options:)) for each plan. It waits for the transaction listener to grant access without forcing a refresh.

A tap on **Restore Purchases** calls [AppStore.sync()](https://developer.apple.com/documentation/storekit/appstore/sync()) once. The app checks [current entitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements) immediately. If empty, it waits a total of up to two seconds between additional reads. Only verified current subscriptions to the two known products unlock Plus.

While Task Zen is open, the app listens for [subscription status changes](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/status-swift.struct/updates) and checks the end date even without a new purchase. A signed, unexpired entitlement works offline. Only a [billing grace period](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalstate/ingraceperiod) with verified renewal information for that subscription can extend access past the paid period. A revoked or expired subscription stays locked.

The StoreKit test keeps the transaction history when it moves from monthly to yearly. After forcing expiration, the test waits up to 30 seconds for StoreKit to update both open workspaces. Both must lose access before a fresh workspace attempts Restore Purchases. The deadline tests cover the exact expiration time, billing retry, revocation, offline use and the end of a grace period.

Use `--zen-sample` with `--zen-free` to inspect the locked experience on a Debug simulator. An unmodified sample simulates Plus. Sample workspaces cannot purchase.

The official bundle uses `com.schaafd.TaskZen.plus.monthly` and `com.schaafd.TaskZen.plus.yearly` in the Task Zen Plus subscription group at the same service level. Product prices come from StoreKit. The sample shows US examples. A live plan without a StoreKit price is marked unavailable and cannot be purchased. Verify the live catalog in [TestFlight](TestFlight.md#test-plus). Sandbox testing is separate from submitting subscriptions or a build for public review.

## Internal TestFlight builds

[Install a private beta and try sync](TestFlight.md) · [TestFlight workflow](../../.github/workflows/task-zen-testflight.yml) · [Apple’s internal tester guide](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/)

The public repository contains source and test fixtures. A private TestFlight invitation is separate. The release job uses [Apple cloud signing](https://developer.apple.com/help/account/certificates/cloud-managed-certificates/) and limits the upload to internal testing. It cannot submit an App Store release or invite testers.

1. Run `python3 -B -m unittest discover -s ios/TestFlight` locally. The tests use a temporary key and intercept the Xcode export. A push changing the release scripts or workflow on `codex/task-zen` performs a credential-free archive check by default.
2. Require a successful [Task Zen run](https://github.com/Schaafd/todo_cli/actions/workflows/task-zen.yml) on the same app source, project, CLI and tests. Inspect the [source check](../TestFlight/verified-source.sh) before changing its exceptions.
3. Protect the GitHub environment `task-zen-testflight` with a required owner review, no admin bypass and only the branch `codex/task-zen`. The sole owner must be able to review their own deployment. Keep the environment empty between releases.
4. Update the beta testing notes in `ios/TestFlight` and include `[task-zen-internal]` in the owner’s release commit message. Push to the iOS branch. This requests a deployment after the device archive and source checks pass.
5. Review the pending deployment. Verify the exact commit, workflow, dependencies and branch tip. Supply `ASC_KEY_ID`, `ASC_ISSUER_ID` and the original contents of `ASC_PRIVATE_KEY` as temporary **environment** secrets only for an authorized upload. Never put them in the source tree, commit, command arguments, logs or artifacts. [GitHub reads environment secrets when the job starts](https://docs.github.com/en/actions/reference/security/secrets#when-github-actions-reads-secrets).
6. Approve only that run. The job rebuilds the archive on a fresh hosted runner, checks the branch tip again and exports through Xcode. Remove all three environment secrets after the attempt, including on failure. Verify the environment is empty.
7. Check the build in App Store Connect after Apple processes it. Add only the intended build to the private group, review **What to Test** and check that the build is available to the intended tester. Leave automatic distribution off. If an upload ends with an uncertain result, check the build list before retrying.

The [archive check](../TestFlight/release.py) inspects the app ID, platform, build number, privacy manifest, Reminders permission string, export declaration, audio background mode, the original 19 sound files, visual assets and all seven App Intents in the compiled metadata. The hosted tests also check the new Check chime and Music permission text. The archive is built without Apple credentials. A local ad hoc signature carries the Sign in with Apple capability into Xcode’s cloud signing step. The check reads back the signature and requires only the expected Default entitlement. Reassess privacy and export compliance when the app’s APIs, dependencies or cryptography change. The folder picker grants access to a chosen iCloud Drive folder. The app has no CloudKit database or private iCloud container to deploy.

## Physical device checklist

Start with [the 1.4 checks](TestFlight.md#try-task-zen-14), then [check the existing controls](TestFlight.md#check-the-existing-controls) for the two-layer mix and Lock Screen playback, Apple profile, Siri, Spotlight and the seven-day offer.

Use two test devices and disposable projects. Keep personal tasks out of screenshots, console logs and test reports.

1. Run the [Apple device setup](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices). Check the app icon, launch, safe areas and rotation. With an unsaved editor open, switch between Closed, Partially Open and Open in [Device Hub](https://developer.apple.com/documentation/xcode/interacting-with-your-app-in-device-hub). Check focus order with VoiceOver and a hardware keyboard.
2. Try large text, Increase Contrast, Reduce Motion, Reduce Transparency and Silent Mode. Switch scenes with music playing, then background the app and return.
3. Choose a fresh iCloud Drive folder on the first phone. Add a task on the Mac and verify its arrival on the phone. Complete it there, wait for Files to deliver it, then reopen it in the TUI.
4. Disconnect the network. Edit different fields of the same task on two devices, reconnect and verify the merge. Repeat with conflicting titles and verify that neither is replaced before review.
5. Pair a disposable Reminders list on one device. Test permissions denied, granted and revoked, a time-specific due date, an existing alarm, edits on both sides, completing, reopening, deletions and cancellation. Check that a second list is unchanged.
6. Restore a snapshot. Check that external services remain disconnected and the shared copies are unchanged until a new review.

The project includes a [privacy manifest](../TaskZen/PrivacyInfo.xcprivacy). The file timestamp reason covers metadata read from a folder the user specifically selected. Recheck the [Apple reason definitions](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons) when changing storage or adding SDKs.
