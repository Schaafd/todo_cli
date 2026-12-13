// Compiled only by check_install.py against a disposable companion and CLI.
import AppIntents
import AppKit
import SwiftUI

@main
enum CheckShortcuts {
    @MainActor static func main() async {
        do { try await check() }
        catch {
            FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }

    @MainActor private static func check() async throws {
        let root = ProcessInfo.processInfo.environment["TASK_ZEN_FIXTURE"] ?? ""
        guard !root.isEmpty, Settings.shared, Settings.folder == root + "/home/Shared Space",
              Settings.info["TaskZenBinary"] as? String == root + "/bin/todo-zen",
              Bundle.main.bundleIdentifier?.hasSuffix(".smoke") == true,
              !Settings.enabled, !Settings.pending else { throw SearchFailure("Expected the disposable test app.") }
        guard let catalog = Bundle.main.url(forResource: "Metadata", withExtension: "appintents"),
              let data = try JSONSerialization.jsonObject(
                with: Data(contentsOf: catalog.appendingPathComponent("extract.actionsdata"))
              ) as? [String: Any],
              let actions = data["actions"] as? [String: [String: Any]],
              MacShortcuts.appShortcuts.count == 4, actions.count == 4 else {
            throw SearchFailure("Missing the Mac shortcut catalog.")
        }
        for type in [MacAddTask.self, MacFindTasks.self, MacOpenTask.self, MacCompleteTask.self] as [Any.Type] {
            guard actions[String(describing: type)]?["fullyQualifiedTypeName"] as? String == String(reflecting: type)
            else { throw SearchFailure("The App Intents module differs from the installed catalog.") }
        }

        NSApplication.shared.setActivationPolicy(.prohibited)
        let model = SearchModel.shared
        let window = NSWindow(contentRect: .init(x: -5000, y: 0, width: 440, height: 375),
                              styleMask: [.titled, .resizable], backing: .buffered, defer: false)
        window.contentView = NSHostingView(rootView: SearchWindow(model: model))
        window.orderBack(nil)
        defer { window.orderOut(nil) }
        let original = try await model.runShortcut(Request(action: "list")).tasks
        guard original.count == 1 else { throw SearchFailure("Unexpected fixture.") }

        let board = NSPasteboard.withUniqueName()
        defer { board.releaseGlobally() }
        board.setString("Keep this\ndraft", forType: .string)
        var problem: NSString?
        ServiceProvider().capture(board, userData: nil, error: &problem)
        let add = MacAddTask()
        add.text = "Visit the library tomorrow at 4 pm #study"
        do {
            _ = try await add.perform()
            throw SearchFailure("An active draft must take priority.")
        } catch let error as SearchFailure {
            guard error.errorDescription?.contains("Finish") == true, problem == nil,
                  model.capturing, model.draft == "Keep this draft" else { throw error }
        }
        model.startSearch()
        _ = try await add.perform()
        guard let row = model.rows.first(where: { $0.id == model.selection }),
              row.title == "Visit the library", row.project == "study", row.time == "16:00",
              row.due != nil, model.rows.count == 2 else { throw SearchFailure("Incorrect shortcut capture.") }
        let find = MacFindTasks()
        find.query = "library"
        _ = try await find.perform()
        let query = MacTaskQuery()
        let matches = try await query.entities(matching: find.query)
        guard model.filtered == [row], matches.count == 1, matches[0].id == row.id,
              try await query.entities(for: [row.id]).first?.id == row.id else {
            throw SearchFailure("Unable to resolve the task.")
        }
        let open = MacOpenTask()
        open.target = matches[0]
        _ = try await open.perform()
        guard model.query.isEmpty, model.selection == row.id else { throw SearchFailure("Missing selection.") }
        let done = MacCompleteTask()
        done.task = matches[0]
        _ = try await done.perform()
        guard model.rows == original, try await query.entities(for: [row.id]).isEmpty,
              model.draft == "Keep this draft" else { throw SearchFailure("Completion changed another task or draft.") }
        do {
            _ = try await done.perform()
            throw SearchFailure("Completed the same task twice.")
        } catch let error as SearchFailure {
            guard error.errorDescription == "That task is no longer open." else { throw error }
        }
        print("Mac Services, four App Intents, entity resolution, draft and stale-task protections passed.")
    }
}
