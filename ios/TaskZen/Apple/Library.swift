import Foundation
import Combine

struct Notice: Identifiable {
    let id = UUID()
    let text: String
    var offersUndo = false
}

struct SyncReview: Identifiable {
    enum Source {
        case drive(DriveConnection, DriveFiles)
        case list(Route, [RemoteRow])
    }
    let id = UUID()
    let source: Source
    let local: Book
    let newConnection: Bool
    let issues: [Disagreement]
    let received: Int
    let sent: Int
    let linked: Int
    let changes: [Change]

    struct Change: Identifiable {
        let id: Int
        let task: Item
        let incoming: Bool
        let outgoing: Bool
        let deleted: Bool

        var direction: String {
            if deleted { return incoming ? "Delete here" : "Delete there" }
            if incoming && outgoing { return "Merge" }
            if incoming { return "Receive" }
            if outgoing { return "Send" }
            return "Link"
        }
    }

    static func drivePreview(local: Book, remote: Book, plan: DrivePlan) -> [Change] {
        let conflicts = Set(plan.issues.map(\.id))
        let ids = Set(local.items.keys).union(remote.items.keys).union(plan.merged.items.keys)
        return ids.subtracting(conflicts).sorted().compactMap { id in
            let proposed = plan.merged.items[id]
            let incoming = local.items[id] != proposed
            let outgoing = remote.items[id] != proposed
            guard incoming || outgoing, let row = proposed ?? local.items[id] ?? remote.items[id] else { return nil }
            return Change(id: id, task: row, incoming: incoming, outgoing: outgoing, deleted: proposed == nil)
        }
    }

    static func reminderPreview(local: Book, route: Route, plan: ReminderPlan) -> [Change] {
        let pending = Set(plan.operations.map(\.id))
        let conflicts = Set(plan.issues.map(\.id))
        let ids = pending.union(plan.route.links.keys).subtracting(conflicts)
        return ids.sorted().compactMap { id in
            let proposed = plan.merged.items[id]
            let incoming = proposed.map(ReminderFields.init) != local.items[id].map(ReminderFields.init)
            let outgoing = pending.contains(id)
            guard incoming || outgoing || route.links[id] == nil, let row = proposed ?? local.items[id] else { return nil }
            return Change(id: id, task: row, incoming: incoming, outgoing: outgoing, deleted: proposed == nil)
        }
    }

    var title: String {
        switch source {
        case let .drive(connection, _): return connection.folder
        case let .list(route, _): return route.name
        }
    }
    var isDrive: Bool { if case .drive = source { return true }; return false }
}

@MainActor
final class Library: ObservableObject {
    @Published private(set) var vault = Vault()
    @Published var error: String?
    @Published private(set) var blocked: String?
    @Published var notice: Notice?
    @Published private(set) var working = false
    @Published private(set) var review: SyncReview?
    @Published var syncMessage: String?
    @Published var syncProblem: String?

    let reminders = Reminders()
    let alerts = TaskAlerts()
    let searchIndex = TaskIndex()
    let plus = PlusStore()
    private var membership: AnyCancellable?
    var hasPlus: Bool { plus.unlocked }
    private var disk: VaultDisk?
    private var scheduled: Task<Void, Never>?
    private var focusAlarm: Task<Void, Never>?
    private var stalledSession: FocusSession?
    private var busyWriting = false
    private var queued = false
    private var generation = 0
    private var lastAttempt = Date.distantPast
    private var active = true
    let isPreview: Bool
    var revision: Int { generation }
    var book: Book { vault.book }
    var settings: Preferences { vault.preferences }
    var connected: Bool { vault.drive != nil || vault.routes.contains { !$0.paused } }
    var canRestore: Bool { disk?.hasSnapshot(false) == true }
    var canRecover: Bool { disk?.hasSnapshot(true) == true }

    init(disk: VaultDisk? = nil, preview: Vault? = nil) {
        isPreview = preview != nil
        membership = plus.$current.dropFirst().sink { [weak self] _ in self?.objectWillChange.send() }
        #if (DEBUG && targetEnvironment(simulator)) || (ZEN_PREVIEW && targetEnvironment(macCatalyst))
        if isPreview { plus.useSample(unlocked: !ProcessInfo.processInfo.arguments.contains("--zen-free")) }
        #endif
        if let preview { vault = preview; return }
        do {
            let repository = try disk ?? VaultDisk.standard()
            self.disk = repository
            vault = try repository.load()
        } catch { blocked = error.localizedDescription }
    }

    func inform(_ text: String, undo: Bool = false) {
        let message = Notice(text: text, offersUndo: undo)
        notice = message
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(undo ? 5 : 3))
            if self?.notice?.id == message.id { self?.notice = nil }
        }
    }

    /// Publish only after the complete snapshot is on disk.
    private func commit(_ candidate: Vault) throws {
        guard blocked == nil else { throw ZenError("Recover the local workspace before making changes.") }
        publish(try Self.written(candidate, replacing: vault, on: disk))
    }

    nonisolated private static func written(_ candidate: Vault, replacing old: Vault, on disk: VaultDisk?) throws -> Vault {
        var next = candidate
        let projects = Set(next.book.pages.keys).subtracting(old.book.pages.keys)
        next.preferences.assignLandscapes(to: projects)
        try disk?.persist(next)
        return next
    }

    private func publish(_ next: Vault) {
        let changed = vault.book != next.book || vault.routes != next.routes || vault.drive != next.drive
        let sessionChanged = vault.session != next.session
        let indexChanged = vault.preferences.spotlight != next.preferences.spotlight
        if changed { generation += 1 }
        vault = next
        if changed || indexChanged { searchIndex.refresh(next) }
        if changed { alerts.refresh(next) }
        if sessionChanged { stalledSession = nil; scheduleFocus() }
    }

    @discardableResult
    func change(_ body: (inout Vault) throws -> Void) -> Bool {
        transaction(body)
    }

    private func transaction(bookValidated: Bool = false, _ body: (inout Vault) throws -> Void) -> Bool {
        do {
            guard !busyWriting else { throw ZenError("Finishing a save. Try that change again in a moment.") }
            var candidate = vault
            try body(&candidate)
            guard candidate != vault else { return true }
            let edited = candidate.book != book
            if edited { try vault.checkMoves(to: candidate.book) }
            try commit(try candidate.checked(validatingBook: edited && !bookValidated))
            if edited {
                review = nil
                scheduleSync()
            }
            return true
        } catch {
            self.error = error.localizedDescription
            return false
        }
    }

    @discardableResult
    func edit(_ label: String, _ body: (inout Book) throws -> Void) -> Bool {
        let previous = revision
        let saved = transaction(bookValidated: true) { vault in
            let current = vault.book
            try vault.edit(label, action: body)
            guard !hasPlus, current != vault.book, let edit = vault.history.last else { return }
            // Only inspect changed rows. Existing children and automatically
            // generated repeat occurrences remain editable after cancellation.
            let successors = Set(edit.after.values.compactMap { $0.custom("zenNextID")?.integer })
            if edit.after.values.contains(where: { item in
                item.parent != nil && item.parent != edit.before[item.id]?.parent &&
                    !(edit.before[item.id] == nil && successors.contains(item.id))
            }) { throw ZenError("Adding subtasks requires Task Zen Plus. Your existing tasks are safe.") }
        }
        if saved && revision != previous { announceEdit(label) }
        return saved
    }

    private func announceEdit(_ label: String) {
        guard let edit = vault.history.last else { return }
        inform(label, undo: true)
        if edit.after.values.contains(where: { item in
            guard item.open, item.alertLead != nil, let when = item.alertInstant, when > Date.now else { return false }
            let old = edit.before[item.id]
            return old?.open != true || old?.alertInstant != when
        }) {
            if alerts.access == .off { inform("Saved · Enable notifications in Settings for alerts", undo: true) }
            else if alerts.access == .unknown { alerts.refresh(vault, request: true) }
        }
    }

    /// Reserve the same exclusive write window as sync. Validation, undo
    /// construction, encoding and disk I/O can take time on a full-size file.
    /// Once confirmed, finish even if the sheet is closed during the write.
    func importTasks(_ plan: TaskImport) async -> Bool {
        guard !working, !busyWriting, blocked == nil, review == nil else {
            error = "Finish saving, recovery or sync review before importing."
            return false
        }
        guard hasPlus || !plan.requiresPlus else {
            error = "Import as separate tasks or use Plus to add subtasks."
            return false
        }
        let label = plan.rows.count == 1 ? "Imported 1 task" : "Imported \(plan.rows.count) tasks"
        let snapshot = vault, repository = disk, current = revision
        busyWriting = true
        working = true
        defer {
            busyWriting = false
            working = false
            if queued || revision != current { queued = false; scheduleSync() }
        }
        do {
            let result = try await Task.detached(priority: .userInitiated) {
                var candidate = snapshot
                try candidate.edit(label) { try plan.insert(into: &$0, revision: current) }
                try snapshot.checkMoves(to: candidate.book)
                _ = try candidate.checked(validatingBook: false)
                return try Self.written(candidate, replacing: snapshot, on: repository)
            }.value
            publish(result)
            announceEdit(label)
            return true
        } catch {
            self.error = error.localizedDescription
            return false
        }
    }

    func undo() {
        if change({ try $0.undo() }) { inform("Undone") }
    }

    func preference<T>(_ key: WritableKeyPath<Preferences, T>, _ value: T) {
        change { $0.preferences[keyPath: key] = value }
    }

    func saveSnapshot() {
        do {
            guard let disk else { throw ZenError("The preview has no persistent workspace.") }
            try disk.persist(vault, snapshot: true)
            inform("Saved a local snapshot")
        } catch { self.error = error.localizedDescription }
    }

    func restore(previous: Bool) {
        guard !working, let disk else { return }
        do {
            let result = try disk.restore(previous: previous)
            review = nil
            syncProblem = nil
            syncMessage = nil
            blocked = nil
            vault = result
            stalledSession = nil
            scheduleFocus()
            generation += 1
            alerts.refresh(vault)
            searchIndex.refresh(vault, rebuild: true)
            inform("Restored locally. Sync is disconnected.")
        } catch { self.error = error.localizedDescription }
    }

    func setActive(_ active: Bool) {
        self.active = active
        scheduleFocus()
        if active {
            if blocked == nil { alerts.refresh(vault) }
            if searchIndex.problem != nil { searchIndex.refresh(vault, rebuild: true) }
            Task { await plus.refresh() }
            scheduleSync(delay: 0.3)
        } else { scheduled?.cancel() }
    }

    func scheduleSync(delay: Double = 1.2) {
        guard active, connected, review == nil, blocked == nil else { return }
        scheduled?.cancel()
        scheduled = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(delay)) }
            catch { return }
            guard let self, !Task.isCancelled, self.active else { return }
            await self.sync()
        }
    }

    private func scheduleFocus() {
        focusAlarm?.cancel()
        guard active, let session = vault.session, session.end != nil, stalledSession != session else { return }
        let seconds = session.left(at: .now)
        focusAlarm = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(seconds)) }
            catch { return }
            guard let self, self.active, self.vault.session == session else { return }
            self.pulse()
        }
    }

    func pulse() {
        if let session = vault.session, session.left(at: .now) == 0, !busyWriting, stalledSession != session {
            if change({ try $0.endFocus(record: true) }) { inform("Focus session complete") }
            else { stalledSession = session }  // Keep the session and avoid repeating an error on every tick.
        }
        if connected && active && !working && review == nil && Date.now.timeIntervalSince(lastAttempt) > 45 {
            scheduleSync(delay: 0)
        }
    }

    func connectFolder(_ url: URL) async {
        await run {
            guard self.vault.drive == nil else { throw ZenError("Disconnect the current folder before adding a different one.") }
            try await self.syncDrive(DriveConnection.make(for: url), initial: true)
        }
    }

    func connectList(_ list: ReminderList, project: String) async {
        await run {
            guard self.vault.unpairedProjects.contains(project) else {
                throw ZenError("Choose an available project before connecting Reminders.")
            }
            guard !list.id.isEmpty, !self.vault.routes.contains(where: { $0.id == list.id }) else {
                throw ZenError("Choose an available Reminders list.")
            }
            try await self.syncList(Route(id: list.id, name: list.name, project: project), initial: true)
        }
    }

    func disconnect(_ route: Route?) {
        guard !working else { return }
        if change({ state in
            if let route { state.routes.removeAll { $0.id == route.id } }
            else { state.drive = nil }
        }) {
            review = nil
            syncProblem = nil
            syncMessage = "Disconnected. Existing tasks were kept."
        }
    }

    func cancelReview() {
        if !working { review = nil }
    }

    func confirm(_ choices: [Int: Keep]) async {
        guard let pending = review else { return }
        await run {
            guard pending.local == self.book else { throw ZenError("Tasks changed. Review this sync again.") }
            self.review = nil
            switch pending.source {
            case .drive(let link, let files):
                let plan = try DrivePlan.make(base: link.baseline, local: self.book, remote: files.book, decisions: choices)
                try await self.saveDrive(link, files: files, plan: plan)
            case .list(let route, let rows):
                let plan = try ReminderPlan.make(book: self.book, route: route, rows: rows, choices: choices)
                try await self.saveList(plan, rows: rows)
            }
            self.queued = true
        }
    }

    func sync() async {
        guard connected, review == nil else { return }
        await run {
            if let link = self.vault.drive { try await self.syncDrive(link) }
            let beforeLists = self.book
            for route in self.vault.routes where !route.paused {
                guard self.review == nil else { return }
                try await self.syncList(route)
            }
            if beforeLists != self.book && self.review == nil, let link = self.vault.drive {
                try await self.syncDrive(link)
            }
        }
    }

    private func run(_ operation: () async throws -> Void) async {
        guard blocked == nil else { return }
        guard !isPreview else {
            syncProblem = "This preview uses temporary tasks. Open a saved workspace to connect a folder or list."
            return
        }
        guard !working else { queued = true; return }
        working = true
        let previous = generation
        defer {
            lastAttempt = .now
            working = false
            if queued { queued = false; scheduleSync() }
        }
        do {
            try await operation()
            syncProblem = nil
            if review == nil {
                syncMessage = previous == generation ? "Up to date" : "Sync complete"
            }
        } catch { syncProblem = error.localizedDescription }
    }

    private func syncDrive(_ link: DriveConnection, initial: Bool = false) async throws {
        let version = generation
        let local = book
        let (files, plan) = try await Task.detached(priority: .userInitiated) {
            let files = try link.coordinated(write: false) { try DriveFiles.read(at: $0) }
            return (files, try DrivePlan.make(base: link.baseline, local: local, remote: files.book))
        }.value
        guard generation == version else { queued = true; return }
        if initial || !plan.issues.isEmpty {
            review = SyncReview(source: .drive(link, files), local: local, newConnection: initial,
                                issues: plan.issues, received: plan.received, sent: plan.sent, linked: 0,
                                changes: SyncReview.drivePreview(local: local, remote: files.book, plan: plan))
        } else if plan.merged != local || plan.merged != link.baseline || !plan.updates.isEmpty {
            try await saveDrive(link, files: files, plan: plan)
        }
    }

    private func saveDrive(_ link: DriveConnection, files: DriveFiles, plan: DrivePlan) async throws {
        guard plan.issues.isEmpty else { throw ZenError("Resolve all folder conflicts before syncing.") }
        try vault.checkMoves(to: plan.merged)
        busyWriting = true
        defer { busyWriting = false }
        try await Task.detached(priority: .userInitiated) {
            let write = !plan.updates.isEmpty || !files.hasDirectory
            try link.coordinated(write: write) { url in
                if !write {
                    guard try DriveFiles.read(at: url).originals == files.originals else {
                        throw ZenError("The folder changed. Review this sync again.")
                    }
                } else { try files.apply(plan, at: url) }
            }
        }.value
        var next = vault
        next.book = plan.merged
        next.drive = link
        next.drive?.baseline = plan.merged
        next.drive?.lastSync = .now
        try commit(next)
    }

    private func syncList(_ route: Route, initial: Bool = false) async throws {
        let version = generation
        let rows = try await reminders.read(route)
        guard version == generation else { queued = true; return }
        let plan = try ReminderPlan.make(book: book, route: route, rows: rows)
        if initial || !plan.issues.isEmpty {
            review = SyncReview(source: .list(route, rows), local: book, newConnection: initial,
                                issues: plan.issues, received: plan.received, sent: plan.sent, linked: plan.linked,
                                changes: SyncReview.reminderPreview(local: book, route: route, plan: plan))
        } else if !plan.operations.isEmpty || plan.merged != book || plan.route != route {
            try await saveList(plan, rows: rows)
        }
    }

    private func saveList(_ plan: ReminderPlan, rows: [RemoteRow]) async throws {
        let version = generation
        busyWriting = true
        defer { busyWriting = false }
        let applied = try await reminders.apply(plan, expecting: rows) { self.generation == version }
        var next = vault
        next.book = applied.merged
        next.routes.removeAll { $0.id == plan.route.id }
        next.routes.append(applied.route)
        try commit(try next.checked())
    }
}
