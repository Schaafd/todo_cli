import SwiftUI

struct Panel: Identifiable {
    enum Kind {
        case editor(Item?, Item?)
        case details(Int)
        case batch(CaptureKind, String)
        case plus(PlusFeature?)
        case files(TaskFilesView.Page)
        case siri, account
        case settings, sync, search, quick, command, focus, help, insights, sound, listening, project
    }
    let id = UUID()
    let kind: Kind
    init(_ kind: Kind) { self.kind = kind }
}

struct Pulse: Identifiable, Equatable {
    static let duration = 1.35
    let id = UUID()
    let point: CGPoint
    var amount = 0.0
}

@MainActor
final class Desk: ObservableObject {
    let library: Library
    let sound = Sound()
    let account: AppleAccount
    let dragSession = UUID()
    @Published var lens: Lens
    @Published var project: String?
    @Published var query = "" {
        didSet { if oldValue != query { clearFinishes() } }
    }
    @Published var selection: Int? {
        didSet {
            // VoiceOver and Switch Control can select a row without a touch
            // or key event. Reveal the new selection and inspector at once.
            if selection != oldValue && portalFrame != nil { endTransition() }
        }
    }
    @Published var panel: Panel?
    @Published var portal = false {
        didSet { if !portal { showProjects = false } }
    }
    @Published var showProjects = false
    @Published var keyboardSelection = false
    private var nextPanel: Panel.Kind?
    @Published var deletion: Item?
    @Published var pulse: Pulse?
    @Published var jump: Int?
    @Published var date = Date.now
    @Published var quoteOffset = 0
    @Published var sceneOrigin = UnitPoint.center
    let surface = PortalSurface()
    private(set) var portalFrame: UIImage?
    private var captureOnArrival = false
    #if DEBUG && targetEnvironment(simulator)
    private var sampleProgress: Double?
    #endif
    @Published var previousScene: Sanctuary?
    private var arrivedFrom: Sanctuary?
    @Published var reveal: Double = 1
    @Published var picking = false
    @Published var picked: Set<Int> = []
    var reduceMotion = false
    private(set) var passage = 0
    private var lastAgenda: AgendaResult?
    private struct Finish {
        let item: Item
        let column: StateOfTask
        let token: UUID
    }
    @Published private var finishes: [Int: Finish] = [:]

    init(_ library: Library) {
        self.library = library
        #if DEBUG && targetEnvironment(simulator)
        let testing = ProcessInfo.processInfo.arguments.contains("--zen-blank")
        #else
        let testing = false
        #endif
        account = AppleAccount(enabled: !library.isPreview && !testing)
        lens = library.settings.lastLens
        if let saved = library.settings.lastProject, library.book.pages[saved] != nil { project = saved }
        selection = agenda.rows.first?.id
    }

    func background(_ lens: Lens, project: String?) -> Sanctuary {
        if lens == self.lens && project == self.project { return scene }
        return library.settings.scene(for: project, lens: lens, plus: library.hasPlus, avoiding: scene)
    }
    var scene: Sanctuary {
        library.settings.scene(for: project, lens: lens, plus: library.hasPlus, avoiding: arrivedFrom)
    }
    // Include the old tint in the outgoing image. Otherwise the sheet of
    // color behind the rows changes before the water even lands.
    var surfaceScene: Sanctuary {
        if let previousScene, portalFrame == nil && reveal == 0 { return previousScene }
        return scene
    }
    var motion: PortalStyle { reduceMotion ? .off : (library.settings.portalStyle ?? .prism) }
    var pace: PortalPace { library.settings.portalPace ?? .natural }
    var revealStyle: PortalReveal { library.settings.portalReveal ?? .flow }
    // Animate edits on the list, never on individual inserted or removed
    // rows. A portal needs a complete destination image on the first frame.
    var taskEditAnimation: Animation? {
        guard previousScene == nil, motion != .off else { return nil }
        return .easeOut(duration: 0.12)
    }
    var board: Bool { library.hasPlus && library.settings.board == true }
    var terminal: Bool { library.settings.mode == .terminal }
    var currentName: String { project.map(library.book.label) ?? lens.title }
    var agenda: Agenda {
        let request = searchRequest(query, global: false)
        if let existing = cached(request) { return existing.agenda }
        let result = request.resolve(in: library.book)
        lastAgenda = result
        return result.agenda
    }

    func searchRequest(_ text: String, global: Bool) -> AgendaRequest {
        AgendaRequest(revision: library.revision, lens: global ? .everything : lens,
                      project: global ? nil : project, order: library.settings.order,
                      query: text.trimmed, date: date, today: Day.key(date), board: board,
                      keepCompletedToday: library.settings.keepCompletedToday == true)
    }

    func cached(_ request: AgendaRequest) -> AgendaResult? {
        lastAgenda?.request == request ? lastAgenda : nil
    }

    /// Keep the work done by the live preview. The first paint after dismissal
    /// can reuse the sorted rows without scanning the same book on the UI thread.
    func applySearch(_ result: AgendaResult, text: String, global: Bool) -> Bool {
        let current = searchRequest(text, global: global)
        guard current == result.request, result.agenda.problem == nil else { return false }
        lastAgenda = result
        choose(current.lens, project: current.project, filter: current.query)
        return true
    }

    func refreshDate(_ now: Date = .now) {
        guard now < date || Day.key(now) != Day.key(date) || agenda.nextDeferral <= now else { return }
        clearFinishes()
        date = now
        reconcileSelection()
    }

    func show(_ kind: Panel.Kind) { panel = Panel(kind) }

    func choose(_ view: Lens, project name: String? = nil, filter: String = "", origin: UnitPoint = .center) {
        let old = scene
        let traveling = project != name || lens != view || query != filter
        if project != name || lens != view { arrivedFrom = old }
        if traveling { clearFinishes() }
        keyboardSelection = false
        project = name
        lens = view
        query = filter
        picking = false
        picked = []
        selection = agenda.rows.first?.id
        jump = nil
        if portal { portal = false }
        transition(from: old, origin: origin, traveling: traveling)
    }

    func transition(from old: Sanctuary, origin: UnitPoint = .center, traveling: Bool = false) {
        sound.follow(scene, mix: library.settings.mix)
        guard motion.duration > 0 && (old != scene || traveling) else {
            endTransition()
            return
        }
        // First mount the destination on the old landscape. Otherwise a slow
        // transition could show the previous list or picker over new buttons.
        captureOnArrival = motion.warps && traveling && panel == nil && previousScene == nil && PortalRefraction.useShader
        portalFrame = nil
        passage &+= 1
        pulse = nil
        previousScene = old
        sceneOrigin = motion.focalPoint(origin)
        reveal = 0
    }

    // Start once the initial state has mounted. Never wait on an arbitrary
    // timer or let an older animation clear the next navigation.
    func playTransition(_ id: Int) {
        guard passage == id, previousScene != nil, reveal == 0 else { return }
        if captureOnArrival {
            captureOnArrival = false
            portalFrame = surface.snapshot()
        }
        #if DEBUG && targetEnvironment(simulator)
        if let point = sampleProgress, library.isPreview {
            sampleProgress = nil
            reveal = point
            return
        }
        #endif
        let curve = motion.animation(at: pace, reveal: revealStyle)
        withAnimation(curve, completionCriteria: .logicallyComplete) {
            reveal = 1
        } completion: { [weak self] in
            if self?.passage == id { self?.endTransition() }
        }
    }

    func endTransition() {
        passage &+= 1
        captureOnArrival = false
        portalFrame = nil
        if previousScene != nil { previousScene = nil }
        if reveal != 1 { reveal = 1 }
    }

    #if DEBUG && targetEnvironment(simulator)
    func previewPortal(at fraction: Double, switchLists: Bool = false) {
        guard library.isPreview, !reduceMotion else { return }
        sampleProgress = fraction
        if terminal || switchLists {
            // Switch actual rows in both directions and use the same scenery
            // rule as a real launch, including the user's chosen reveal.
            choose(lens == .today ? .open : .today)
            return
        }
        let old = scene
        // Exercise the same destination layout, capture and shader as a
        // normal switch. Only the animation clock is frozen for CI.
        library.change { $0.preferences.assign(.aurora, to: .list, project: project, lens: lens) }
        transition(from: old, traveling: true)
    }
    #endif

    func rotate(_ offset: Int) {
        let views = Lens.dashboard
        let index = views.firstIndex(of: lens) ?? 0
        choose(views[(index + offset + views.count) % views.count], project: project)
    }

    func selectFirst() {
        selection = agenda.rows.first?.id
        jump = selection
    }

    func move(_ delta: Int, absolute: Bool = false) {
        let rows = agenda.rows
        guard !rows.isEmpty else { selection = nil; return }
        let start = absolute ? 0 : rows.firstIndex(where: { $0.id == selection }) ?? 0
        let position = min(max(0, start + delta), rows.count - 1)
        keyboardSelection = true
        selection = rows[position].id
        jump = selection
    }

    func reconcileSelection() {
        if let project, library.book.pages[project] == nil { self.project = nil }
        if !agenda.rows.contains(where: { $0.id == selection }) { selection = agenda.rows.first?.id }
        picked.formIntersection(agenda.rows.map(\.id))
    }

    func toggleMode() {
        clearFinishes()
        if picking { picking = false; picked = [] }
        let before = library.settings.mode
        library.preference(\.mode, terminal ? .calm : .terminal)
        if before != library.settings.mode { transition(from: scene, traveling: true) }
        if selection == nil { selectFirst() }
    }

    func toggleBoard() {
        guard library.hasPlus else {
            if panel == nil { show(.plus(.boards)) } else { replacePanel(with: .plus(.boards)) }
            return
        }
        let previous = board
        library.preference(\.board, !previous)
        guard board != previous else { return }
        clearFinishes()
        picked = []
        picking = false
        reconcileSelection()
        jump = selection
        transition(from: scene, traveling: true)
    }

    func cycleSort() {
        guard !board else { library.inform("Drag cards or use Move up and Move down to sort"); return }
        let order = library.settings.order.next
        library.preference(\.order, order)
        selectFirst()
        library.inform("Sorted by \(order.label.lowercased())")
    }

    // Only the presentation lingers. Counts, shortcuts, sync, Undo and
    // keyboard selection all see the committed task immediately.
    func presentedRows(_ agenda: Agenda, column: StateOfTask? = nil) -> [Item] {
        let rows = column.map { agenda.columns[$0, default: []] } ?? agenda.rows
        guard !finishes.isEmpty else { return rows }
        let current = finishes.values.filter { library.book.items[$0.item.id] == $0.item }
        guard !current.isEmpty else { return rows }
        let held = current.filter { column == nil || $0.column == column }.map(\.item)
        if held.isEmpty && column != .completed { return rows }
        let order: Order = column == nil ? library.settings.order : .manual
        if held.count == 1, let item = held.first, column != nil || !board {
            return order.including(item, in: rows)
        }
        let ids = Set(current.map(\.item.id))
        let remaining = rows.filter { !ids.contains($0.id) }
        return held.isEmpty ? remaining : order.sorted(remaining + held)
    }

    func isFinishing(_ item: Item) -> Bool {
        item.done && finishes[item.id]?.item == item
    }

    func clearFinishes() {
        if !finishes.isEmpty { finishes = [:] }
    }

    func complete(_ previous: [Item] = [], at point: CGPoint? = nil) {
        if previousScene != nil { endTransition() }
        let token = UUID()
        let additions = previous.compactMap { original -> Finish? in
            guard !original.done, let task = library.book.items[original.id], task.done,
                  task.project == original.project, task.archived == original.archived else { return nil }
            return Finish(item: task, column: original.status, token: token)
        }
        if !additions.isEmpty {
            var next = finishes
            for entry in additions { next[entry.item.id] = entry }
            finishes = next
            Task { [weak self] in
                try? await Task.sleep(for: .milliseconds(1_250))
                guard let self, self.finishes.values.contains(where: { $0.token == token }) else { return }
                withAnimation(self.reduceMotion ? nil : .easeOut(duration: 0.22)) {
                    self.finishes = self.finishes.filter { $0.value.token != token }
                }
            }
        }
        sound.complete(library.settings)
        if library.settings.ripples && !reduceMotion {
            pulse = Pulse(point: point ?? .zero)
        }
    }

    func playPulse(_ id: UUID) {
        guard pulse?.id == id, pulse?.amount == 0 else { return }
        withAnimation(.linear(duration: Pulse.duration)) {
            pulse?.amount = 1
        } completion: { [weak self] in
            if self?.pulse?.id == id { self?.pulse = nil }
        }
    }

    func toggle(_ item: Item, at point: CGPoint? = nil) {
        let index = agenda.rows.firstIndex { $0.id == item.id }
        guard library.edit(item.done ? "Reopened" : "Completed", { book in
            guard book.items[item.id] == item else { throw ZenError("This task changed. Open it again.") }
            try book.toggle(item.id)
        }) else { return }
        if !item.done { complete(index == nil ? [] : [item], at: point) }
        else { finishes[item.id] = nil }
        if let index, !agenda.rows.isEmpty { selection = agenda.rows[min(index, agenda.rows.count - 1)].id }
        else { reconcileSelection() }
    }

    func pin(_ item: Item) {
        if library.edit(item.pinned ? "Unpinned" : "Pinned", { book in
            var draft = try book.item(item.id)
            draft.pinned.toggle()
            try book.save(draft)
        }) {
            selection = item.id
            reconcileSelection()
            jump = selection
        }
    }

    func remove(_ item: Item) {
        _ = library.edit("Deleted task") { book in
            guard book.items[item.id] == item else { throw ZenError("Task changed before deletion. Review it again.") }
            try book.delete(item.id)
        }
        reconcileSelection()
    }

    func add(_ item: Item) -> Bool {
        var saved = item
        saved.id = library.book.next
        if library.edit("Added to \(library.book.label(saved.project))", { book in try book.save(saved) }) {
            revealItem(saved.id)
            return true
        }
        return false
    }

    func addBatch(_ rows: [Item]) -> Bool {
        var first = library.book.next
        let steps = rows.contains { $0.parent != nil }
        let label = steps ? "Added task with \(rows.count - 1) steps" : "Added \(rows.count) tasks"
        if library.edit(label, { book in first = try book.insertBatch(rows) }) {
            revealItem(first)
            return true
        }
        return false
    }

    func revealItem(_ id: Int) {
        guard let item = library.book.items[id] else { return }
        if !agenda.rows.contains(where: { $0.id == id }) {
            choose(item.archived ? .archived : item.done ? .done : item.open ? .open : .cancelled, project: item.project)
        }
        selection = id
        jump = id
    }

    func draft(_ input: String, literal: Bool = false, fields: CommandFields = CommandFields()) throws -> Item {
        var item: Item
        let name = fields.project ?? project ?? "inbox"
        if literal { item = Item(try input.checkedTitle(), id: library.book.next, project: name) }
        else { item = try Capture.parse(input, id: library.book.next, project: name) }
        item.applyDefaults(for: lens, now: .now)
        return try fields.applying(to: item, editing: false)
    }

    func openEditor(_ item: Item? = nil) { show(.editor(item, nil)) }

    // Replacing a dismissed sheet on the next presentation cycle avoids
    // presenting a second controller while UIKit is dismissing the first.
    func replacePanel(with next: Panel.Kind) {
        nextPanel = next
        panel = nil
    }

    func panelClosed() {
        guard let next = nextPanel else { return }
        nextPanel = nil
        show(next)
    }

    func saveView() {
        guard library.settings.lastLens != lens || library.settings.lastProject != project else { return }
        library.change {
            $0.preferences.lastLens = lens
            $0.preferences.lastProject = project
        }
    }

    func key(_ press: KeyPress) -> KeyPress.Result {
        guard panel == nil, deletion == nil else { return .ignored }
        if previousScene != nil { endTransition() }
        let input = press.characters
        if press.key == .escape {
            if portal { portal = false }
            else if picking { picking = false; picked = [] }
            else if !query.isEmpty { query = ""; selectFirst() }
            else if project != nil { choose(.open) }
            else { return .ignored }
            return .handled
        }
        guard !portal else { return .ignored }
        if press.modifiers.contains(.command) || press.modifiers.contains(.control) {
            switch input.lowercased() {
            case "f": show(.search)
            case "z": library.undo()
            case "n": openEditor()
            case "k": show(.command)
            default: return .ignored
            }
            return .handled
        }
        // Some hardware keyboards send the unshifted character and a
        // modifier, others the composed punctuation.
        // Catalyst represents F1 as the Unicode function key, UIKit as a named key.
        if press.key.character == "\u{F704}" || input == UIKeyCommand.f1 ||
           (press.modifiers.contains(.shift) && input == "/") {
            show(.help)
            return .handled
        }
        if press.modifiers.contains(.shift) && input == ";" {
            show(.command)
            return .handled
        }
        if let value = Int(input), Lens.dashboard.contains(where: { $0.rawValue == value }), let lens = Lens(rawValue: value) {
            choose(lens, project: project)
            return .handled
        }
        if press.modifiers.contains(.shift), let id = selection, let item = library.book.items[id] {
            if board && (press.key == .leftArrow || press.key == .rightArrow) {
                shiftColumn(item, delta: press.key == .leftArrow ? -1 : 1)
                return .handled
            }
            if (board || library.settings.order == .manual) && (press.key == .upArrow || press.key == .downArrow) {
                reorder(item, down: press.key == .downArrow)
                return .handled
            }
        }
        switch press.key {
        case .upArrow, "k": move(-1)
        case .downArrow, "j": move(1)
        case .leftArrow, "h": rotate(-1)
        case .rightArrow, "l": rotate(1)
        case .home: move(0, absolute: true)
        case .end: move(agenda.rows.count, absolute: true)
        case .pageUp: move(-7)
        case .pageDown: move(7)
        default:
            switch input {
            case "g", "G": move(input == "G" || press.modifiers.contains(.shift) ? agenda.rows.count : 0, absolute: true)
            case "a", "A":
                if input == "A" || press.modifiers.contains(.shift) { show(.batch(.tasks, "")) }
                else { show(.quick) }
            case "n": openEditor()
            case "/": show(.search)
            case "u": library.undo()
            case "s": cycleSort()
            case "?": show(.help)
            case ":": show(.command)
            case "r": Task { await library.sync() }
            case "m": toggleMode()
            case "b": toggleBoard()
            case "v": portal = true
            case "q": if terminal { toggleMode() }
            default:
                guard let id = selection, let item = library.book.items[id] else { return .ignored }
                switch press.key {
                case "e", .return: openEditor(item)
                case "i": show(.details(id))
                case "p": pin(item)
                case .space, "x": toggle(item)
                case .delete, .deleteForward, "d": deletion = item
                default: return .ignored
                }
            }
        }
        return .handled
    }
}
