import Foundation

enum Keep: String, Codable, Equatable, Sendable {
    case here, there, both
}

struct Disagreement: Equatable, Identifiable, Sendable {
    let id: Int
    var here: Item?
    var there: Item?
    var fields: [String]
    var allowsRemote = true

    struct Difference: Identifiable {
        let id: String
        let here: String
        let there: String
    }

    /// Show the full impact of choosing a version, including independent
    /// edits that would otherwise disappear behind a conflict on one field.
    func differences(inDrive: Bool) -> [Difference] {
        guard let here, let there else { return [] }
        var rows = [Difference]()
        func compare(_ name: String, _ phone: String, _ other: String) {
            if phone != other { rows.append(Difference(id: name, here: phone, there: other)) }
        }
        compare("Title", here.title, there.title)
        compare("Priority", here.priority.label, there.priority.label)
        guard inDrive else {
            compare("Notes", ReminderFields(here).body, ReminderFields(there).body)
            compare("Due day", here.due ?? "", there.due ?? "")
            compare("Time", here.clock ?? "", there.clock ?? "")
            compare("Reminder", here.alertLead?.title ?? "", there.alertLead?.title ?? "")
            compare("Completed", here.done ? "Yes" : "No", there.done ? "Yes" : "No")
            return rows
        }
        compare("Project", here.project, there.project)
        compare("Status", here.status.label, there.status.label)
        compare("Pinned", here.pinned ? "Yes" : "No", there.pinned ? "Yes" : "No")
        compare("Parent", here.parent.map(String.init) ?? "", there.parent.map(String.init) ?? "")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        func display(_ value: Value?) -> String {
            guard let value else { return "" }
            if let text = value.string { return text }
            guard let data = try? encoder.encode(value) else { return "Unreadable value" }
            return String(decoding: data, as: UTF8.self)
        }
        for key in Set(here.meta.keys).union(there.meta.keys).sorted() where here.meta[key] != there.meta[key] {
            compare(key.displayName, display(here.meta[key]), display(there.meta[key]))
        }
        return rows
    }

    var canDuplicate: Bool {
        guard let here, let there else { return false }
        return [here, there].allSatisfy {
            $0.parent == nil && $0.requirements.isEmpty && $0.blocks.isEmpty && $0.custom("zenReminder") == nil
        }
    }
}

/// Shared by Markdown and EventKit. Modification times alone never settle a conflict.
struct Reconcile {
    var collisions = [String]()

    mutating func field<T: Equatable>(_ name: String, _ original: T, _ here: T, _ there: T) -> T {
        if here == there || original == there { return here }
        if original == here { return there }
        collisions.append(name)
        return here
    }

    mutating func item(_ old: Item, _ here: Item, _ there: Item, now: Date) -> Item {
        var result = here
        result.title = field("Title", old.title, here.title, there.title)
        result.project = field("Project", old.project, here.project, there.project)
        result.status = field("Status", old.status, here.status, there.status)
        result.pinned = field("Pin", old.pinned, here.pinned, there.pinned)
        result.priority = field("Priority", old.priority, here.priority, there.priority)
        result.parent = field("Parent", old.parent, here.parent, there.parent)
        let keys = Set(here.meta.keys).union(there.meta.keys).union(old.meta.keys)
        for key in keys.sorted() where key != "modified" {
            if key == "custom_fields", [old, here, there].allSatisfy({ task in
                guard let value = task.meta[key] else { return true }
                if case .object = value { return true }
                return false
            }) {
                // A reminder identity, an unrelated CLI field and a time edit
                // can arrive together. Merge each key against the shared base.
                let names = Set([old, here, there].flatMap { $0.meta[key]?.fields.keys.map { $0 } ?? [] })
                for name in names.sorted() {
                    result.setCustom(name, field(name, old.custom(name), here.custom(name), there.custom(name)))
                }
            } else if key == "completed_date", here.done && there.done {
                result.meta[key] = here.meta[key] ?? there.meta[key]
            } else {
                result.meta[key] = field(key.displayName, old.meta[key], here.meta[key], there.meta[key])
            }
        }
        if result.due == nil && result.custom("zenDueTime") != nil ||
            result.clock == nil && result.custom("zenAlertMinutes") != nil {
            collisions.append("Schedule")
        }
        if !result.done {
            result.meta["completed_date"] = nil
            result.meta["completed_by"] = nil
        } else { result.meta["progress"] = nil }
        var other = there
        other.meta["modified"] = here.meta["modified"]
        if result == other { return there }
        if result != here { result.touch(now) }
        return result
    }
}

struct DrivePlan: Sendable {
    var merged: Book
    var issues: [Disagreement] = []
    var updates: [String: Data] = [:]
    var received = 0
    var sent = 0

    static func make(base: Book, local: Book, remote: Book, decisions: [Int: Keep] = [:],
                     now: Date = .now) throws -> DrivePlan {
        // An unavailable provider or an incomplete directory listing is not a deletion.
        for name in base.pages.keys where remote.pages[name] == nil {
            throw ZenError("Can’t find \(name).md. Wait for iCloud Drive or restore the file. No projects were removed.")
        }
        var result = DrivePlan(merged: local)
        result.merged.highWater = max(base.highWater, local.highWater, remote.highWater)
        result.merged.pages.merge(remote.pages) { _, page in page }
        let keys = Set(local.items.keys).union(remote.items.keys).union(base.items.keys)
        for id in keys.sorted() {
            let here = local.items[id], there = remote.items[id], original = base.items[id]
            var problem = Reconcile()
            var chosen: Item?
            if here == there {
                chosen = here
            } else if original != nil, let here, let there,
                      !Day.sameInstant(here.text("created"), there.text("created")) {
                // The CLI may allocate a deleted task's number again. Never
                // attach the previous task's edits to a new task with that ID.
                problem.collisions = ["Task ID reused"]
            } else if there == original {
                chosen = here
            } else if there == nil {
                problem.collisions = ["Missing from Drive"]
            } else if here == original {
                chosen = there
            } else if let original, let here, let there {
                chosen = problem.item(original, here, there, now: now)
            } else {
                problem.collisions = [here == nil ? "Deleted here and edited on Drive" : "Same ID in two workspaces"]
            }
            if !problem.collisions.isEmpty {
                let issue = Disagreement(id: id, here: here, there: there, fields: problem.collisions)
                switch decisions[id] {
                case .here: chosen = here
                case .there: chosen = there
                case .both where issue.canDuplicate && local.children(of: id).isEmpty && remote.children(of: id).isEmpty:
                    chosen = there
                    if var copy = here {
                        copy.id = result.merged.next
                        guard copy.id < Int.max else { throw ZenError("No task IDs remain. Renumber the workspace before keeping both.") }
                        result.merged.highWater = copy.id
                        result.merged.items[copy.id] = copy
                        result.sent += 1
                    }
                default:
                    result.issues.append(issue)
                    continue
                }
            }
            if chosen != here { result.received += 1 }
            if chosen != there { result.sent += 1 }
            result.merged.items[id] = chosen
        }
        guard result.issues.isEmpty else { return result }

        // A task completed in the desktop TUI bypasses Book.toggle. Advance
        // only a known, open Task Zen recurrence that just became complete.
        // Wait until all IDs are assigned so new CLI tasks cannot be replaced.
        for id in keys.sorted() {
            guard let task = result.merged.items[id], task.done,
                  task.custom("zenManagedRepeat") == .flag(true), task.custom("zenNextID") == nil,
                  let previous = base.items[id], previous.open,
                  Day.sameInstant(previous.text("created"), task.text("created")) else { continue }
            let count = result.merged.items.count
            try result.merged.advance(task, now: now)
            if result.merged.items.count > count {
                result.sent += 1
                if task == remote.items[id] { result.sent += 1 }
            }
        }

        _ = try result.merged.validated()
        let localGroups = result.merged.byProject, remoteGroups = remote.byProject
        for (name, page) in result.merged.pages {
            let tasks = localGroups[name] ?? []
            if remote.pages[name] != nil && tasks.count == remoteGroups[name, default: []].count
                && tasks.allSatisfy({ remote.items[$0.id] == $0 }) { continue }
            let text = try page.markdown(tasks, updatingStatsAt: now)
            // Read our own output before replacing an external file. Stop if
            // any extension data, project name, date or relationship would be lost.
            let (normalized, rows) = try Markdown.read(text, project: name)
            guard rows.count == tasks.count && rows.allSatisfy({ result.merged.items[$0.id] == $0 }) else {
                throw ZenError("Couldn’t verify \(name).md. Original files are unchanged.")
            }
            result.merged.pages[name] = normalized
            result.updates[name] = Data(text.utf8)
        }
        return result
    }
}
