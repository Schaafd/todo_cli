# Security and reliability review

Task Zen 1.5 · Updated December 30, 2026 · [Tester checklist](TestFlight.md) · [Privacy](Privacy.md)

This dated review covers the 1.5 beta app, widgets, shared file format, Mac companion, CLI, TUI, local integrations and delivery workflow. It combines source review, regression tests and local builds using disposable workspaces. It does not certify every device or external provider. Keep the private beta separate from a decision to release publicly.

## December 30 follow-up

These changes are on the review branch. Check the installed build before following the new menu paths. The older release candidate keeps the board and sort icons above the list.

| What could go wrong | Protection in this update | Check with sample data |
| --- | --- | --- |
| A notification switches projects under an unfinished draft | Wait until the editor or selection closes, then recheck the notification against the latest task | Start an edit in one project and open a reminder for another. Save the first edit and check both projects. |
| An editor loses its Save button on a short screen | Keep confirmation controls visible on scroll | On a folded Duo, type in Tags and save while the keyboard is open. Reopen the task and check the tags. |
| The Add button blends into an inactive Mac window | Retain the scene color under the glass | Compare Calm and board view with another window in front. The plus sign should remain visible. |
| Back discards text in the subtask generator | Ask before discarding, including when opened from the parent editor | Enter two steps, cancel, choose Keep editing, then review, stage and save. |
| Adding a date or project changes other parts of a title | Replace only the intended field and keep other recognized values and escaped text | Type a timed task, change its date and check the time, project and reminder. |
| A folder changes between sync preview and writing | Recheck the selected folder and projects directory. Stop on incomplete downloads and unexpected file types. | Let a second device create or replace an empty projects folder after preview. Verify that a fresh preview is required. |
| A file used by the workspace, an attachment or a widget is replaced by a link or folder | Read bounded ordinary files and keep cleanup from descending into folders | Run the storage, media and widget checks against a disposable profile. |
| A backup target changes during confirmation, or a safety copy cannot be restored | Recheck the destination and selected files. Stop before replacing projects if the safety copy exceeds the read limit or contains duplicate task IDs. | Run the [backup checks](../../tests/test_backup_cli.py) and [storage checks](../../tests/test_storage_hardening.py). |
| Two Terminal exports or backups choose the same name | Preserve the first file. Deleting a project requires a new safety copy. | Run the [export checks](../../tests/test_export_contract.py) and [storage checks](../../tests/test_storage_hardening.py) in an isolated profile. |
| A spreadsheet treats a project name or note as a formula | Use the same text protection in analytics CSV as in task exports | Export a sample time report with a tag named @studio and check the label. |

## Earlier 1.5 checks

| Risk | What changed | How to check it |
| --- | --- | --- |
| Spoken times could become all-day tasks, and “two days before” could become one day | Quick Add, the terminal and Mac capture now recognize “at four PM”, spoken minutes and reminder amounts. Words outside schedule phrases keep their meaning. | Shared examples check the title, date, clock and alert in Swift and Python. The [dashboard](../../tests/test_tui_display.py) also checks that a voice draft is never saved without confirmation. |
| A delayed Undo tap could miss the confirmation or reverse the wrong edit | More keeps Undo at the top while an edit can be reversed. Both buttons check the edit captured when they appeared. | App tests try an outdated action after a second edit. Interface tests undo an import after the confirmation disappears. |
| The keyboard could cover More after adding tasks on Duo | Quick Add ends editing before closing its sheet. | Overdue planner test adds two tasks in succession, checks for a clear screen, reschedules both and undoes the change. |
| Optional terminal dictation failed to install on a Mac | The installer selects the [Universal 2 release](https://pypi.org/project/vosk/0.3.44/#files) on macOS. Terminal recording uses the operator’s local model. A missing model still allows typed entry. | [Check the install lifecycle](../../scripts/check_install.py) with Python 3.12. A test recording passed through the actual offline recognizer. It missed words, so check the draft before saving. |
| A sync refresh could redirect a terminal drag to the next task | Mouse release checks the task captured at mouse-down. A changed target cancels the gesture. | [Drag test](../../tests/test_tui_display.py) finishes the first task elsewhere during the drag, then verifies that the second task stays open. A new drag through an unchanged refresh succeeds. |
| Typing in a terminal editor could replace an entire title | Returning focus preserves the insertion point. | [Terminal tests](../../tests/test_keyboard.py) and the [installer exercise](../../scripts/check_install.py) edit, resize and undo. |
| A stale Mac action could overwrite edits made directly in Markdown | Current Mac actions check workspace, task identity, state and a revision covering the task contents. Delete also checks the title. | Mac action checks edit a task without changing its modification date. Update both the CLI and companion. Older completion clients still use the previous identity and date check. |
| A damaged widget file could consume excessive memory or mix hidden and visible data | The reader checks an open regular file and limits reads to 4 MiB. It rejects contradictory visibility, duplicate rows, invalid references and invalid timer values. | Widget checks cover malformed, oversized, linked, inconsistent and private data. |
| A corrupt Focus clock could make a good workspace unusable | Loading checks timer bounds and clears impossible values without charging time to a task. | Core checks cover clock values and recovery. |
| A navigation image could expose outdated tasks | Capture is confined to the active app root. Revision changes, backgrounding and interrupted navigation discard old frames. A separate cover hides the workspace and sheets in the app switcher. | App tests exercise the cover and stale transitions. Also inspect the app switcher on device. [Apple background guidance](https://developer.apple.com/documentation/uikit/preparing-your-ui-to-run-in-the-background) |
| Task feedback could repeat edits or interfere with later actions | A saved local change drives one sound per gesture. Temporary row copies ignore taps. Undo and changes from another device invalidate stale copies. | Check the row tests and [terminal audio failures](../../tests/test_desktop_audio.py). A controlled animation clock tests short effects under slow CI. |

## Access and recovery checks

| Capability | Expected behavior across the app and terminal |
| --- | --- |
| Offline work, capture, projects, rescheduling, reminders, Focus and task files | Free. A clean start needs no sign-in or cloud folder. Transfer files add copies with new IDs. A matching local ID alone never creates a parent relationship. |
| iCloud Drive sync | Apple apps check Plus before choosing, reviewing and writing a folder. Losing access pauses transfers. Local tasks and existing files remain available. Terminal commands can read and write the user’s files for free. |
| Boards, Week ahead and creating subtasks | Plus in both Apple app views, including editor, batch, import and deep links. Existing relationships remain readable. Finishing a recurring step and undoing changes remain possible. Free in Terminal commands, the desktop web UI and MCP. |
| Appearance | Four Essentials scenes are free. Seven more collections require Plus. A saved locked background falls back to an available scene. The three scene and sound products have independent ownership. Previews do not grant persistent playback. |
| Trial and renewal | Apple determines eligibility across the monthly and yearly products. Expiry, a revoked transaction or a plan change triggers another access check. A billing grace period needs a verified end date. |
| Profiles and purchases | The optional Apple profile and the App Store purchase account are separate. Both Terminal commands are free. The private test launcher isolates test projects. |

**Purchase privacy.** Only the Apple apps process StoreKit transactions. The Terminal commands do not require a receipt, import a billing record or grant an Apple entitlement. Tests cover local, iCloud and custom folder access without a plan.

**Local input.** Project readers check linked files, byte limits and stale writes. Calendar, timer, saved query, recurring task and transfer readers have bounded input. Local transfers reject terminal control sequences and ambiguous task links. Media copies stream into new protected files and check the source again before use. Web task access defaults to this computer. Standalone LAN mode needs an explicit opt-in and has no user authentication.

**Feature coverage.** The Mac Catalyst, iPhone, Duo and iPad builds share the SwiftUI application and task model. A cross-platform check maps 12 lists and 29 app destinations to the keyboard command set. Shell users can schedule, batch, format, transfer, plan, focus and move cards from the keyboard. Features that need native frameworks, such as StoreKit, Photos, a Music library, widgets and full-screen scenes, open in the app. Device-only features depend on the hardware and permissions. A printed link requires a device with the app installed.

## Where information moves

**Workspace and recovery.** The local vault writes atomically. On iOS the workspace and recovery files use protection until first unlock. They can remain available after relocking. Widget snapshots, the private Spotlight index and local media use complete protection. See [Apple’s protection classes](https://support.apple.com/guide/security/data-protection-classes-secb010e978a/web). Restoring a copy disconnects sync, clears the timer and leaves widget titles, Spotlight and hands-free capture off. Earlier copies and undo history can retain removed information. A local snapshot cannot restore a lost device.

**Sync and files.** Drive sync checks the selected folder, provider state, file types, original bytes and write lock. Its limits are 16 MiB per project, 64 MiB in total and 50,000 tasks. A different edit on each side can merge. Conflicting values require review. Use one device for each [Reminders pairing](https://schaafd.github.io/todo_cli/reminders.html). Confirm both the list and the project. The shared Markdown, exports and backups are readable to anyone with access to those files. Use disposable examples in shared locations. Imported tasks can reach linked services after saving.

**Voice and system surfaces.** Icon shortcuts accept four known actions. Widget links navigate. They cannot turn on recording, start a timer or save a task. Interactive actions validate the workspace and relevant revision. Widget titles and Spotlight are opt-in. Widgets can briefly retain an older display until the system refreshes them. Test **Hide task titles in alerts** separately. Voice capture requests local recognition and stops when the app leaves the foreground. Review is the default. Siri, system dictation and other clients have separate privacy settings.

**Links and media.** Opening a task does not request its links. Previewing one can disclose a URL and network address to the site. Direct media uses a temporary session without stored credentials, cookies or a URL cache. Redirects must match the original HTTPS host. Direct files are limited to 24 MiB for an image and 100 MiB for a video. System link previews and external apps have their own behavior. Portable task files filter private fields, but visible text, notes and URLs can contain sensitive material.

**Account and payment.** The optional profile checks the sign-in request state and uses a device-only Keychain entry available when unlocked. Signing out leaves local tasks in place. A profile does not gate access to tasks or grant Plus. The store checks signed transactions, plan, expiration and revocation. A seven-day offer requires both a matching free trial and [Apple eligibility](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/iseligibleforintrooffer). The price and offer are checked again before checkout. Both beta and store check each pack separately. Only a verified transaction for that product unlocks it. The beta uses Apple’s sandbox.

**Desktop tools.** The Mac bridge fixes the executable and profile at install. The terminal uses an explicit local model for its Speak action, with no automatic cloud fallback. [The MCP server](../../src/todo_cli/cli/mcp_server.py) runs over standard input and output. Prefer `todo-zen mcp --read-only` when a client does not need to edit. A connected client can still read task data. Only connect trusted clients. The optional local web interface has [browser-origin checks](../../src/todo_cli/web/privacy.py) and no user login. Keep it on loopback. Other local programs can access it. Separate optional account services have [session tests](../../tests/test_web_sessions.py).

**Build and delivery.** The native app and its release checks are maintained privately. The public terminal package and field guide have [separate checks](../../.github/workflows/README.md). Publishing a guide update does not distribute a native build.

## Evidence and remaining checks

| Area | Evidence from this review |
| --- | --- |
| Access and billing | Local StoreKit tests covered both plans, a shared introductory offer, expiration, restoration, single-pack ownership and withdrawal of access. Negative tests blocked reparenting and cloud writes after access ended. |
| Terminal and desktop | The public package passed over 1,500 tests in isolated profiles. Install, update, completion, terminal resizing and removal preserved test data. Public and private shared files were compared by content. |
| Swift and task files | The model suite and simulated merges exercised 6,500 merges and 500 repeated sync cycles. Device tests check the iPhone, Duo and iPad layouts. The Mac build also inspects app, widget and entitlement configuration. |
| Dependencies and delivery | The locked audit reported no known advisories or adverse statuses among 131 packages. The release pipeline tests unsigned archives and purchase settings before any owner-approved upload. |
| Browser and guide | The guide checks 98 examples, seven sample files, internal links and the offline edition. Browser checks covered keyboard practice at four widths. A scan of 28 pages in light and dark views found no remaining automated accessibility violations. |

Automated checks cannot establish physical-device behavior, a live Apple purchase, receipt renewal across computers or an uninterrupted iCloud connection. Repeat the upgrade, restore and disconnection tests with a private practice workspace before a public launch.

Use the [terminal development guide](../../WARP.md) for public checks. Private testers can [check the app on their devices](TestFlight.md). Repeat the tests on a fresh install and an upgrade. Include sync in both directions, undo, voice cancellation, widget privacy, a purchase and a restore before relying on a new build. [How to report a problem](Support.md).
