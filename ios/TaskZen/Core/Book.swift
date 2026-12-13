import Foundation

/// The undo log records just the affected rows. A sync or a later edit can
/// invalidate a specific reversal, never overwrite somebody else's change.
struct Edit: Codable, Equatable, Sendable {
    let label: String
    let before: [Int: Item]
    let after: [Int: Item]
    let addedProjects: [String: ProjectPage]

    init(_ label: String, from old: Book, to new: Book) {
        self.label = label
        before = old.items.filter { new.items[$0.key] != $0.value }
        after = new.items.filter { old.items[$0.key] != $0.value }
        addedProjects = new.pages.filter { old.pages[$0.key] == nil }
    }

    var empty: Bool { before.isEmpty && after.isEmpty && addedProjects.isEmpty }

    func reversing(_ current: Book) throws -> Book {
        var result = current
        for key in Set(before.keys).union(after.keys) {
            var expected = after[key]
            var restore = before[key]
            // Pairing after an edit only attaches an opaque sync key. Preserve
            // the new key across undo, but still refuse to undo any newer edit.
            for field in ["zenReminder", "zenUseDescription"] {
                if let link = current.items[key]?.custom(field), expected?.custom(field) == nil {
                    expected?.setCustom(field, link)
                    restore?.setCustom(field, link)
                }
            }
            guard current.items[key] == expected else {
                throw ZenError("Task #\(key) changed since that action. Reload and review it before undoing.")
            }
            result.items[key] = restore
        }
        for (name, page) in addedProjects where !result.items.values.contains(where: { $0.project == name }) {
            // A completed Drive sync gives the page a Markdown preface.
            // Keep a synced empty page so an undo can't delete a shared file.
            if current.pages[name] == page { result.pages[name] = nil }
        }
        return try result.validated()
    }
}

struct Book: Equatable, Codable, Sendable {
    var items: [Int: Item] = [:]
    var pages: [String: ProjectPage] = [:]
    var highWater = 0

    var next: Int { highWater + 1 }
    var projectNames: [String] {
        pages.keys.sorted { $0.localizedStandardCompare($1) == .orderedAscending }
    }
    var byProject: [String: [Item]] { Dictionary(grouping: items.values, by: \.project) }

    func label(_ name: String) -> String { pages[name]?.label ?? name.displayName }

    mutating func addProject(_ name: String) throws {
        let key = try name.checkedProject()
        if pages[key] == nil {
            if let original = pages.keys.first(where: { $0.caseInsensitiveCompare(key) == .orderedSame }) {
                throw ZenError("A project named \(original) already exists. Use that spelling.")
            }
            pages[key] = ProjectPage(key)
        }
    }

    mutating func ingest(_ page: ProjectPage, rows: [Item]) throws {
        guard pages[page.id] == nil else { throw ZenError("Duplicate project \(page.id).") }
        try addProject(page.id)
        pages[page.id] = page
        for item in rows {
            guard items[item.id] == nil, item.project == page.id else {
                throw ZenError("More than one task has #\(item.id). Repair duplicate IDs in the CLI and retry.")
            }
            items[item.id] = item
            highWater = max(highWater, item.id)
        }
    }

    func validated() throws -> Book {
        var keys = Set<String>()
        for (name, page) in pages {
            guard try name.checkedProject() == name, name == page.id, keys.insert(name.lowercased()).inserted else {
                throw ZenError("Project names must be unique, even on a case-insensitive disk.")
            }
        }
        guard highWater >= 0 && highWater < Int.max else { throw ZenError("Invalid task counter.") }
        for (id, task) in items {
            guard task.id == id, id <= highWater, pages[task.project] != nil else {
                throw ZenError("Missing project or mismatched ID for #\(id).")
            }
            _ = try task.checked()
            if let parent = task.parent, items[parent]?.project != task.project {
                throw ZenError("The parent of #\(task.id) must be in the same project.")
            }
            for dependency in task.requirements where items[dependency]?.blocks.contains(id) != true {
                throw ZenError("Check the dependency between #\(id) and #\(dependency) before saving.")
            }
            for target in task.blocks where items[target]?.requirements.contains(id) != true {
                throw ZenError("Check the dependency between #\(target) and #\(id) before saving.")
            }
        }
        try rejectCycles(parent: true)
        try rejectCycles(parent: false)
        return self
    }

    private func rejectCycles(parent: Bool) throws {
        // Use an explicit stack so a deeply nested project can't overflow the call stack.
        var finished = Set<Int>()
        for key in items.keys where !finished.contains(key) {
            var path = Set<Int>()
            var stack = [(key, false)]
            while let (id, leaving) = stack.popLast() {
                if leaving {
                    path.remove(id)
                    finished.insert(id)
                } else if let task = items[id], !finished.contains(id) {
                    guard path.insert(id).inserted else {
                        throw ZenError("This would create a \(parent ? "subtask" : "dependency") loop at #\(id).")
                    }
                    stack.append((id, true))
                    let links = parent ? (task.parent.map { [$0] } ?? []) : task.requirements
                    for next in links { stack.append((next, false)) }
                }
            }
        }
    }

    func item(_ id: Int) throws -> Item {
        guard let task = items[id] else { throw ZenError("Task #\(id) could not be found.") }
        return task
    }

    func children(of id: Int) -> [Item] { items.values.filter { $0.parent == id }.sorted { $0.id < $1.id } }

    func descendants(of id: Int) -> Set<Int> {
        let children = Dictionary(grouping: items.values.filter { $0.parent != nil }, by: { $0.parent! })
        var pending = [id]
        var result = Set<Int>()
        while let key = pending.popLast() {
            for row in children[key] ?? [] where result.insert(row.id).inserted { pending.append(row.id) }
        }
        return result
    }

    /// Mutate a candidate Book, then call validated() before committing it.
    /// This allows parent and child edits to be saved as one operation.
    mutating func save(_ input: Item, now: Date = .now) throws {
        var task = try input.checked()
        try addProject(task.project)
        let old = items[task.id]
        if task == old { return }
        let id = task.id
        if let old, old.project != task.project {
            for child in descendants(of: id) {
                items[child]?.project = task.project
                items[child]?.touch(now)
            }
            if let parent = task.parent, items[parent]?.project != task.project { task.parent = nil }
        }
        if let old, old.custom("zenReminder") != nil, !old.text("description").isEmpty,
           task.text("description").isEmpty, !task.notes.isEmpty {
            task.setCustom("zenUseDescription", .flag(true))
        }
        task.touch(now)
        let before = Set(old?.requirements ?? [])
        let after = Set(task.requirements)
        guard !after.contains(id), after.count == task.requirements.count else {
            throw ZenError("Each dependency must be a different task.")
        }
        for key in before.subtracting(after) {
            items[key]?.blocks.removeAll { $0 == id }
            items[key]?.touch(now)
        }
        for key in after.subtracting(before) {
            guard items[key] != nil else { throw ZenError("No task has ID #\(key).") }
            if items[key]?.blocks.contains(id) == false { items[key]?.blocks.append(id) }
            items[key]?.touch(now)
        }
        task.blocks = items[id]?.blocks ?? []
        items[id] = task
        highWater = max(highWater, id)
        if task.done && old?.done != true { try advance(task, now: now) }
    }

    mutating func toggle(_ id: Int, now: Date = .now) throws {
        var task = try item(id)
        task.setStatus(task.done ? .pending : .completed, now: now)
        try save(task, now: now)
    }

    mutating func delete(_ id: Int) throws {
        let task = try item(id)
        guard task.requirements.isEmpty && task.blocks.isEmpty else {
            throw ZenError("Remove dependency links before deleting #\(id).")
        }
        guard children(of: id).isEmpty else {
            throw ZenError("Move or delete subtasks before deleting their parent.")
        }
        items[id] = nil
    }

    mutating func advance(_ previous: Item, now: Date) throws {
        guard !previous.recurrence.isEmpty, previous.meta["parent_recurring_id"] == nil,
              previous.meta["recurring_template"] != .flag(true), !previous.archived,
              previous.custom("zenNextID") == nil, previous.custom("zenManagedRepeat") == .flag(true),
              let day = RepeatRule.next(previous.recurrence, after: previous.due.flatMap(Day.date) ?? now) else { return }
        var successor = previous
        successor.id = next
        successor.setStatus(.pending, now: now)
        successor.spent = 0
        successor.requirements = []
        successor.blocks = []
        successor.meta["created"] = .text(Day.stamp(now))
        successor.meta["recurrence_count"] = .int(min(1_000_000, previous.meta["recurrence_count"]?.integer ?? 0) + 1)
        if let old = previous.due.flatMap(Day.date), let new = Day.date(day) {
            let gap = Day.calendar.dateComponents([.day], from: old, to: new).day ?? 0
            for key in ["start_date", "scheduled_date", "defer_until"] {
                if let first = previous.day(key).flatMap(Day.date) { successor.setDay(key, Day.shift(gap, from: first)) }
            }
        }
        successor.due = day
        successor.setCustom("zenReminder", nil)
        items[previous.id]?.setCustom("zenNextID", .int(successor.id))
        try save(successor, now: now)
    }
}

extension Item {
    func custom(_ key: String) -> Value? { meta["custom_fields"]?.fields[key] }
    mutating func setCustom(_ key: String, _ value: Value?) {
        var fields = meta["custom_fields"]?.fields ?? [:]
        fields[key] = value
        meta["custom_fields"] = fields.isEmpty ? nil : .object(fields)
    }
}

enum RepeatRule {
    static let choices = ["daily", "weekdays", "weekly", "monthly", "yearly"]
    static func next(_ rule: String, after date: Date) -> String? {
        switch rule.lowercased() {
        case "daily": return Day.shift(1, from: date)
        case "weekdays":
            let weekday = Day.calendar.component(.weekday, from: date)
            return Day.shift(weekday == 6 ? 3 : weekday == 7 ? 2 : 1, from: date)
        case "weekly": return Day.shift(7, from: date)
        case "monthly": return Day.calendar.date(byAdding: .month, value: 1, to: date).map(Day.key)
        case "yearly": return Day.calendar.date(byAdding: .year, value: 1, to: date).map(Day.key)
        default:
            if rule.hasPrefix("weekly:") { return Day.natural(String(rule.dropFirst(7)), now: date) }
            return nil
        }
    }
}
