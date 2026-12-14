import AppIntents
import Foundation

/// App Intents run in the app target. The scene owns the only writer, even
/// when Siri launches it cold. Never open a second copy of the vault.
@MainActor
enum ZenActions {
    static weak var active: Desk?

    static func workspace(_ supplied: Desk? = nil) throws -> Desk {
        guard let desk = supplied ?? active, desk.library.blocked == nil else {
            throw ZenError("Open Task Zen and check your local workspace first.")
        }
        return desk
    }

    static func navigate(_ desk: Desk) throws {
        guard desk.panel == nil, !desk.picking, desk.deletion == nil else {
            throw ZenError("Finish the current edit or selection in Task Zen first.")
        }
        desk.portal = false
    }

    @discardableResult
    static func add(_ text: String, project: String?, in desk: Desk) throws -> Item {
        let library = desk.library
        if let project, library.book.pages[project] == nil {
            throw ZenError("That project is no longer available. Choose another project.")
        }
        var item = try Capture.parse(text, id: library.book.next, project: project ?? "inbox")
        item.applyDefaults(for: .open, now: .now)
        guard project == nil || item.project == project else {
            throw ZenError("Use one project in the shortcut and the task text.")
        }
        guard library.edit("Added to \(library.book.label(item.project))", { try $0.save(item) }) else {
            throw ZenError(library.error ?? "Task Zen couldn’t save the task.")
        }
        if desk.panel == nil && !desk.picking && desk.deletion == nil {
            desk.portal = false
            desk.revealItem(item.id)
        }
        return try library.book.item(item.id)
    }

    static func complete(_ identifier: String, in desk: Desk) throws -> Item {
        let library = desk.library
        guard let task = library.book.itemForShortcut(identifier), task.open || task.done, !task.archived else {
            throw ZenError("This task is no longer available. Choose it again in Task Zen.")
        }
        if task.done { return task }
        guard desk.panel == nil, !desk.picking, desk.deletion == nil else {
            throw ZenError("Finish the current edit or selection in Task Zen first.")
        }
        let visible = desk.agenda.rows.contains(where: { $0.id == task.id })
        guard library.edit("Completed", { try $0.toggle(task.id) }) else {
            throw ZenError(library.error ?? "Task Zen couldn’t complete the task.")
        }
        desk.complete(visible ? [task] : [])
        desk.reconcileSelection()
        return try library.book.item(task.id)
    }

    static func open(_ identifier: String, in desk: Desk, fromSpotlight: Bool = false) throws {
        guard let item = desk.library.book.itemForShortcut(identifier),
              !fromSpotlight || (desk.library.settings.spotlight == true && item.open) else {
            throw ZenError("This result is out of date. Find the task again in Task Zen.")
        }
        try navigate(desk)
        desk.revealItem(item.id)
        desk.show(.details(item.id))
    }

    @discardableResult
    static func search(_ text: String, in desk: Desk, fromSpotlight: Bool = false) async throws -> [Item] {
        if fromSpotlight && desk.library.settings.spotlight != true { return [] }
        try navigate(desk)
        desk.refreshDate()
        let request = desk.searchRequest(text, global: true)
        let result = try await AgendaSearch().results(for: request, in: desk.library.book)
        if let problem = result.agenda.problem { throw ZenError(problem) }
        try Task.checkCancellation()
        if fromSpotlight && desk.library.settings.spotlight != true { return [] }
        try navigate(desk)
        guard desk.applySearch(result, text: text, global: true) else { throw ZenError("Tasks changed. Search again.") }
        return result.agenda.rows
    }
}

struct ZenTaskEntity: AppEntity {
    static var typeDisplayRepresentation = TypeDisplayRepresentation(name: "Task")
    static var defaultQuery = ZenTaskQuery()
    let id: String
    @Property(title: "Task title") var title: String
    @Property(title: "Project") var project: String
    @Property(title: "Completed") var done: Bool
    let number: Int

    init(_ item: Item) {
        self.init(SearchRecord(item), completed: item.done)
    }

    init(_ record: SearchRecord, completed: Bool = false) {
        id = record.id
        number = record.number
        title = record.title
        project = record.project
        done = completed
    }

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(title)", subtitle: "\(project) · #\(number)",
                              image: .init(systemName: done ? "checkmark.circle" : "circle"))
    }
}

struct ZenTaskQuery: EntityStringQuery {
    @MainActor func entities(for identifiers: [String]) async throws -> [ZenTaskEntity] {
        let book = try ZenActions.workspace().library.book
        return identifiers.compactMap { book.itemForShortcut($0).map(ZenTaskEntity.init) }
    }

    @MainActor func entities(matching string: String) async throws -> [ZenTaskEntity] {
        let book = try ZenActions.workspace().library.book
        let text = string.trimmed
        return Order.agenda.sorted(book.items.values.filter { item in
            item.open && (text.isEmpty || item.title.localizedStandardContains(text) ||
                item.project.localizedStandardContains(text) || text == "#\(item.id)")
        }).prefix(100).map(ZenTaskEntity.init)
    }

    func suggestedEntities() async throws -> [ZenTaskEntity] {
        Array(try await entities(matching: "").prefix(12))
    }
}

struct ZenProjectEntity: AppEntity {
    static var typeDisplayRepresentation = TypeDisplayRepresentation(name: "Project")
    static var defaultQuery = ZenProjectQuery()
    let id: String
    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(id)", image: .init(systemName: "folder"))
    }
}

struct ZenProjectQuery: EntityStringQuery {
    @MainActor func entities(for identifiers: [String]) async throws -> [ZenProjectEntity] {
        let book = try ZenActions.workspace().library.book
        return identifiers.filter { book.pages[$0] != nil }.map(ZenProjectEntity.init)
    }

    @MainActor func entities(matching string: String) async throws -> [ZenProjectEntity] {
        let book = try ZenActions.workspace().library.book
        return book.projectNames.filter { string.isEmpty || $0.localizedStandardContains(string) ||
            book.label($0).localizedStandardContains(string) }.map(ZenProjectEntity.init)
    }

    func suggestedEntities() async throws -> [ZenProjectEntity] { try await entities(matching: "") }
}

enum ZenList: String, AppEnum {
    case today, open, overdue, pinned, week, undated, progress, blocked, completed, archived, cancelled, all
    static var typeDisplayRepresentation = TypeDisplayRepresentation(name: "List")
    static var caseDisplayRepresentations: [Self: DisplayRepresentation] = [
        .today: "Today", .open: "All open", .overdue: "Overdue", .pinned: "Pinned", .week: "Next 7 days",
        .undated: "No date", .progress: "In progress", .blocked: "Blocked", .completed: "Completed",
        .archived: "Archived", .cancelled: "Cancelled", .all: "All tasks",
    ]
    var lens: Lens {
        switch self {
        case .today: return .today
        case .open: return .open
        case .overdue: return .overdue
        case .pinned: return .pinned
        case .week: return .week
        case .undated: return .undated
        case .progress: return .inProgress
        case .blocked: return .blocked
        case .completed: return .done
        case .archived: return .archived
        case .cancelled: return .cancelled
        case .all: return .everything
        }
    }
}

struct AddZenTask: AppIntent {
    static let title: LocalizedStringResource = "Add a Task"
    static let description = IntentDescription("Add a task using phrases like ‘Pay bills tomorrow at 4 pm’. Defaults to Inbox.")
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "What would you like to add?") var text: String
    @Parameter(title: "Project") var project: ZenProjectEntity?
    static var parameterSummary: some ParameterSummary { Summary("Add \(\.$text)") { \.$project } }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<ZenTaskEntity> & ProvidesDialog {
        let saved = try ZenActions.add(text, project: project?.id, in: ZenActions.workspace())
        return .result(value: ZenTaskEntity(saved), dialog: "Added \(saved.title) to \(saved.project).")
    }
}

struct ShowZenList: AppIntent {
    static let title: LocalizedStringResource = "Show a List"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "List", default: .today) var list: ZenList
    static var parameterSummary: some ParameterSummary { Summary("Show \(\.$list)") }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<[ZenTaskEntity]> {
        let desk = try ZenActions.workspace()
        try ZenActions.navigate(desk)
        desk.refreshDate()
        desk.choose(list.lens)
        return .result(value: desk.agenda.rows.map(ZenTaskEntity.init))
    }
}

struct OpenZenProject: OpenIntent {
    static let title: LocalizedStringResource = "Open a Project"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Project", requestValueDialog: "Which project?") var target: ZenProjectEntity
    static var parameterSummary: some ParameterSummary { Summary("Open \(\.$target)") }

    @MainActor func perform() async throws -> some IntentResult {
        let desk = try ZenActions.workspace()
        guard desk.library.book.pages[target.id] != nil else { throw ZenError("Choose an existing project.") }
        try ZenActions.navigate(desk)
        desk.choose(.open, project: target.id)
        return .result()
    }
}

struct OpenZenTask: OpenIntent {
    static let title: LocalizedStringResource = "Open a Task"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "Which task?") var target: ZenTaskEntity
    static var parameterSummary: some ParameterSummary { Summary("Open \(\.$target)") }

    @MainActor func perform() async throws -> some IntentResult {
        try ZenActions.open(target.id, in: ZenActions.workspace())
        return .result()
    }
}

struct CompleteZenTask: AppIntent {
    static let title: LocalizedStringResource = "Complete a Task"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Task", requestValueDialog: "Which task is done?") var task: ZenTaskEntity
    static var parameterSummary: some ParameterSummary { Summary("Complete \(\.$task)") }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<ZenTaskEntity> & ProvidesDialog {
        let item = try ZenActions.complete(task.id, in: ZenActions.workspace())
        return .result(value: ZenTaskEntity(item), dialog: "Completed \(item.title).")
    }
}

struct SearchZenTasks: AppIntent {
    static let title: LocalizedStringResource = "Find Tasks"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Search", requestValueDialog: "What should I look for?") var query: String
    static var parameterSummary: some ParameterSummary { Summary("Find tasks matching \(\.$query)") }

    @MainActor func perform() async throws -> some IntentResult & ReturnsValue<[ZenTaskEntity]> {
        let rows = try await ZenActions.search(query, in: ZenActions.workspace())
        return .result(value: rows.map(ZenTaskEntity.init))
    }
}

struct FocusZen: AppIntent {
    static let title: LocalizedStringResource = "Start a Focus Session"
    static let authenticationPolicy: IntentAuthenticationPolicy = .requiresLocalDeviceAuthentication
    static let openAppWhenRun = true
    @available(iOS 26, macCatalyst 26, *) static var supportedModes: IntentModes { .foreground }
    @Parameter(title: "Minutes", default: 25, inclusiveRange: (1, 120)) var minutes: Int
    @Parameter(title: "Task") var task: ZenTaskEntity?
    static var parameterSummary: some ParameterSummary { Summary("Focus for \(\.$minutes) minutes") { \.$task } }

    @MainActor func perform() async throws -> some IntentResult {
        let desk = try ZenActions.workspace()
        try ZenActions.navigate(desk)
        let library = desk.library
        guard library.vault.session == nil else { throw ZenError("A focus session already exists. Resume or end it first.") }
        let selected = task.flatMap { library.book.itemForShortcut($0.id) }
        guard task == nil || selected?.open == true else { throw ZenError("Choose an open task.") }
        guard (1...120).contains(minutes),
              library.change({ $0.session = FocusSession(minutes: minutes, task: selected) }) else {
            throw ZenError(library.error ?? "Choose a duration between 1 and 120 minutes.")
        }
        desk.show(.focus)
        return .result()
    }
}

struct ZenShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: AddZenTask(), phrases: [
            "Add a task in \(.applicationName)", "Add a task to \(.applicationName)",
        ], shortTitle: "Add a task", systemImageName: "plus.circle")
        AppShortcut(intent: ShowZenList(), phrases: [
            "Show today in \(.applicationName)", "Show \(\.$list) in \(.applicationName)",
        ], shortTitle: "Show a list", systemImageName: "checklist")
        AppShortcut(intent: SearchZenTasks(), phrases: [
            "Find tasks in \(.applicationName)", "Search in \(.applicationName)",
        ], shortTitle: "Find tasks", systemImageName: "magnifyingglass")
        AppShortcut(intent: CompleteZenTask(), phrases: [
            "Complete a task in \(.applicationName)",
        ], shortTitle: "Complete a task", systemImageName: "checkmark.circle")
        AppShortcut(intent: OpenZenProject(), phrases: [
            "Open a project in \(.applicationName)",
        ], shortTitle: "Open project", systemImageName: "folder")
        AppShortcut(intent: OpenZenTask(), phrases: [
            "Open a task in \(.applicationName)",
        ], shortTitle: "Open task", systemImageName: "doc.text")
        AppShortcut(intent: FocusZen(), phrases: [
            "Start focus in \(.applicationName)",
        ], shortTitle: "Start focus", systemImageName: "timer")
    }
}
