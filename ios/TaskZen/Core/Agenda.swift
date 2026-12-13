import Foundation

enum Lens: Int, CaseIterable, Codable, Identifiable {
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

    func matches(_ item: Item, on day: String, through end: String) -> Bool {
        switch self {
        case .open: return item.open
        case .today: return item.open && item.due == day
        case .overdue: return item.open && (item.due ?? "~") < day
        case .pinned: return item.open && item.pinned
        case .week: return item.open && (item.due ?? "") > day && (item.due ?? "~") <= end
        case .undated: return item.open && item.due == nil
        case .inProgress: return item.open && item.status == .inProgress
        case .blocked: return item.open && item.status == .blocked
        case .done: return !item.archived && item.done
        case .archived: return item.archived
        case .cancelled: return !item.archived && item.status == .cancelled
        case .everything: return true
        }
    }
}

enum Order: String, CaseIterable, Codable {
    case agenda, priority, id, title
    var label: String { self == .id ? "ID" : rawValue.capitalized }
    var next: Self { Self.allCases[(Self.allCases.firstIndex(of: self)! + 1) % Self.allCases.count] }

    func precedes(_ a: Item, _ b: Item) -> Bool {
        switch self {
        case .agenda:
            if a.pinned != b.pinned { return a.pinned }
            if a.due != b.due { return (a.due ?? "~") < (b.due ?? "~") }
            fallthrough
        case .priority:
            if a.priority != b.priority { return a.priority.rank < b.priority.rank }
        case .title:
            let comparison = a.title.localizedStandardCompare(b.title)
            if comparison != .orderedSame { return comparison == .orderedAscending }
        case .id: break
        }
        return a.id < b.id
    }
}

/// One pass per change, with no file or calendar access in the row views.
struct Agenda {
    var rows: [Item] = []
    var counts: [Lens: Int] = [:]
    var projectCounts: [String: Int] = [:]
    var problem: String?
    var today: String
    var minutes = 0
    var spent = 0
    var completedToday = 0
    var weekly = Array(repeating: 0, count: 7)
    var open: Int { counts[.open, default: 0] }
    var done: Int { counts[.done, default: 0] }
    var progress: Double { Double(done) / Double(max(open + done, 1)) }

    init(_ book: Book, lens: Lens, project: String?, order: Order, query: String, now: Date = .now) {
        today = Day.key(now)
        let end = Day.shift(7, from: now)
        let days = (-6...0).map { Day.shift($0, from: now) }
        let matches: (Item) -> Bool
        do { matches = try Query.compile(query, now: now) }
        catch {
            problem = error.localizedDescription
            matches = { _ in false }
        }
        for task in book.items.values {
            if task.open { projectCounts[task.project, default: 0] += 1 }
            if let project, task.project != project { continue }
            for filter in Lens.allCases where filter.matches(task, on: today, through: end) {
                counts[filter, default: 0] += 1
            }
            if task.open { minutes += task.estimate ?? 0 }
            if !task.archived { spent += task.spent }
            if task.done && !task.archived, let date = Day.instant(task.text("completed_date")),
               let index = days.firstIndex(of: Day.key(date)) {
                weekly[index] += 1
                if index == 6 { completedToday += 1 }
            }
            if lens.matches(task, on: today, through: end) && matches(task) { rows.append(task) }
        }
        rows.sort(by: order.precedes)
    }
}
