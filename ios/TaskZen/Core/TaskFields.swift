import Foundation

/// One validator for JSON and spreadsheets. Values from an exported file
/// are untrusted. Only fields Task Zen understands can reach the workspace.
struct TaskFields {
    private var fields: [String: Value] = [:]

    static func header(_ name: String) -> String {
        let key = name.trimmed.lowercased().replacingOccurrences(of: " ", with: "_")
            .replacingOccurrences(of: "-", with: "_")
        switch key {
        case "title", "task", "name", "content": return "text"
        case "is_completed", "done", "is_done": return "completed"
        case "due", "date", "deadline", "duedate": return "due_date"
        case "time", "duetime": return "due_time"
        case "reminder", "alert_minutes": return "reminder_minutes"
        case "completed_at", "completed_on": return "completed_date"
        case "list": return "project"
        case "labels": return "tags"
        case "note": return "notes"
        case "parent": return "parent_id"
        case "dependencies": return "depends_on"
        default: return key
        }
    }

    private init(_ row: [String: Value]) throws {
        for (name, value) in row where value != .null && value != .text("") {
            let key = Self.header(name)
            guard fields[key] == nil else { throw ZenError("Use only one column for \(key.displayName).") }
            fields[key] = value
        }
    }

    static func parse(_ records: [[String: Value]], now: Date) throws -> [Item] {
        guard records.count <= TaskTransfer.rowLimit else { throw TaskTransfer.tooLarge }
        var reserved = Set<Int>()
        var parsed: [(Int?, Self)] = []
        for (n, record) in records.enumerated() {
            do {
                let row = try Self(record)
                let id = try row.number("id")
                if let id {
                    guard reserved.insert(id).inserted else { throw ZenError("Duplicate ID #\(id).") }
                }
                parsed.append((id, row))
            } catch { throw ZenError("Task \(n + 1) · \(error.localizedDescription)") }
        }
        var next = 1
        return try parsed.enumerated().map { n, pair in
            let (key, row) = pair
            while reserved.contains(next) { next += 1 }
            let id = key ?? next
            if key == nil { next += 1 }
            do { return try row.item(id: id, now: now) }
            catch { throw ZenError("Task \(n + 1) · \(error.localizedDescription)") }
        }
    }

    private func string(_ key: String) throws -> String? {
        guard let value = fields[key] else { return nil }
        guard let result = value.string else { throw ZenError("Use text for \(key.displayName).") }
        return result
    }

    private func number(_ key: String) throws -> Int? {
        guard let value = fields[key] else { return nil }
        guard let result = value.integer ?? value.string.flatMap({ Int($0.trimmed) }) else {
            throw ZenError("Use a whole number for \(key.displayName).")
        }
        return result
    }

    private func flag(_ key: String) throws -> Bool? {
        guard let value = fields[key] else { return nil }
        if case let .flag(result) = value { return result }
        switch value.string?.trimmed.lowercased() ?? value.integer.map(String.init) {
        case "true", "yes", "1", "x", "done", "completed": return true
        case "false", "no", "0", "", "open", "pending": return false
        default: throw ZenError("Use true or false for \(key.displayName).")
        }
    }

    private func strings(_ key: String) throws -> [String] {
        guard let value = fields[key] else { return [] }
        if case let .list(list) = value {
            guard list.allSatisfy({ $0.string != nil }) else { throw ZenError("Use a list of text for \(key.displayName).") }
            return list.compactMap(\.string)
        }
        let text = try string(key) ?? ""
        if text.hasPrefix("["), let list = try? JSONDecoder().decode([String].self, from: Data(text.utf8)) { return list }
        if key == "notes" { return [text] }
        return text.split { $0 == ";" || $0 == "," }.map { String($0).trimmed }.filter { !$0.isEmpty }
    }

    private func item(id: Int, now: Date) throws -> Item {
        guard let title = try string("text") else { throw ZenError("Include a title or text column for every task.") }
        var item = Item(title, id: id, project: try string("project")?.trimmed.nonempty ?? "inbox", now: now)
        if let status = try string("status") {
            let name = Self.header(status)
            switch name {
            case "to_do", "todo", "needs_action", "open": item.status = .pending
            case "in_process", "doing": item.status = .inProgress
            case "canceled": item.status = .cancelled
            default:
                guard let choice = StateOfTask(rawValue: name) else { throw ZenError("Check the status.") }
                item.status = choice
            }
        }
        if let completed = try flag("completed") {
            guard fields["status"] == nil || item.done == completed else {
                throw ZenError("Status and Completed disagree.")
            }
            if completed { item.status = .completed }
        } else if fields["status"] == nil && fields["completed_date"] != nil {
            item.status = .completed
        }
        if let priority = try string("priority") {
            guard let choice = Priority.parse(priority.trimmed) else {
                throw ZenError("Use critical, high, medium, low or P1–P4 for priority.")
            }
            item.priority = choice
        }
        item.pinned = try flag("pinned") ?? false
        item.archived = try flag("archived") ?? false
        item.parent = try number("parent_id")
        let spent = try number("time_spent") ?? 0
        guard spent >= 0 else { throw ZenError("Time spent cannot be negative.") }
        item.spent = spent
        item.estimate = try number("time_estimate")
        if let value = fields["progress"] {
            let n: Double?
            if case let .number(number) = value { n = NSDecimalNumber(decimal: number).doubleValue }
            else { n = value.string.flatMap(Double.init) }
            guard let progress = n, (0...1).contains(progress) else { throw ZenError("Progress must be from 0 to 1.") }
            if !item.done { item.progress = progress }
        }
        for name in TaskTransfer.textKeys { if let value = try string(name) { item.setText(name, value) } }
        for name in TaskTransfer.arrayKeys { item.setStrings(name, try strings(name)) }
        for key in TaskTransfer.dateKeys {
            guard let date = try string(key)?.trimmed.nonempty else { continue }
            let day = String(date.prefix(10))
            guard Day.valid(day) else { throw ZenError("Use YYYY-MM-DD or an ISO timestamp for \(key.displayName).") }
            if key == "completed_date" && !item.done { throw ZenError("Only a completed task can have a completion date.") }
            if date == day {
                if ["created", "modified", "completed_date"].contains(key), let instant = Day.date(day) {
                    item.setText(key, Day.stamp(instant))
                } else { item.setDay(key, day) }
            } else if key == "due_date", date.count == 16, [" ", "T"].contains(String(date.dropFirst(10).prefix(1))),
                      WallClock.parts(String(date.suffix(5))) != nil {
                item.due = day
                item.clock = String(date.suffix(5))
            } else {
                guard Day.instant(date) != nil else { throw ZenError("Use an ISO timestamp with a time zone for \(key.displayName).") }
                item.setText(key, date)
            }
        }
        if let links = fields["depends_on"] {
            if case let .list(ids) = links {
                guard ids.allSatisfy({ $0.integer != nil }) else { throw ZenError("Dependencies must be task numbers.") }
                item.requirements = ids.compactMap(\.integer)
            } else {
                item.requirements = try strings("depends_on").map {
                    guard let id = Int($0) else { throw ZenError("Dependencies must be task numbers.") }
                    return id
                }
            }
        }
        for key in ["recurrence_count", "parent_recurring_id"] {
            if let n = try number(key) {
                guard (0..<Int.max).contains(n) else { throw ZenError("Check \(key.displayName).") }
                item.meta[key] = .int(n)
            }
        }
        if try flag("recurring_template") == true { item.meta["recurring_template"] = .flag(true) }
        let custom = fields["custom_fields"]?.fields ?? [:]
        for (name, value) in custom where TaskTransfer.allowedCustom.contains(name) {
            item.setCustom(name, value)
        }
        if let clock = try string("due_time") { item.clock = clock.trimmed }
        if let lead = try number("reminder_minutes") { item.setCustom("zenAlertMinutes", .int(lead)) }
        return try Self.validated(item)
    }

    static func validated(_ task: Item) throws -> Item {
        let task = try task.checked()
        if task.custom("zenDueTime") != nil && task.clock == nil { throw ZenError("Use HH:mm with a due date.") }
        if task.custom("zenAlertMinutes") != nil && task.alertLead == nil {
            throw ZenError("Reminders need a time and a supported number of minutes before the task.")
        }
        if let value = task.meta["recurrence_count"], !(0...1_000_001).contains(value.integer ?? -1) {
            throw ZenError("Check the recurrence count.")
        }
        for field in [task.meta["parent_recurring_id"], task.custom("zenNextID")].compactMap({ $0 }) {
            guard let n = field.integer, n > 0 && n != task.id else { throw ZenError("Check the recurring task IDs.") }
        }
        guard (task.parent ?? 1) > 0, task.requirements.allSatisfy({ $0 > 0 }),
              Set(task.requirements).count == task.requirements.count else {
            throw ZenError("Check the parent and dependency IDs.")
        }
        return task
    }
}
