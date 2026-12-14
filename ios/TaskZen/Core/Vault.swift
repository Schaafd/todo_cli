import Foundation

enum Mode: String, CaseIterable, Codable {
    case calm = "Calm"
    case terminal = "Terminal"
}

struct Preferences: Equatable, Codable {
    var mode = Mode.calm
    var landscape = Sanctuary.tarn
    var projects: [String: Sanctuary] = [:]
    // Optional fields let existing on-device workspaces decode unchanged.
    var lists: [String: Sanctuary]?
    var portalStyle: PortalStyle?
    var portalPace: PortalPace?
    var portalReveal: PortalReveal?
    var varyScenes: Bool?
    var board: Bool?
    var chime = true
    var haptics = true
    var ripples = true
    var quotes = true
    var contrast = false
    var compact = false
    var volume = 0.66
    var soundscape: Soundscape?
    var selectedSongs: [SavedSong]?
    var chimeStyle: Chime?
    var chimeInSilentMode: Bool?
    var keepCompletedToday: Bool?
    var spotlight: Bool?
    var mix: Soundscape {
        get { (soundscape ?? Soundscape(musicLevel: volume)).valid }
        set {
            soundscape = newValue.valid
            volume = newValue.valid.musicLevel // Keep older releases able to read the workspace.
        }
    }
    var focusMinutes = 25
    var order = Order.agenda
    var lastLens = Lens.open
    var lastProject: String?

    /// Distribute imported and quick-added projects among the scenes. A
    /// manually chosen landscape is stable as more projects arrive.
    mutating func assignLandscapes(to added: Set<String>) {
        guard !added.isEmpty else { return }
        let choices = Sanctuary.originals.filter { $0 != landscape } + (landscape.premium ? [] : [landscape])
        var counts = Dictionary(grouping: projects.values, by: { $0 }).mapValues(\.count)
        for name in added.sorted() where projects[name] == nil && name != "inbox" {
            let scene = choices.min { counts[$0, default: 0] < counts[$1, default: 0] } ?? landscape
            projects[name] = scene
            counts[scene, default: 0] += 1
        }
    }

}

struct FocusSession: Codable, Equatable {
    let planned: Int
    let taskID: Int?
    let created: String?
    var remaining: TimeInterval
    var end: Date?

    init(minutes: Int, task: Item?, now: Date = .now) {
        taskID = task?.id
        created = task?.text("created")
        planned = minutes * 60
        remaining = Double(planned)
        end = now.addingTimeInterval(remaining)
    }
    func left(at date: Date) -> TimeInterval { max(0, min(Double(planned), end?.timeIntervalSince(date) ?? remaining)) }
    func elapsedMinutes(at date: Date) -> Int { Int((Double(planned) - left(at: date)) / 60) }
    mutating func toggle(at date: Date = .now) {
        if end != nil {
            remaining = left(at: date)
            end = nil
        } else { end = date.addingTimeInterval(remaining) }
    }
}

/// One atomic local commit includes the sync bases, edits, focus clock and
/// UI preferences. Only project Markdown goes to the user-selected folder.
struct Vault: Codable, Equatable {
    var version = 1
    var book = Book()
    var history: [Edit] = []
    var drive: DriveConnection?
    var routes: [Route] = []
    var preferences = Preferences()
    var queries: [String: String] = [:]
    var session: FocusSession?
    var sessions = 0
    // No project owns unassigned time. Preserve it separately on this device.
    var openFocusMinutes: Int?

    /// A paused connection still owns its project. A fresh workspace can pair
    /// Inbox before it has a task, including when Drive uses another spelling.
    var unpairedProjects: [String] {
        let paired = Set(routes.map(\.project))
        var names = Array(book.pages.keys)
        if !names.contains(where: { $0.caseInsensitiveCompare("inbox") == .orderedSame }) {
            names.append("inbox")
        }
        return names.filter { !paired.contains($0) }.sorted { $0.localizedStandardCompare($1) == .orderedAscending }
    }

    func checked(validatingBook: Bool = true) throws -> Vault {
        guard version == 1 else { throw ZenError("Update Task Zen to open this newer workspace.") }
        if validatingBook { _ = try book.validated() }
        guard Set(routes.map(\.id)).count == routes.count, Set(routes.map(\.project)).count == routes.count else {
            throw ZenError("Choose a different Reminders list for each project.")
        }
        return self
    }

    /// A project move cannot silently publish a linked task to a second
    /// Reminders list. This also covers a parent's linked descendants.
    func checkMoves(to next: Book) throws {
        for route in routes {
            for id in route.links.keys {
                if let task = next.items[id], task.project != route.project,
                   book.items[id]?.project != task.project {
                    throw ZenError("Disconnect \(route.name) in Sync & backup before moving #\(id) to \(next.label(task.project)). Its original reminder will stay in that list.")
                }
            }
        }
    }

    mutating func edit(_ label: String, action: (inout Book) throws -> Void) throws {
        var candidate = book
        try action(&candidate)
        _ = try candidate.validated()
        let change = Edit(label, from: book, to: candidate)
        if change.empty { return }
        book = candidate
        history.append(change)
        if history.count > 100 { history.removeFirst(history.count - 100) }
    }

    mutating func undo() throws {
        guard let edit = history.last else { throw ZenError("No changes to undo.") }
        book = try edit.reversing(book)
        history.removeLast()
    }

    mutating func endFocus(now: Date = .now, record: Bool) throws {
        guard let clock = session else { return }
        if record {
            let minutes = clock.elapsedMinutes(at: now)
            if let id = clock.taskID, minutes > 0 {
                try edit("Focus time") { book in
                    var item = try book.item(id)
                    guard let created = clock.created, Day.sameInstant(item.text("created"), created) else {
                        throw ZenError("The original task changed. Discard this session or log the time manually.")
                    }
                    item.spent += minutes
                    try book.save(item, now: now)
                }
            }
            if clock.taskID == nil, minutes > 0 {
                openFocusMinutes = (openFocusMinutes ?? 0) + minutes
            }
            if clock.left(at: now) == 0 { sessions += 1 }
        }
        session = nil
    }
}

struct VaultDisk {
    var directory: URL
    private var current: URL { directory.appendingPathComponent("workspace.json") }
    var backup: URL { directory.appendingPathComponent("previous.json") }
    private var manual: URL { directory.appendingPathComponent("snapshot.json") }

    static func standard() throws -> VaultDisk {
        let root = try FileManager.default.url(for: .applicationSupportDirectory,
                                               in: .userDomainMask, appropriateFor: nil, create: true)
        return VaultDisk(directory: root.appendingPathComponent("TaskZen", isDirectory: true))
    }

    func load() throws -> Vault {
        if !FileManager.default.fileExists(atPath: current.path) {
            if FileManager.default.fileExists(atPath: backup.path) {
                throw ZenError("The main file is missing. Restore the last saved version before editing.")
            }
            return Vault()
        }
        return try read(current)
    }

    private func read(_ url: URL) throws -> Vault {
        try JSONDecoder().decode(Vault.self, from: Data(contentsOf: url)).checked()
    }

    private func write(_ data: Data, to url: URL) throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        #if os(iOS)
        try data.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try data.write(to: url, options: .atomic)
        #endif
    }

    func persist(_ vault: Vault, snapshot: Bool = false) throws {
        let data = try JSONEncoder().encode(vault)
        if snapshot {
            try write(data, to: manual)
        } else {
            if FileManager.default.fileExists(atPath: current.path) {
                try write(Data(contentsOf: current), to: backup)
            }
            try write(data, to: current)
        }
    }

    func hasSnapshot(_ previous: Bool) -> Bool {
        FileManager.default.fileExists(atPath: (previous ? backup : manual).path)
    }

    func restore(previous: Bool) throws -> Vault {
        var saved = try read(previous ? backup : manual)
        // Restoring a local snapshot must never rewind somebody's cloud or lists.
        saved.drive = nil
        saved.routes = []
        saved.session = nil
        // A snapshot cannot re-enable task title indexing on this device.
        saved.preferences.spotlight = nil
        if FileManager.default.fileExists(atPath: current.path) {
            let safety = directory.appendingPathComponent("before-restore-\(UUID().uuidString).json")
            try write(Data(contentsOf: current), to: safety)
        }
        try write(JSONEncoder().encode(saved), to: current)
        return saved
    }
}
