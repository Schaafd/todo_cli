import AppIntents
import Foundation

/// These entities use the same opaque, creation-bound ID as Spotlight.
struct MacTask: AppEntity {
    static let typeDisplayRepresentation = TypeDisplayRepresentation(name: "Task")
    static let defaultQuery = MacTaskQuery()
    let id: String
    @Property(title: "Title") var title: String
    @Property(title: "Project") var project: String
    let number: Int

    init(_ entry: Entry) {
        id = entry.id
        number = entry.number
        title = entry.title
        project = entry.project
    }

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(title)", subtitle: "\(project) · #\(number)", image: .init(systemName: "circle"))
    }
}

struct MacTaskQuery: EntityStringQuery {
    func entities(for identifiers: [String]) async throws -> [MacTask] {
        let snapshot = try await Request(action: "list").run()
        let lookup = Dictionary(uniqueKeysWithValues: snapshot.tasks.map { ($0.id, $0) })
        return identifiers.compactMap { lookup[$0].map(MacTask.init) }
    }

    func entities(matching string: String) async throws -> [MacTask] {
        let snapshot = try await Request(action: "list").run()
        return snapshot.tasks.filter { $0.matches(string) }.prefix(100).map(MacTask.init)
    }

    func suggestedEntities() async throws -> [MacTask] {
        try await Request(action: "list").run().tasks.prefix(12).map(MacTask.init)
    }
}

struct MacAddTask: AppIntent {
    static let title: LocalizedStringResource = "Add a Task"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(macOS 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "What would you like to add?") var text: String
    static var parameterSummary: some ParameterSummary { Summary("Add \(\.$text)") }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<MacTask> & ProvidesDialog {
        let snapshot = try await SearchModel.shared.runShortcut(Request(action: "add", text: text))
        guard let row = snapshot.tasks.first(where: { $0.id == snapshot.selected }) else {
            throw SearchFailure("Check the workspace for the saved task before retrying.")
        }
        return .result(value: MacTask(row), dialog: "Added \(row.title) to \(row.project).")
    }
}

struct MacFindTasks: AppIntent {
    static let title: LocalizedStringResource = "Find Open Tasks"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(macOS 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Search", requestValueDialog: "Which title or project?") var query: String
    static var parameterSummary: some ParameterSummary { Summary("Find open tasks matching \(\.$query)") }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<[MacTask]> {
        let model = SearchModel.shared
        _ = try await model.runShortcut(Request(action: "list"))
        model.startSearch()
        model.query = query
        model.selection = model.filtered.first?.id
        return .result(value: model.filtered.prefix(100).map(MacTask.init))
    }
}

struct MacOpenTask: OpenIntent {
    static let title: LocalizedStringResource = "Open a Task"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    @available(macOS 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "Which task?") var target: MacTask
    static var parameterSummary: some ParameterSummary { Summary("Open \(\.$target)") }

    @MainActor func perform() async throws -> some IntentResult {
        let model = SearchModel.shared
        let result = try await model.runShortcut(Request(action: "list"))
        guard result.tasks.contains(where: { $0.id == target.id }) else { throw SearchFailure("Choose an open task.") }
        model.startSearch()
        model.present(target.id)
        return .result()
    }
}

struct MacCompleteTask: AppIntent {
    static let title: LocalizedStringResource = "Complete a Task"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(macOS 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "Which task is done?") var task: MacTask
    static var parameterSummary: some ParameterSummary { Summary("Complete \(\.$task)") }

    @MainActor func perform() async throws -> some IntentResult & ProvidesDialog {
        let snapshot = try await Request(action: "list").run()
        guard let row = snapshot.tasks.first(where: { $0.id == task.id }) else {
            throw SearchFailure("That task is no longer open.")
        }
        _ = try await SearchModel.shared.runShortcut(.complete(row))
        return .result(dialog: "Completed \(row.title).")
    }
}

struct MacShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: MacAddTask(), phrases: ["Add a task in \(.applicationName)"],
                    shortTitle: "Add a task", systemImageName: "plus.circle")
        AppShortcut(intent: MacFindTasks(), phrases: ["Find tasks in \(.applicationName)"],
                    shortTitle: "Find open tasks", systemImageName: "magnifyingglass")
        AppShortcut(intent: MacOpenTask(), phrases: ["Open a task in \(.applicationName)"],
                    shortTitle: "Open task", systemImageName: "doc.text")
        AppShortcut(intent: MacCompleteTask(), phrases: ["Complete a task in \(.applicationName)"],
                    shortTitle: "Complete a task", systemImageName: "checkmark.circle")
    }
}
