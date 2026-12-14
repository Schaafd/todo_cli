import XCTest

final class FlowTests: XCTestCase {
    /// Only these isolated UI tests export screenshots of the composer and
    /// locked sample. A device build contains no sample or test attachments.
    @MainActor private func capture(_ name: String, in app: XCUIApplication) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "TaskZen-" + name
        shot.lifetime = .keepAlways
        add(shot)
    }

    @MainActor private func tap(_ app: XCUIApplication, _ id: String, file: StaticString = #filePath, line: UInt = #line) {
        // These controls have unique identifiers or labels. On Duo the
        // firstMatch traversal can stall inside XCTest's snapshot service
        // even after the indexed lookup has already found the same button.
        let button = app.buttons[id]
        XCTAssertTrue(button.waitForExistence(timeout: 8), "Can't find \(id)", file: file, line: line)
        button.tap()
    }

    @MainActor private func enter(_ app: XCUIApplication, _ text: String, inField id: String,
                                 file: StaticString = #filePath, line: UInt = #line) {
        let field = app.textFields[id]
        XCTAssertTrue(field.waitForExistence(timeout: 8), "Can't find \(id)", file: file, line: line)
        field.tap()
        field.typeText(text)
    }

    @MainActor
    func testCreateEditCompleteUndoAndRelaunch() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-blank", "--zen-reset"]
        app.launch()
        tap(app, "quick")
        enter(app, "Read #studio due today", inField: "capture")
        tap(app, "save-quick")
        tap(app, "task-1")
        enter(app, " slowly", inField: "edit-title")
        tap(app, "save-task")
        tap(app, "toggle-1")
        tap(app, "undo")
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 6))
        app.terminate()
        app.launchArguments = ["--zen-blank"]
        app.launch()
        let saved = app.buttons["task-1"]
        XCTAssertTrue(saved.waitForExistence(timeout: 8))
        XCTAssertTrue(saved.label.localizedCaseInsensitiveContains("slowly"), saved.label)
        XCTAssertFalse(app.buttons["task-2"].exists)
    }

    @MainActor
    func testPreviewDuplicateBeforeImportingAndUndo() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "more")
        tap(app, "Import & export")
        XCTAssertTrue(app.navigationBars["Import & export"].waitForExistence(timeout: 8))
        capture("Export", in: app)
        tap(app, "Import")
        tap(app, "import-example")
        let add = app.buttons["confirm-import"]
        XCTAssertTrue(add.waitForExistence(timeout: 8))
        XCTAssertEqual(add.label, "Import 1 task")
        capture("Import", in: app)
        add.tap()
        tap(app, "Add tasks")
        let imported = app.buttons["task-10"]
        XCTAssertTrue(imported.waitForExistence(timeout: 8))
        XCTAssertTrue(imported.label.contains("Walk by the lake"))
        // Review can take longer than the temporary confirmation. Exercise
        // the persistent Undo action after the message has gone away.
        // The create/edit flow above covers the quick action on the message.
        let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"),
                                                  object: app.buttons["undo"])
        wait(for: [dismissed], timeout: 15)
        tap(app, "more")
        tap(app, "Undo")
        let undone = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: imported)
        wait(for: [undone], timeout: 8)
        XCTAssertTrue(app.buttons["task-2"].exists)
    }

    @MainActor
    func testTodayCanKeepAndReopenACompletion() async throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "toggle-1")
        let row = app.buttons["toggle-1"]
        let hidden = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: row)
        await fulfillment(of: [hidden], timeout: 8)
        tap(app, "Sort, filter and select tasks")
        let keep = app.descendants(matching: .any).matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "keep-completed-today", "Keep completed in Today"
        )).firstMatch
        XCTAssertTrue(keep.waitForExistence(timeout: 8))
        keep.tap()
        XCTAssertTrue(row.waitForExistence(timeout: 8))
        XCTAssertEqual(row.value as? String, "Completed")
        capture("CompletedToday", in: app)
        row.tap()
        XCTAssertEqual(row.value as? String, "Pending")
        tap(app, "mode")
        let terminal = app.buttons["toggle-1"]
        XCTAssertTrue(terminal.waitForExistence(timeout: 8))
        terminal.tap()
        try await Task.sleep(for: .milliseconds(1_600))
        XCTAssertTrue(terminal.exists)
        XCTAssertEqual(terminal.value as? String, "Completed")
    }

    @MainActor
    func testDragToAnOffscreenBoardColumnAndReturnToList() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-board", "-AppleLanguages", "(en)"]
        app.launch()
        let card = app.buttons["task-1"]
        let blocked = app.buttons["column-blocked"]
        XCTAssertTrue(card.waitForExistence(timeout: 8))
        XCTAssertTrue(blocked.isHittable)
        let before = blocked.value as? String ?? "unknown"
        // On a compact display this is a very short trip. Let the drag
        // lift and the target highlight before the finger releases.
        card.press(forDuration: 1.0, thenDragTo: blocked, withVelocity: .slow, thenHoldForDuration: 0.75)
        let moved = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", "2 tasks"), object: blocked)
        if XCTWaiter.wait(for: [moved], timeout: 8) != .completed {
            let shot = XCTAttachment(screenshot: app.screenshot())
            shot.name = "Board after dragging to Blocked"
            shot.lifetime = .keepAlways
            add(shot)
            let after = blocked.value as? String ?? "unknown"
            XCTFail("Blocked changed from \(before) to \(after), expected 2 tasks. \(app.debugDescription)")
            return
        }
        tap(app, "board")
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.buttons["task-1"].label.localizedCaseInsensitiveContains("Blocked"))
    }

    @MainActor
    func testBoardReorderAndTapToEdit() async throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-board", "-AppleLanguages", "(en)"]
        app.launch()
        let first = app.buttons["task-1"]
        let third = app.buttons["task-3"]
        XCTAssertTrue(third.waitForExistence(timeout: 8))
        XCTAssertTrue(third.isHittable && first.isHittable)
        XCTAssertGreaterThan(third.frame.midY, first.frame.midY)
        let source = third.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        let before = first.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.18))
        source.press(forDuration: 0.7, thenDragTo: before, withVelocity: .slow, thenHoldForDuration: 0.4)
        let end = ContinuousClock.now.advanced(by: .seconds(8))
        repeat {
            if third.exists && first.exists && third.frame.midY < first.frame.midY { break }
            try await Task.sleep(for: .milliseconds(200))
        } while ContinuousClock.now < end
        XCTAssertLessThan(third.frame.midY, first.frame.midY)
        XCTAssertFalse(app.textFields["edit-title"].exists)
        third.tap()
        let title = app.textFields["edit-title"]
        XCTAssertTrue(title.waitForExistence(timeout: 8))
        XCTAssertEqual(title.value as? String, "Take the long way home")
    }

    @MainActor
    func testManualListDragChangesOrder() async throws {
        try await checkManualListDrag(terminal: false)
    }

    @MainActor
    func testTerminalGripChangesOrder() async throws {
        try await checkManualListDrag(terminal: true)
    }

    @MainActor
    private func checkManualListDrag(terminal: Bool) async throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-manual", "--zen-free", "-AppleLanguages", "(en)"]
        if terminal { app.launchArguments.insert("--zen-terminal", at: 1) }
        app.launch()
        let grip = app.buttons["reorder-3"]
        let first = app.buttons["task-1"]
        let second = app.buttons["task-2"]
        let third = app.buttons["task-3"]
        XCTAssertTrue(grip.waitForExistence(timeout: 8))
        XCTAssertTrue(grip.isHittable && first.isHittable)
        XCTAssertGreaterThan(third.frame.midY, second.frame.midY)
        grip.press(forDuration: 1.0, thenDragTo: first, withVelocity: .slow, thenHoldForDuration: 0.75)
        // Either half of the first row puts the third row above the second.
        let end = ContinuousClock.now.advanced(by: .seconds(8))
        repeat {
            if third.exists && second.exists && third.frame.midY < second.frame.midY {
                grip.tap()
                let down = app.buttons["Move down"].firstMatch
                XCTAssertTrue(down.waitForExistence(timeout: 8))
                down.tap()
                XCTAssertGreaterThan(third.frame.midY, first.frame.midY)
                return
            }
            try await Task.sleep(for: .milliseconds(200))
        } while ContinuousClock.now < end
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "List after dragging row three onto row one"
        shot.lifetime = .keepAlways
        add(shot)
        XCTFail("Manual order did not change. \(app.debugDescription)")
    }

    @MainActor
    func testNaturalTimeAndEarlierReminderPersist() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-blank", "--zen-reset", "-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()
        tap(app, "quick")
        enter(app, "Pay all my bills tomorrow at 4 pm", inField: "capture")
        let reminder = app.buttons["reminder-offset"].firstMatch
        XCTAssertTrue(reminder.waitForExistence(timeout: 8))
        XCTAssertTrue([reminder.label, reminder.value as? String ?? ""].joined().contains("On time"))
        reminder.tap()
        tap(app, "30 minutes before")
        XCTAssertTrue(reminder.waitForExistence(timeout: 6))
        capture("Reminder", in: app)
        tap(app, "save-quick")
        let task = app.buttons["task-1"]
        XCTAssertTrue(task.waitForExistence(timeout: 8))
        app.terminate()
        app.launchArguments = ["--zen-blank", "-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()
        XCTAssertTrue(task.waitForExistence(timeout: 8))
        for expected in ["Pay all my bills", "Tomorrow", "4:00", "30 minutes before"] {
            XCTAssertTrue(task.label.localizedCaseInsensitiveContains(expected), task.label)
        }
    }

    @MainActor
    func testFreeBatchAndUpgradePreserveTheDraft() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-blank", "--zen-reset", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "quick")
        let note = "Buy stamps tomorrow at 4 pm then call Kai"
        enter(app, note, inField: "capture")
        tap(app, "capture-Subtasks")
        for (id, cost) in [("plus-month", "4.99"), ("plus-year", "49.99")] {
            let plan = app.buttons[id].firstMatch
            XCTAssertTrue(plan.waitForExistence(timeout: 8))
            XCTAssertTrue(plan.label.contains(cost), plan.label)
            XCTAssertFalse(plan.isEnabled, "A sample must never start a charge")
        }
        XCTAssertFalse(app.buttons["subscribe"].exists)
        capture("Plus", in: app)
        tap(app, "close-plus")
        XCTAssertTrue(app.textFields["capture"].waitForExistence(timeout: 6))
        XCTAssertEqual(app.textFields["capture"].value as? String, note)
        tap(app, "capture-Multiple")
        tap(app, "save-quick")
        XCTAssertTrue(app.staticTexts["Task 1"].waitForExistence(timeout: 6))
        capture("Batch", in: app)
        tap(app, "save-quick")
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.buttons["task-2"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.buttons["task-1"].label.localizedCaseInsensitiveContains("Buy stamps"))
        XCTAssertTrue(app.buttons["task-2"].label.localizedCaseInsensitiveContains("call Kai"))
        XCTAssertFalse(app.buttons["task-3"].exists)
    }

    @MainActor
    func testKeyboardSubtaskShortcutSavesWithParent() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "task-1")
        let title = app.textFields["edit-title"]
        XCTAssertTrue(title.waitForExistence(timeout: 8))
        title.tap()
        tap(app, "focus-child")
        let child = app.textFields["new-child"]
        XCTAssertTrue(child.waitForExistence(timeout: 8))
        child.typeText("Check margins")
        XCTAssertEqual(child.value as? String, "Check margins")
        tap(app, "save-task")
        let saved = app.buttons["task-1"]
        XCTAssertTrue(saved.waitForExistence(timeout: 8))
        XCTAssertTrue(saved.label.contains("0/1 subtask"), saved.label)
    }

    @MainActor
    func testVisitProjectAndExecuteCommand() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "portals")
        tap(app, "Projects")
        tap(app, "project-studio")
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 6))
        XCTAssertFalse(app.buttons["task-2"].exists)
        tap(app, "mode")
        tap(app, "prompt")
        enter(app, "add Measure a print --priority high", inField: "command-input")
        tap(app, "run-command")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        let label = app.buttons["task-10"].label
        XCTAssertTrue(label.localizedCaseInsensitiveContains("High"), label)
        XCTAssertFalse(label.contains("priority"), label)
        tap(app, "mode")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        tap(app, "find")
        enter(app, "print", inField: "search-input")
        tap(app, "apply-search")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        XCTAssertFalse(app.buttons["task-7"].exists)
    }

    #if targetEnvironment(simulator) && (TASKZEN_DUO_CI || TASKZEN_DUO_SDK)
    #if TASKZEN_DUO_CI
    /// Xcode 27.1 has the Duo runtime but no XCUIHinge. Signal the host
    /// through this disposable test runner's Documents directory, never the app.
    private func requestDuo(_ request: String) async throws -> URL {
        let files = FileManager.default
        let docs = try files.url(for: .documentDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
        let marker = docs.appendingPathComponent("zen-pose-\(request)")
        let response = marker.appendingPathExtension("done")
        try Data().write(to: marker, options: .atomic)
        // A busy host can spend three minutes spawning the verification
        // tool. Continue as soon as the host confirms the active panel.
        let clock = ContinuousClock()
        let deadline = clock.now.advanced(by: .seconds(225))
        while !files.fileExists(atPath: response.path) {
            guard clock.now < deadline else {
                XCTFail("No response from the Duo simulator for \(request) after 225 seconds")
                throw CocoaError(.fileReadUnknown)
            }
            try await Task.sleep(for: .milliseconds(250))
        }
        return marker
    }

    private func moveDuo(_ degrees: Int) async throws {
        _ = try await requestDuo(String(degrees))
    }
    #endif

    @MainActor
    private func attachOpenDisplay(_ name: String, app: XCUIApplication) async throws {
        #if TASKZEN_DUO_CI
        // app.screenshot() on 27.1 reads the inactive outer display.
        let marker = try await requestDuo(name)
        let pixels = try Data(contentsOf: marker.appendingPathExtension("png"))
        let shot = XCTAttachment(data: pixels, uniformTypeIdentifier: "public.png")
        #else
        let shot = XCTAttachment(screenshot: app.screenshot())
        #endif
        shot.name = "Duo-Open-\(name)"
        shot.lifetime = .keepAlways
        add(shot)
    }

    @MainActor
    func testDuoCarriesSelectionAndDraftAcrossDisplays() async throws {
        continueAfterFailure = false
        executionTimeAllowance = 600
        #if !TASKZEN_DUO_CI
        guard #available(iOS 27.3, *), let hinge = XCUIDevice.shared.hinge else {
            throw XCTSkip("Requires an iPhone Duo simulator")
        }
        let angle = hinge.angle
        defer { hinge.angle = angle }
        hinge.angle = 0
        func moveDuo(_ degrees: Int) async throws { hinge.angle = .pi * CGFloat(degrees) / 180 }
        #endif
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "-AppleLanguages", "(en)"]
        app.launch()
        XCTAssertTrue(app.buttons["mode"].waitForExistence(timeout: 12))
        let closed = app.frame.width
        XCTAssertFalse(app.buttons["wide-details-1"].exists)
        try await moveDuo(180)
        let open = app.buttons["wide-details-1"].waitForExistence(timeout: 15)
        XCTAssertGreaterThan(app.frame.width, closed)
        XCTAssertTrue(open, "The task detail pane should be visible at \(app.frame)")
        try await attachOpenDisplay("Calm", app: app)
        tap(app, "task-2")
        XCTAssertTrue(app.buttons["wide-details-2"].waitForExistence(timeout: 8))
        tap(app, "mode")
        let edit = app.buttons["wide-edit-2"].firstMatch
        XCTAssertTrue(edit.waitForExistence(timeout: 8))
        try await attachOpenDisplay("Terminal", app: app)
        // The button was just resolved on the inner display. A second
        // predicate wait can stall XCTest after the display capture.
        edit.tap()
        enter(app, " by the lake", inField: "edit-title")
        try await moveDuo(90)
        try await Task.sleep(for: .seconds(1))
        XCTAssertTrue(app.textFields["edit-title"].waitForExistence(timeout: 8))
        try await moveDuo(0)
        for _ in 0..<60 {
            if app.frame.width <= closed + 1 { break }
            try await Task.sleep(for: .milliseconds(250))
        }
        XCTAssertEqual(app.frame.width, closed, accuracy: 1)
        XCTAssertTrue(app.textFields["edit-title"].waitForExistence(timeout: 8))
        tap(app, "save-task")
        let edited = app.buttons["task-2"]
        XCTAssertTrue(edited.waitForExistence(timeout: 10))
        XCTAssertTrue(edited.label.localizedCaseInsensitiveContains("by the lake"), edited.label)
        XCTAssertTrue(edited.isSelected)
        XCTAssertFalse(app.buttons["wide-edit-2"].exists)
    }
    #endif

    @MainActor
    func testFocusPresetAndPausedSessionSurviveModeSwitch() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "focus")
        let dial = app.buttons["focus-dial"]
        XCTAssertTrue(dial.waitForExistence(timeout: 8))
        XCTAssertTrue(dial.isHittable)
        XCTAssertEqual(dial.label, "Start focus timer")
        XCTAssertTrue((dial.value as? String)?.contains("25") == true)
        capture("Focus", in: app)
        dial.tap()
        XCTAssertTrue(app.buttons["Pause"].waitForExistence(timeout: 6))
        XCTAssertEqual(dial.label, "Pause focus timer")
        dial.tap()
        XCTAssertTrue(app.buttons["Resume"].waitForExistence(timeout: 6))
        XCTAssertEqual(dial.label, "Resume focus timer")
        dial.tap()
        XCTAssertTrue(app.buttons["Pause"].waitForExistence(timeout: 6))
        tap(app, "End session")
        tap(app, "Discard time")
        let duration = app.descendants(matching: .any)["focus-duration"].firstMatch
        XCTAssertTrue(duration.waitForExistence(timeout: 8))
        duration.tap()
        let preset = app.buttons.matching(NSPredicate(format: "identifier == %@ OR label == %@",
                                                      "focus-preset-5", "5 minutes")).firstMatch
        XCTAssertTrue(preset.waitForExistence(timeout: 8))
        preset.tap()
        let selected = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", "5 minutes"),
                                                 object: duration)
        wait(for: [selected], timeout: 8)
        if !app.buttons["start-focus"].isHittable { app.swipeUp() }
        tap(app, "start-focus")
        XCTAssertTrue(app.staticTexts["Send the cover proofs"].waitForExistence(timeout: 6))
        tap(app, "Pause")
        tap(app, "Done")
        tap(app, "mode")
        XCTAssertTrue(app.buttons["prompt"].waitForExistence(timeout: 8))
        tap(app, "mode")
        XCTAssertTrue(app.buttons["focus"].waitForExistence(timeout: 8))
        XCTAssertEqual(app.buttons["focus"].value as? String, "Paused")
        tap(app, "focus")
        tap(app, "Resume")
        tap(app, "End session")
        tap(app, "Discard time")
        XCTAssertTrue(app.buttons["start-focus"].waitForExistence(timeout: 8))
    }

    @MainActor
    func testOnlyChosenSongsAppearInFocusAndSoundscapes() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "focus")
        tap(app, "my-songs")
        let choose = app.buttons["choose-songs"]
        XCTAssertTrue(choose.waitForExistence(timeout: 8))
        let picks = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "pick-library-"))
        XCTAssertEqual(picks.count, 0)
        choose.tap()
        XCTAssertTrue(app.buttons["pick-library-11"].waitForExistence(timeout: 6))
        XCTAssertEqual(picks.count, 2)
        choose.tap()
        XCTAssertEqual(picks.count, 2)
        tap(app, "add-song-link")
        enter(app, "Evening", inField: "song-name")
        enter(app, "https://open.spotify.com/track/abcdefghijklmnopqrstuv", inField: "song-link")
        tap(app, "save-song")
        let saved = app.buttons["pick-spotify-abcdefghijklmnopqrstuv"]
        XCTAssertTrue(saved.waitForExistence(timeout: 8))
        XCTAssertTrue(saved.label.contains("Spotify"))
        capture("MySongs", in: app)
        // On the Duo cover display UIKit places Back in the side rail,
        // outside the navigation bar. Find the system control in either layout.
        let bar = app.navigationBars["My songs"]
        XCTAssertTrue(bar.waitForExistence(timeout: 8))
        let systemBack = app.buttons["BackButton"]
        let back = systemBack.exists ? systemBack : bar.buttons.firstMatch
        XCTAssertTrue(back.waitForExistence(timeout: 8))
        back.tap()
        XCTAssertTrue(app.navigationBars["Focus"].waitForExistence(timeout: 8))
        tap(app, "soundscape-link")
        tap(app, "my-songs")
        XCTAssertTrue(saved.waitForExistence(timeout: 8))
        XCTAssertEqual(picks.count, 2)
        tap(app, "options-library-11")
        tap(app, "Remove from My songs")
        let removed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"),
                                               object: app.buttons["pick-library-11"])
        wait(for: [removed], timeout: 8)
        XCTAssertTrue(app.buttons["pick-library-12"].exists)
        XCTAssertTrue(saved.exists)
    }

    @MainActor
    func testOfflineMixerAndSoloPlaybackOnFreePlan() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "more")
        tap(app, "Soundscapes")
        tap(app, "track-Rain")
        XCTAssertTrue(app.buttons["remove-music"].waitForExistence(timeout: 8))
        tap(app, "remove-music")
        XCTAssertTrue(app.sliders["Nature volume"].waitForExistence(timeout: 6))
        XCTAssertFalse(app.sliders["Music volume"].exists)
        tap(app, "Classical")
        tap(app, "track-Satie")
        XCTAssertTrue(app.sliders["Music volume"].waitForExistence(timeout: 6))
        let pause = app.buttons["play-mix"]
        let audible = NSPredicate(format: "label CONTAINS[c] %@", "Pause mix")
        let ready = expectation(for: audible, evaluatedWith: pause)
        wait(for: [ready], timeout: 8)
        capture("Soundscapes", in: app)
        pause.tap()
    }

    @MainActor
    func testPreviewAndReplayPortalOnTheFreePlan() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "--zen-ripple", "-AppleLanguages", "(en)"]
        app.launch()
        tap(app, "more")
        tap(app, "Settings")
        tap(app, "preview-portal")
        XCTAssertTrue(app.staticTexts["Tidal ripple"].firstMatch.waitForExistence(timeout: 8))
        tap(app, "After motion")
        XCTAssertTrue(app.buttons["After motion"].isSelected)
        tap(app, "replay-portal")
        tap(app, "With motion")
        XCTAssertTrue(app.buttons["With motion"].isSelected)
        tap(app, "close-portal-preview")
        XCTAssertTrue(app.buttons["preview-portal"].firstMatch.waitForExistence(timeout: 8))
        XCTAssertFalse(app.buttons["replay-portal"].exists)
    }

    @MainActor
    func testAccountIsOptionalAndIsolatedInSample() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-free", "-AppleLanguages", "(en)"]
        app.launch()
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 8))
        tap(app, "more")
        tap(app, "Settings")
        let account = app.buttons["account-settings"]
        XCTAssertTrue(app.buttons["soundscape-link"].waitForExistence(timeout: 8))
        if !account.isHittable { app.swipeUp() }
        tap(app, "account-settings")
        XCTAssertTrue(app.navigationBars["Account"].waitForExistence(timeout: 6))
        XCTAssertTrue(app.descendants(matching: .any)["sample-account"].firstMatch.waitForExistence(timeout: 6))
    }

    @MainActor
    func testLargeTextCanReachBothModes() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXL"]
        app.launch()
        XCTAssertTrue(app.buttons["quick"].waitForExistence(timeout: 12))
        XCTAssertTrue(app.buttons["quick"].isHittable)
        tap(app, "mode")
        XCTAssertTrue(app.buttons["terminal-view-2"].waitForExistence(timeout: 8))
        tap(app, "mode")
        XCTAssertTrue(app.buttons["portals"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.buttons["portals"].isHittable)
    }
}
