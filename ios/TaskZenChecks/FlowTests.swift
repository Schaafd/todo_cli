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
    func testVisitProjectAndExecuteCommand() {
        continueAfterFailure = false
        let app = XCUIApplication()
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

    #if targetEnvironment(simulator) && TASKZEN_DUO_SIMULATOR
    /// Changing the simulated hinge switches active displays. Check visible
    /// controls as well as the angle, and restore the pose for other tests.
    @available(iOS 27.1, *)
    @MainActor
    func testDuoCarriesSelectionAndDraftAcrossDisplays() async throws {
        guard let hinge = XCUIDevice.shared.hinge else { throw XCTSkip("Requires an iPhone Duo simulator") }
        continueAfterFailure = false
        let angle = hinge.angle
        defer { hinge.angle = angle }
        hinge.angle = 0
        let app = XCUIApplication()
        app.launchArguments = ["--zen-sample", "-AppleLanguages", "(en)"]
        app.launch()
        XCTAssertTrue(app.buttons["mode"].waitForExistence(timeout: 12))
        let closed = app.frame.width
        XCTAssertFalse(app.buttons["wide-details-1"].exists)
        hinge.angle = .pi
        let open = app.buttons["wide-details-1"].waitForExistence(timeout: 15)
        let calm = XCTAttachment(screenshot: app.screenshot())
        calm.name = "Duo-Open-Calm"
        calm.lifetime = .keepAlways
        add(calm)
        XCTAssertGreaterThan(app.frame.width, closed)
        XCTAssertTrue(open, "The task detail pane should be visible at \(app.frame)")
        tap(app, "task-2")
        XCTAssertTrue(app.buttons["wide-details-2"].waitForExistence(timeout: 8))
        tap(app, "mode")
        XCTAssertTrue(app.buttons["wide-edit-2"].waitForExistence(timeout: 8))
        let terminal = XCTAttachment(screenshot: app.screenshot())
        terminal.name = "Duo-Open-Terminal"
        terminal.lifetime = .keepAlways
        add(terminal)
        tap(app, "wide-edit-2")
        enter(app, " by the lake", inField: "edit-title")
        hinge.angle = .pi / 2
        try await Task.sleep(for: .seconds(1))
        XCTAssertTrue(app.textFields["edit-title"].waitForExistence(timeout: 8))
        hinge.angle = 0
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
    func testLargeTextCanReachBothModes() {
        continueAfterFailure = false
        let app = XCUIApplication()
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
