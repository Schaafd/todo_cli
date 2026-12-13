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
        enter(app, "add Measure a print", inField: "command-input")
        tap(app, "run-command")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        tap(app, "mode")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        tap(app, "find")
        enter(app, "print", inField: "search-input")
        tap(app, "apply-search")
        XCTAssertTrue(app.buttons["task-10"].waitForExistence(timeout: 6))
        XCTAssertFalse(app.buttons["task-7"].exists)
    }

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
