import Foundation

enum Lens: Int, CaseIterable, Codable, Identifiable, Sendable {
    case open = 1, today, overdue, pinned, week, undated, inProgress, blocked, done, archived, cancelled, everything

    var id: Int { rawValue }
    static let dashboard = Array(allCases.prefix(9))

    var title: String {
        switch self {
        case .open: return "All open"
        case .today: return "Today"
        case .overdue: return "Overdue"
        case .pinned: return "Pinned"
        case .week: return "Next 7 days"
        case .undated: return "No date"
        case .inProgress: return "In progress"
        case .blocked: return "Blocked"
        case .done: return "Completed"
        case .archived: return "Archived"
        case .cancelled: return "Cancelled"
        case .everything: return "All tasks"
        }
    }
    var icon: String {
        switch self {
        case .open: return "circle.grid.2x2"
        case .today: return "sun.max"
        case .overdue: return "clock.badge.exclamationmark"
        case .pinned: return "pin"
        case .week: return "calendar"
        case .undated: return "tray"
        case .inProgress: return "circle.lefthalf.filled"
        case .blocked: return "hand.raised"
        case .done: return "checkmark.circle"
        case .archived: return "archivebox"
        case .cancelled: return "xmark.circle"
        case .everything: return "square.stack.3d.up"
        }
    }

    static func including(_ item: Item, on today: String, through end: String) -> [Lens] {
        if item.archived { return [.everything, .archived] }
        if item.done { return [.everything, .done] }
        if item.status == .cancelled { return [.everything, .cancelled] }

        var views: [Lens] = [.everything, .open]
        if item.pinned { views.append(.pinned) }
        if item.status == .inProgress { views.append(.inProgress) }
        if item.status == .blocked { views.append(.blocked) }
        if let due = item.due {
            if due == today { views.append(.today) }
            else if due < today { views.append(.overdue) }
            else if due <= end { views.append(.week) }
        } else { views.append(.undated) }
        return views
    }
}

enum Order: String, CaseIterable, Codable, Sendable {
    case agenda, priority, id, title, manual
    var label: String { self == .id ? "ID" : rawValue.capitalized }
    var next: Self { Self.allCases[(Self.allCases.firstIndex(of: self)! + 1) % Self.allCases.count] }

    func sorted(_ rows: [Item]) -> [Item] {
        if self == .manual {
            var ranked: [(item: Item, rank: Int)] = rows.map { ($0, $0.manualRank) }
            ranked.sort { a, b in
                if a.rank != b.rank { return a.rank < b.rank }
                return a.item.id < b.item.id
            }
            return ranked.map(\.item)
        }
        if self == .agenda {
            // Decode each stored timestamp once instead of several times per comparison.
            return rows.map { (item: $0, due: $0.due ?? "~", time: $0.clock ?? "~") }.sorted { a, b in
                if a.item.pinned != b.item.pinned { return a.item.pinned }
                if a.due != b.due { return a.due < b.due }
                if a.time != b.time { return a.time < b.time }
                return Order.priority.precedes(a.item, b.item)
            }.map(\.item)
        } else { return rows.sorted(by: precedes) }
    }

    /// A check-off usually reinserts just one row for the duration of the
    /// strike. Reuse the sorted agenda and decode dates only along the search
    /// path. In Today the completed row may already be in its final slot.
    func including(_ item: Item, in rows: [Item]) -> [Item] {
        var low = 0, high = rows.count
        while low < high {
            let mid = low + (high - low) / 2
            if precedes(rows[mid], item) { low = mid + 1 }
            else { high = mid }
        }
        if low < rows.count, rows[low].id == item.id { return rows }
        var result = rows
        result.insert(item, at: low)
        return result
    }

    private func precedes(_ a: Item, _ b: Item) -> Bool {
        switch self {
        case .agenda:
            if a.pinned != b.pinned { return a.pinned }
            if a.due != b.due { return (a.due ?? "~") < (b.due ?? "~") }
            if a.clock != b.clock { return (a.clock ?? "~") < (b.clock ?? "~") }
            fallthrough
        case .priority:
            if a.priority != b.priority { return a.priority.rank < b.priority.rank }
        case .title:
            let comparison = a.title.localizedStandardCompare(b.title)
            if comparison != .orderedSame { return comparison == .orderedAscending }
        case .manual:
            if a.manualRank != b.manualRank { return a.manualRank < b.manualRank }
        case .id: break
        }
        return a.id < b.id
    }
}

/// The list and the search sheet use the same cache key. An edit or a sync
/// changes the revision, even if the search text hasn't changed.
struct AgendaRequest: Equatable, Sendable {
    let revision: Int
    let lens: Lens
    let project: String?
    let order: Order
    let query: String
    let date: Date
    let today: String
    var board = false
    var keepCompletedToday = false

    func resolve(in book: Book) -> AgendaResult {
        let agenda = Agenda(book, lens: lens, project: project, order: order, query: query, now: date, board: board,
                            keepCompletedToday: keepCompletedToday)
        return AgendaResult(request: self, agenda: agenda)
    }
}

struct AgendaResult: Sendable {
    let request: AgendaRequest
    let agenda: Agenda
}

/// Serial work off the main actor. A fast typist can cancel a pending search
/// or supersede an in-flight one without accumulating concurrent scans.
actor AgendaSearch {
    func results(for request: AgendaRequest, in book: Book) async throws -> AgendaResult {
        if !request.query.isEmpty && book.items.count > 500 {
            try await Task.sleep(for: .milliseconds(85))
        }
        try Task.checkCancellation()
        let result = request.resolve(in: book)
        try Task.checkCancellation()
        return result
    }
}

/// One pass per change, with no file or calendar access in the row views.
struct Agenda: Sendable {
    var rows: [Item] = []
    var counts: [Lens: Int] = [:]
    var projectCounts: [String: Int] = [:]
    var children: [Int: [Item]] = [:]
    var columns: [StateOfTask: [Item]] = [:]
    var problem: String?
    var today: String
    var minutes = 0
    var spent = 0
    var completedToday = 0
    // A timed deferral may expire while a cached is:active search is open.
    private(set) var nextDeferral = Date.distantFuture
    private(set) var listDone = 0
    private(set) var showsListProgress = false
    private var visibleCompletions = 0
    var listTotal: Int { listDone + rows.count - visibleCompletions }
    var listProgress: Double { Double(listDone) / Double(max(1, listTotal)) }
    var weekly = Array(repeating: 0, count: 7)
    var open: Int { counts[.open, default: 0] }
    var done: Int { counts[.done, default: 0] }
    var progress: Double { Double(done) / Double(max(open + done, 1)) }

    init(_ book: Book, lens: Lens, project: String?, order: Order, query: String, now: Date = .now,
         board: Bool = false, keepCompletedToday: Bool = false) {
        today = Day.key(now)
        showsListProgress = !board && query.isEmpty && [.open, .today, .pinned, .week, .undated].contains(lens)
        let end = Day.shift(7, from: now)
        let days = (-6...0).map { Day.shift($0, from: now) }
        let matches: (Item) -> Bool
        do { matches = try Query.compile(query, now: now) }
        catch {
            problem = error.localizedDescription
            matches = { _ in false }
        }
        for task in book.items.values {
            if task.open {
                projectCounts[task.project, default: 0] += 1
                if let stamp = task.meta["defer_until"]?.string, let wake = Day.instant(stamp),
                   wake > now && wake < nextDeferral { nextDeferral = wake }
            }
            if let project, task.project != project { continue }
            if let id = task.parent { children[id, default: []].append(task) }
            let views = Lens.including(task, on: today, through: end)
            for view in views { counts[view, default: 0] += 1 }
            if task.open { minutes += task.estimate ?? 0 }
            if !task.archived { spent += task.spent }
            // A completion belongs to the local day it happened, regardless
            // of when the task was due or which client marked it complete.
            var keep = false
            if task.done && !task.archived, let date = Day.instant(task.text("completed_date")),
               let index = days.firstIndex(of: Day.key(date)) {
                weekly[index] += 1
                if index == 6 {
                    completedToday += 1
                    keep = lens == .today && keepCompletedToday
                }
            }
            if showsListProgress && task.done && !task.archived {
                switch lens {
                case .open: listDone += 1
                case .pinned where task.pinned: listDone += 1
                case .today where task.due == today || keep: listDone += 1
                case .undated where task.due == nil: listDone += 1
                case .week where (task.due ?? "") > today && (task.due ?? "~") <= end: listDone += 1
                default: break
                }
            }
            let included = keep || views.contains(lens) || (board && lens.includesClosedCard(task, today: today, through: end))
            if included && matches(task) {
                if keep && showsListProgress { visibleCompletions += 1 }
                rows.append(task)
            }
        }
        rows = (board ? Order.manual : order).sorted(rows)
        if board {
            // Keyboard navigation follows the same column order as touch.
            columns = Dictionary(grouping: rows, by: \.status)
            rows = StateOfTask.columns.flatMap { columns[$0, default: []] }
        }
    }
}
