import XCTest

final class FlowTests: XCTestCase {
    @MainActor private func tap(_ app: XCUIApplication, _ id: String, file: StaticString = #filePath, line: UInt = #line) {
        let button = app.buttons[id].firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: 8), "Can't find \(id)", file: file, line: line)
        button.tap()
    }

    @MainActor private func enter(_ app: XCUIApplication, _ text: String, inField id: String,
                                 file: StaticString = #filePath, line: UInt = #line) {
        let field = app.textFields[id].firstMatch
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
    func testDragToAnOffscreenBoardColumnAndReturnToList() {
        continueAfterFailure = false
        let app = XCUIApplication()
        defer { app.terminate() }
        app.launchArguments = ["--zen-sample", "--zen-board", "-AppleLanguages", "(en)"]
        app.launch()
        let card = app.buttons["task-1"].firstMatch
        let blocked = app.buttons["column-blocked"].firstMatch
        XCTAssertTrue(card.waitForExistence(timeout: 8))
        XCTAssertTrue(blocked.isHittable)
        card.press(forDuration: 0.85, thenDragTo: blocked)
        let moved = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", "2 tasks"), object: blocked)
        XCTAssertEqual(XCTWaiter.wait(for: [moved], timeout: 8), .completed)
        tap(app, "board")
        XCTAssertTrue(app.buttons["task-1"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.buttons["task-1"].label.localizedCaseInsensitiveContains("Blocked"))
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
        tap(app, "close-plus")
        XCTAssertTrue(app.textFields["capture"].waitForExistence(timeout: 6))
        XCTAssertEqual(app.textFields["capture"].value as? String, note)
        tap(app, "capture-Multiple")
        tap(app, "save-quick")
        XCTAssertTrue(app.staticTexts["Task 1"].waitForExistence(timeout: 6))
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
        // A busy hosted simulator can take over 50 seconds to switch displays
        // and confirm the angle. Continue as soon as the host verifies it.
        let clock = ContinuousClock()
        let deadline = clock.now.advanced(by: .seconds(120))
        while !files.fileExists(atPath: response.path) {
            guard clock.now < deadline else {
                XCTFail("No response from the Duo simulator for \(request) after 120 seconds")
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
        XCTAssertTrue(app.buttons["wide-edit-2"].waitForExistence(timeout: 8))
        try await attachOpenDisplay("Terminal", app: app)
        tap(app, "wide-edit-2")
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
