// Task Zen Search is built locally by 'todo-zen spotlight install'.
// A fixed binary and private pipes keep task text out of command arguments.
import AppKit
#if !TASK_ZEN_SEARCH_ONLY
import AppIntents
#endif
import CoreSpotlight
import SwiftUI
import UniformTypeIdentifiers

struct SearchFailure: Error, LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

enum Settings {
    static let info = Bundle.main.infoDictionary ?? [:]
    static let name = info["CFBundleName"] as? String ?? "Task Zen Search"
    static let folder = info["TaskZenFolder"] as? String ?? ""
    static let shared = info["TaskZenShared"] as? Bool == true
    static let profile = info["TaskZenProfile"] as? String ?? ""
    static let domain = (Bundle.main.bundleIdentifier ?? "") + ".open"
    static var enabled: Bool { UserDefaults.standard.bool(forKey: "indexOpenTitles") }
    static var pending: Bool { UserDefaults.standard.bool(forKey: "pendingRemoval") }
    static func save(_ enabled: Bool, pending: Bool = false) {
        let defaults = UserDefaults.standard
        defaults.set(enabled, forKey: "indexOpenTitles")
        defaults.set(pending, forKey: "pendingRemoval")
        defaults.synchronize()
    }
}

struct Entry: Identifiable, Decodable, Hashable {
    let id: String
    let number: Int
    let title, project, modified: String
    let due, time: String?
    let overdue: Bool

    private static let dayReader: DateFormatter = {
        let parser = DateFormatter()
        parser.locale = Locale(identifier: "en_US_POSIX")
        parser.dateFormat = "yyyy-MM-dd"
        return parser
    }()

    var dayLabel: String? {
        guard let due, let day = Self.dayReader.date(from: due) else { return due }
        let calendar = Calendar.current
        if calendar.isDateInToday(day) { return "Today" }
        if calendar.isDateInTomorrow(day) { return "Tomorrow" }
        if calendar.isDateInYesterday(day) { return "Yesterday" }
        return calendar.isDate(day, equalTo: .now, toGranularity: .year)
            ? day.formatted(.dateTime.month().day()) : day.formatted(date: .abbreviated, time: .omitted)
    }

    func matches(_ text: String) -> Bool {
        text.isEmpty || title.localizedStandardContains(text) || project.localizedStandardContains(text)
            || "#\(number)" == text
    }
}

struct Snapshot: Decodable {
    let tasks: [Entry]
    let selected: String?
}

struct Request: Encodable {
    let profile = Settings.profile
    let action: String
    var text: String?
    var number: Int?
    var id, modified: String?

    static func complete(_ row: Entry) -> Request {
        Request(action: "complete", number: row.number, id: row.id, modified: row.modified)
    }

    func run() async throws -> Snapshot {
        try await Task.detached(priority: .userInitiated) {
            guard let path = Settings.info["TaskZenBinary"] as? String,
                  let args = Settings.info["TaskZenArgs"] as? [String],
                  path.hasPrefix("/"), Settings.folder.hasPrefix("/"), !profile.isEmpty else {
                throw SearchFailure("Reinstall the companion from the terminal.")
            }
            let process = Process()
            process.executableURL = URL(fileURLWithPath: path)
            process.currentDirectoryURL = URL(fileURLWithPath: "/")
            process.arguments = args
            var env = ProcessInfo.processInfo.environment.filter {
                ["HOME", "TMPDIR", "LANG", "PATH", "USER", "TZ"].contains($0.key)
            }
            env["PYTHONNOUSERSITE"] = "1"
            env["PYTHONUTF8"] = "1"
            if Settings.shared { env["TASK_ZEN_DIR"] = Settings.folder }
            process.environment = env
            let input = Pipe(), output = Pipe()
            process.standardInput = input
            process.standardOutput = output
            process.standardError = FileHandle.nullDevice
            let request = try JSONEncoder().encode(self)
            try process.run()
            let timeout = DispatchWorkItem { if process.isRunning { process.terminate() } }
            DispatchQueue.global().asyncAfter(deadline: .now() + 30, execute: timeout)
            defer { timeout.cancel() }
            try input.fileHandleForWriting.write(contentsOf: request)
            try input.fileHandleForWriting.close()
            let bytes = output.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            guard process.terminationStatus == 0 else {
                switch action {
                case "complete": throw SearchFailure("The task may have changed. Refresh and choose it again.")
                case "add": throw SearchFailure("Check the title, date and project, then refresh before retrying.")
                default: throw SearchFailure("Check the selected folder and CLI installation. Keep iCloud files downloaded.")
                }
            }
            return try JSONDecoder().decode(Snapshot.self, from: bytes)
        }.value
    }
}

/// Only the open task title, project and display number enter Spotlight.
/// Query continuations carry an opaque identifier. They never perform edits.
@MainActor
final class Catalog {
    private let index = CSSearchableIndex(name: "OpenTasks")
    private var previous: [String: Entry]?
    private var lastRebuild = Date.distantPast

    func clear() async throws {
        previous = nil
        Settings.save(false, pending: true)
        try await index.deleteSearchableItems(withDomainIdentifiers: [Settings.domain])
        Settings.save(false)
    }

    func replace(_ rows: [Entry]) async throws {
        guard CSSearchableIndex.isIndexingAvailable() else {
            throw SearchFailure("Spotlight indexing is unavailable. Check System Settings.")
        }
        let next = Dictionary(uniqueKeysWithValues: rows.map { ($0.id, $0) })
        let prior = previous
        previous = nil
        let full = prior == nil || Date().timeIntervalSince(lastRebuild) > 12 * 3600
        if full {
            try await index.deleteSearchableItems(withDomainIdentifiers: [Settings.domain])
            lastRebuild = Date()
        } else if let prior {
            let removed = prior.keys.filter { next[$0] == nil }
            if !removed.isEmpty { try await index.deleteSearchableItems(withIdentifiers: removed) }
        }
        let changed = rows.filter { full || prior?[$0.id] != $0 }
        for start in stride(from: 0, to: changed.count, by: 200) {
            let items = changed[start..<min(start + 200, changed.count)].map { row in
                let fields = CSSearchableItemAttributeSet(contentType: .text)
                fields.title = row.title
                fields.displayName = row.title
                fields.contentDescription = "\(Settings.name) · \(row.project) · #\(row.number)"
                fields.keywords = [Settings.name, row.project]
                let item = CSSearchableItem(uniqueIdentifier: row.id, domainIdentifier: Settings.domain, attributeSet: fields)
                // Bound stale results if the companion is never opened again.
                item.expirationDate = Date().addingTimeInterval(7 * 86400)
                return item
            }
            try await index.indexSearchableItems(items)
        }
        previous = next
    }

    /// A diagnostic count verifies the system index without printing any titles.
    func resultCount() async throws -> Int {
        let query = CSSearchQuery(queryString: "domainIdentifier == \"\(Settings.domain)\"", queryContext: .init())
        var count = 0
        for try await result in query.results {
            if result.item.domainIdentifier == Settings.domain { count += 1 }
        }
        return count
    }

    func control(_ argument: String) async throws {
        guard let identifier = Bundle.main.bundleIdentifier, !Settings.profile.isEmpty else {
            throw SearchFailure("Run this command from the installed companion.")
        }
        let running = NSRunningApplication.runningApplications(withBundleIdentifier: identifier)
            .contains { $0.processIdentifier != ProcessInfo.processInfo.processIdentifier }
        if argument == "--status" {
            let state = Settings.pending ? "removal pending" : (Settings.enabled ? "on" : "off")
            let signed = Settings.info["TaskZenAppShortcuts"] as? Bool == true
            print("\(Settings.name) \(Settings.info["CFBundleShortVersionString"] ?? "") · Spotlight \(state) · " +
                  (signed ? "Mac Shortcuts included" : "Local search and Services"))
            return
        }
        if argument == "--count" {
            print(try await resultCount())
            return
        }
        guard !running else { throw SearchFailure("Quit \(Settings.name) before using this command.") }
        switch argument {
        case "--idle": return
        case "--remove", "--disable":
            if Settings.enabled || Settings.pending { try await clear() }
            if argument == "--remove" {
                UserDefaults.standard.removePersistentDomain(forName: identifier)
                UserDefaults.standard.synchronize()
            }
            print("Spotlight indexing is off. No task files changed.")
        case "--enable", "--refresh":
            guard argument == "--enable" || Settings.enabled else {
                throw SearchFailure("Spotlight indexing is off. Enable it in the app first.")
            }
            let snapshot = try await Request(action: "list").run()
            Settings.save(true)
            try await replace(snapshot.tasks)
            print("Sent \(snapshot.tasks.count) open tasks to this Mac’s Spotlight index.")
        default: throw SearchFailure("Unknown search command.")
        }
    }
}

@MainActor
final class SearchModel: ObservableObject {
    static let shared = SearchModel()
    @Published private(set) var rows: [Entry] = []
    @Published private(set) var busy = false
    @Published private(set) var enabled = Settings.enabled
    @Published var query = ""
    @Published var draft = ""
    @Published var capturing = false
    @Published var selection: String?
    @Published private(set) var revealRequest = 0
    @Published var message = ""
    @Published var warning = ""
    @Published var focusRequest = 0
    private let catalog = Catalog()
    private var revealID: String?
    private var lastStamp: Date?

    var filtered: [Entry] {
        let search = query.trimmingCharacters(in: .whitespacesAndNewlines)
        return rows.filter { $0.matches(search) }
    }

    func startCapture(_ text: String? = nil) {
        if let text { draft = text }
        capturing = true
        focusRequest += 1
    }

    func startSearch() {
        capturing = false
        focusRequest += 1
    }

    func reveal(_ id: String) {
        revealID = id
        startSearch()
        request()
    }

    func present(_ id: String) {
        if !query.isEmpty { query = "" }
        guard rows.contains(where: { $0.id == id }) else {
            selection = nil
            warning = "That result is no longer open. Choose another task."
            return
        }
        selection = id
        revealRequest &+= 1
    }

    func refreshIfChanged() {
        let folder = URL(fileURLWithPath: Settings.folder).appendingPathComponent("projects")
        let stamp = try? folder.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate
        if stamp != lastStamp || Settings.pending { request() }
    }

    func request(_ command: Request = Request(action: "list"), toggle: Bool? = nil) {
        guard !busy else { return }
        busy = true
        Task {
            do { _ = try await execute(command, toggle: toggle) }
            catch { warning = error.localizedDescription }
        }
    }

    /// On cold launch a foreground refresh can still be reading the same
    /// folder. Serialize shortcuts with the window and preserve drafts.
    func runShortcut(_ command: Request) async throws -> Snapshot {
        let deadline = ContinuousClock.now.advanced(by: .seconds(15))
        while busy, ContinuousClock.now < deadline { try await Task.sleep(for: .milliseconds(80)) }
        try Task.checkCancellation()
        guard !busy, !capturing || draft.isEmpty else {
            throw SearchFailure("Finish the current change in \(Settings.name) first.")
        }
        busy = true
        guard let result = try await execute(command, fromShortcut: true) else {
            throw SearchFailure("Open \(Settings.name) and check the workspace.")
        }
        return result
    }

    private func execute(_ command: Request, toggle: Bool? = nil, fromShortcut: Bool = false) async throws -> Snapshot? {
        defer { busy = false }
        message = ""
        warning = ""
        let originalDraft = draft
        let folder = URL(fileURLWithPath: Settings.folder).appendingPathComponent("projects")
        let stamp = try? folder.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate
        if toggle == false || Settings.pending {
            enabled = false
            do {
                try await catalog.clear()
                message = "Removed this workspace from Spotlight."
            } catch {
                throw SearchFailure("Couldn’t clear Spotlight. Refresh to retry removal.")
            }
            if toggle == false { return nil }
        }
        let snapshot = try await command.run()
        lastStamp = stamp
        if let selection, !snapshot.tasks.contains(where: { $0.id == selection }) { self.selection = nil }
        if rows != snapshot.tasks { rows = snapshot.tasks }
        if let selected = snapshot.selected {
            if originalDraft == draft {
                if !fromShortcut { draft = "" }
                startSearch()
            }
            present(selected)
            message = "Added task"
        } else if command.action == "complete" {
            message = "Completed · Use \(Settings.shared ? "todo-zen" : "todo") undo to reverse the latest change."
        }
        if let id = revealID {
            revealID = nil
            present(id)
        }
        if toggle == true {
            Settings.save(true)
            enabled = true
        }
        if enabled {
            do {
                try await catalog.replace(rows)
                if toggle == true { message = "Sent \(rows.count) open tasks to Spotlight." }
            } catch {
                warning = "Couldn’t update Spotlight. Check System Settings and refresh."
            }
        }
        return snapshot
    }
}

struct SearchWindow: View {
    @ObservedObject var model: SearchModel
    @FocusState private var focused: Bool
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    private var accent: Color {
        scheme == .dark ? Color(red: 0.42, green: 0.88, blue: 0.78) : Color(red: 0.03, green: 0.40, blue: 0.38)
    }

    var body: some View {
        let results = model.filtered
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 13) {
                Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 44, height: 44)
                    .clipShape(RoundedRectangle(cornerRadius: 11, style: .continuous)).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(Settings.shared ? "Task Zen" : "Todo").font(.title2.bold())
                    Text("\(model.rows.count) open · \(Settings.shared ? "Shared workspace" : "Local workspace")")
                        .font(.callout).foregroundStyle(.secondary).monospacedDigit()
                }
                Spacer()
                if model.busy { ProgressView().controlSize(.small) }
                Button { model.request() } label: { Label("Refresh", systemImage: "arrow.clockwise") }
                    .labelStyle(.iconOnly).help("Refresh tasks (⌘R)").keyboardShortcut("r").disabled(model.busy)
                Button { model.startCapture() } label: { Label("New", systemImage: "plus") }
                    .keyboardShortcut("n").help("New task (⌘N)")
            }
            .padding(.horizontal, 20).padding(.vertical, 16)
            HStack(spacing: 10) {
                Image(systemName: model.capturing ? "plus.circle" : "magnifyingglass").foregroundStyle(accent)
                if model.capturing {
                    TextField("Pay bills tomorrow at 4 pm #home", text: $model.draft)
                        .accessibilityLabel("New task")
                        .focused($focused)
                        .onSubmit(add)
                    Button("Cancel") { model.startSearch() }.keyboardShortcut(.cancelAction)
                    Button("Add", action: add).buttonStyle(.borderedProminent)
                        .disabled(model.busy || model.draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                } else {
                    TextField("Search titles, projects or #number", text: $model.query)
                        .accessibilityLabel("Search open tasks")
                        .focused($focused)
                        .onSubmit { model.selection = results.first?.id }
                    if !model.query.isEmpty {
                        Button { model.query = "" } label: { Label("Clear search", systemImage: "xmark.circle.fill") }
                            .labelStyle(.iconOnly).buttonStyle(.plain).keyboardShortcut(.cancelAction)
                    }
                }
            }
            .textFieldStyle(.plain).font(.body)
            .padding(.horizontal, 14).frame(minHeight: 44)
            .background(.background, in: RoundedRectangle(cornerRadius: 13, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 13).stroke(accent.opacity(focused ? 0.8 : 0.22), lineWidth: 1.5))
            .padding(.horizontal, 20).padding(.bottom, 11)
            if !model.warning.isEmpty || !model.message.isEmpty {
                Text(model.warning.isEmpty ? model.message : model.warning)
                    .font(.callout).foregroundStyle(model.warning.isEmpty ? accent : .primary)
                    .padding(.horizontal, 22).padding(.bottom, 10)
            }
            Divider()
            ScrollViewReader { proxy in
                List(results, selection: $model.selection) { row in
                    HStack(spacing: 12) {
                        Button { model.request(.complete(row)) } label: {
                            Image(systemName: "circle").font(.title2).frame(width: 26, height: 32)
                        }
                        .disabled(model.busy).buttonStyle(.borderless)
                        .accessibilityLabel("Complete \(row.title)").help("Complete task")
                        VStack(alignment: .leading, spacing: 4) {
                            Text(row.title).font(.body.weight(.medium)).lineLimit(3)
                                .fixedSize(horizontal: false, vertical: true)
                            Text("\(row.project)  ·  #\(row.number)").foregroundStyle(.secondary).font(.callout)
                        }
                        Spacer(minLength: 4)
                        if let due = row.dayLabel {
                            VStack(alignment: .trailing, spacing: 2) {
                                Text(due)
                                if let time = row.time { Text(time) }
                                if row.overdue { Text("Overdue").fontWeight(.semibold) }
                            }.font(.callout).monospacedDigit().foregroundStyle(row.overdue ? .primary : .secondary)
                        }
                    }
                    .padding(.vertical, 5)
                    .contextMenu {
                        Button("Copy title") {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(row.title, forType: .string)
                        }
                        Button("Complete task") { model.request(.complete(row)) }.disabled(model.busy)
                    }
                }
                // Restoring the full list and revealing a result in the same
                // turn must not re-enter the filtered NSTableView's delegate.
                .id(model.query.isEmpty)
                .listStyle(.inset).accessibilityLabel("Open tasks")
                .task(id: model.revealRequest) {
                    // Only explicit reveals scroll. Let the table finish a
                    // selection or a filter change before moving the viewport.
                    guard let id = model.selection else { return }
                    do { try await Task.sleep(for: .milliseconds(80)) } catch { return }
                    guard model.selection == id, model.filtered.contains(where: { $0.id == id }) else { return }
                    proxy.scrollTo(id, anchor: .center)
                }
                .overlay {
                    if results.isEmpty, !model.busy {
                        ContentUnavailableView(
                            model.query.isEmpty ? "A little space" : "No matches",
                            systemImage: model.query.isEmpty ? "wind" : "magnifyingglass",
                            description: Text(model.query.isEmpty ? "Press ⌘N to add a task." : "Try a title or project name.")
                        )
                    }
                }
            }
            Divider()
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Show open tasks in Spotlight").fontWeight(.medium)
                    Text("Only open titles and projects. Refreshes while this app is open.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                Spacer()
                Toggle("Show open tasks in Spotlight", isOn: Binding(
                    get: { model.enabled }, set: { model.request(toggle: $0) }
                )).toggleStyle(.switch).labelsHidden().disabled(model.busy)
            }.padding(.horizontal, 22).padding(.vertical, 13)
        }
        .background {
            LinearGradient(colors: [accent.opacity(reduceTransparency ? 0 : 0.13), .clear, accent.opacity(0.04)],
                           startPoint: .topLeading, endPoint: .bottomTrailing).ignoresSafeArea()
        }
        .background(Color(nsColor: .windowBackgroundColor))
        .frame(minWidth: 440, minHeight: 355)
        .onChange(of: model.focusRequest) { _, _ in focused = true }
        .onAppear { focused = true; model.request() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            model.request()
        }
        .onContinueUserActivity(CSSearchableItemActionType) { activity in
            if model.enabled, let id = activity.userInfo?[CSSearchableItemActivityIdentifier] as? String {
                model.reveal(id)
            }
        }
        .onContinueUserActivity(CSQueryContinuationActionType) { activity in
            if model.enabled, let text = activity.userInfo?[CSSearchQueryString] as? String {
                model.startSearch()
                model.query = text
                model.request()
            }
        }
        .task {
            while !Task.isCancelled {
                do { try await Task.sleep(for: .seconds(12)) } catch { return }
                model.refreshIfChanged()
            }
        }
    }

    func add() {
        let text = model.draft.trimmingCharacters(in: .whitespacesAndNewlines)
        if !text.isEmpty { model.request(Request(action: "add", text: text)) }
    }
}

@MainActor
final class ServiceProvider: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.servicesProvider = self
        #if !TASK_ZEN_SEARCH_ONLY
        if Bundle.main.url(forResource: "Metadata", withExtension: "appintents") != nil {
            MacShortcuts.updateAppShortcutParameters()
        }
        #endif
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    @objc func capture(_ pasteboard: NSPasteboard, userData: String?,
                       error: AutoreleasingUnsafeMutablePointer<NSString?>) {
        guard let text = pasteboard.string(forType: .string), !text.isEmpty else {
            error.pointee = "Select text to create a task."
            return
        }
        let draft = text.split(whereSeparator: \.isNewline).joined(separator: " ")
        guard !draft.isEmpty, draft.count <= 4000 else {
            error.pointee = "Select a shorter task title."
            return
        }
        if NSApp.activationPolicy() != .prohibited {
            NSApp.activate()
            NSApp.windows.first(where: { $0.canBecomeMain })?.makeKeyAndOrderFront(nil)
        }
        if !SearchModel.shared.draft.isEmpty, SearchModel.shared.draft != draft {
            error.pointee = "Finish your current task draft first."
            return
        }
        SearchModel.shared.startCapture(draft)
    }
}

struct MainScene: App {
    @NSApplicationDelegateAdaptor(ServiceProvider.self) private var provider
    @ObservedObject private var model = SearchModel.shared

    var body: some Scene {
        Window(Settings.name, id: "search") { SearchWindow(model: model) }
            .defaultSize(width: 575, height: 555)
            .commands {
                CommandMenu("Tasks") {
                    Button("Search tasks") { model.startSearch() }.keyboardShortcut("f")
                    Button("Complete selected task") {
                        if let row = model.filtered.first(where: { $0.id == model.selection }) {
                            model.request(.complete(row))
                        }
                    }
                    .disabled(model.capturing || model.busy || !model.filtered.contains(where: { $0.id == model.selection }))
                    .keyboardShortcut(.return, modifiers: [.command])
                }
            }
    }
}

#if !TASK_ZEN_MAC_TESTS
@main
enum Launcher {
    @MainActor static func main() {
        if let command = CommandLine.arguments.dropFirst().first, command.hasPrefix("--") {
            Task {
                do {
                    try await Catalog().control(command)
                    exit(0)
                } catch {
                    FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
                    exit(1)
                }
            }
            dispatchMain()
        } else {
            MainScene.main()
        }
    }
}
#endif
