# Security and reliability review

Task Zen 1.5 · December 22, 2026 · [Tester checklist](TestFlight.md) · [Privacy](Privacy.md)

This dated review covers the 1.5 beta app, widgets, shared file format, Mac companion, CLI, TUI, local integrations and delivery workflow. It combines source review, regression tests and local builds using disposable workspaces. It does not certify every device or external provider. Keep the private beta separate from a decision to release publicly.

## Changes prompted by the review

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

## Where information moves

**Workspace and recovery.** The local vault writes atomically. On iOS the workspace and recovery files use protection until first unlock. They can remain available after relocking. Widget snapshots, the private Spotlight index and local media use complete protection. See [Apple’s protection classes](https://support.apple.com/guide/security/data-protection-classes-secb010e978a/web). Restoring a copy disconnects sync, clears the timer and leaves widget titles, Spotlight and hands-free capture off. Earlier copies and undo history can retain removed information. A local snapshot cannot restore a lost device.

**Sync and files.** Drive sync checks the selected folder, provider state, file types, original bytes and write lock. Its limits are 16 MiB per project, 64 MiB in total and 50,000 tasks. A different edit on each side can merge. Conflicting values require review. Use one device for each [Reminders pairing](https://schaafd.github.io/todo_cli/reminders.html). Confirm both the list and the project. The shared Markdown, exports and backups are readable to anyone with access to those files. Use disposable examples in shared locations. Imported tasks can reach linked services after saving.

**Voice and system surfaces.** Icon shortcuts accept four known actions. Widget links navigate. They cannot turn on recording, start a timer or save a task. Interactive actions validate the workspace and relevant revision. Widget titles and Spotlight are opt-in. Widgets can briefly retain an older display until the system refreshes them. Test **Hide task titles in alerts** separately. Voice capture requests local recognition and stops when the app leaves the foreground. Review is the default. Siri, system dictation and other clients have separate privacy settings.

**Links and media.** Opening a task does not request its links. Previewing one can disclose a URL and network address to the site. Direct media uses a temporary session without stored credentials, cookies or a URL cache. Redirects must match the original HTTPS host. Direct files are limited to 24 MiB for an image and 100 MiB for a video. System link previews and external apps have their own behavior. Portable task files filter private fields, but visible text, notes and URLs can contain sensitive material.

**Account and payment.** The optional profile checks the sign-in request state and uses a device-only Keychain entry available when unlocked. Signing out leaves local tasks in place. A profile does not gate access to tasks or grant Plus. The store checks signed transactions, plan, expiration and revocation. A seven-day offer requires both a matching free trial and [Apple eligibility](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/iseligibleforintrooffer). The price and offer are checked again before checkout. The internal beta unlocks the three test packs. The store channel requires purchases.

**Desktop tools.** The Mac bridge fixes the executable and profile at install. The terminal uses an explicit local model for its Speak action, with no automatic cloud fallback. [The MCP server](../../src/todo_cli/cli/mcp_server.py) runs over standard input and output. Prefer `todo-zen mcp --read-only` when a client does not need to edit. A connected client can still read task data. Only connect trusted clients. The optional local web interface has [browser-origin checks](../../src/todo_cli/web/privacy.py) and no user login. Keep it on loopback. Other local programs can access it. Separate optional account services have [session tests](../../tests/test_web_sessions.py).

**Build and delivery.** The native app and its release checks are maintained privately. The public terminal package and field guide have [separate checks](../../.github/workflows/README.md). Publishing a guide update does not distribute a native build.

## Evidence and remaining checks

| Check on the reviewed source | Result |
| --- | --- |
| Python on macOS with isolated profiles | 1,317 passed, none skipped. Separate display and audio tests also passed. |
| Swift models and interchange | 2,144 checks passed. The stress run covered 6,500 simulated merges and 500 repeated sync cycles without duplicates or redundant writes. |
| Graphics and navigation | 510 Metal frames checked across portrait, wide and off-center transitions. |
| Desktop lifecycle | Install, update, terminal resizing, undo and removal preserved test data. Checked the built wheel against 211 source files. All four Mac App Intents passed the isolated action checks. |
| Dependencies and delivery | The locked dependency audit reported no known advisories or adverse project statuses in 131 packages. All 42 release-tool tests passed without production credentials. |
| Browser client and guide | Four client tests passed. Guide checks covered 98 examples, seven import samples, 165 search destinations and both online and offline links. Chrome and WebKit checks spanned widths from 320 to 1,440 pixels, keyboard navigation, zoom, reduced motion and local audio. |

Use the [terminal development guide](../../WARP.md) for public checks. Private testers can [check the app on their devices](TestFlight.md). Repeat the tests on a fresh install and an upgrade. Include sync in both directions, undo, voice cancellation, widget privacy, a purchase and a restore before relying on a new build. [How to report a problem](Support.md).
