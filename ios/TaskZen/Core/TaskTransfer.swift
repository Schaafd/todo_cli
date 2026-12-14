import Foundation

enum TaskFileFormat: String, Sendable, CaseIterable, Identifiable {
    case csv, json, markdown = "md", text = "txt", calendar = "ics"

    var id: String { rawValue }
    var title: String {
        switch self {
        case .csv: return "CSV"
        case .json: return "JSON"
        case .markdown: return "Markdown"
        case .text: return "Plain text"
        case .calendar: return "iCalendar tasks"
        }
    }

    var detail: String {
        switch self {
        case .csv: return "For spreadsheets. Includes dates, alerts, notes and links between tasks."
        case .json: return "For Task Zen and the CLI. Keeps the most detail, including repeat settings and manual order."
        case .markdown: return "A checklist grouped by project, with Task Zen details in comments."
        case .text: return "A simple checklist. Only titles and status travel."
        case .calendar: return "For apps that read VTODO. Includes due dates, times and supported reminders. Repeats become individual tasks."
        }
    }

    init(filename: String) throws {
        switch (filename as NSString).pathExtension.lowercased() {
        case "tsv": self = .csv
        case "markdown": self = .markdown
        case "ical": self = .calendar
        case let ext:
            guard let format = Self(rawValue: ext) else {
                throw ZenError("Choose a CSV, JSON, Markdown, plain text or iCalendar task file.")
            }
            self = format
        }
    }
}

enum TaskTransfer {
    // Reading a file never grants access to a folder, an account or a sync
    // connection. Only portable task fields travel, even in JSON and Markdown.
    static let byteLimit = 10 * 1_024 * 1_024
    static let rowLimit = 10_000
    static let tooLarge = ZenError("Choose a file up to 10 MB with at most 10,000 tasks. Split larger lists by project.")
    static let textKeys = ["description", "location", "url", "effort", "energy_level", "recurrence",
                           "created_by", "completed_by", "delegated_to"]
    static let arrayKeys = ["notes", "tags", "context", "assignees", "stakeholders", "waiting_for"]
    static let dateKeys = ["created", "modified", "completed_date", "due_date", "start_date",
                           "scheduled_date", "defer_until", "next_due"]
    static let metaKeys = Set(textKeys + arrayKeys + dateKeys +
                              ["time_estimate", "time_spent", "progress", "archived", "depends_on", "blocks",
                               "parent_recurring_id", "recurring_template", "recurrence_count"])
    static let allowedCustom: Set<String> = ["zenDueTime", "zenAlertMinutes", "zenOrder", "zenManagedRepeat",
                                             "zenUseDescription", "zenNextID"]

    static func portable(_ input: Item) -> Item {
        var item = input
        item.meta = input.meta.filter { metaKeys.contains($0.key) && $0.value != .null }
        let fields = input.meta["custom_fields"]?.fields.filter { allowedCustom.contains($0.key) } ?? [:]
        if !fields.isEmpty { item.meta["custom_fields"] = .object(fields) }
        return item
    }

    static func encode(_ source: [Item], as format: TaskFileFormat, now: Date = .now) throws -> Data {
        guard !source.isEmpty else { throw ZenError("There are no tasks in this selection.") }
        guard source.count <= rowLimit else { throw tooLarge }
        let rows = source.map(portable)
        let data: Data
        switch format {
        case .csv:
            data = try TaskCSV.write(rows)
        case .json:
            let list = rows.map { Value.object(fields(of: $0)) }
            let result: [String: Value] = ["export_format": .text("json"), "export_timestamp": .text(Day.stamp(now)),
                                           "todos_count": .int(rows.count), "todos": .list(list)]
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys, .prettyPrinted, .withoutEscapingSlashes]
            data = try encoder.encode(result)
        case .markdown:
            var lines = ["# Task Zen"]
            for (project, tasks) in Dictionary(grouping: rows, by: \.project).sorted(by: { $0.key < $1.key }) {
                lines += ["", "## " + project, ""]
                lines += try tasks.map(Markdown.line)
            }
            data = Data((lines.joined(separator: "\n") + "\n").utf8)
        case .text:
            data = Data(rows.map { "[\($0.status.mark)] \($0.title)\n" }.joined().utf8)
        case .calendar:
            data = try TaskCalendar.write(rows, now: now)
        }
        guard data.count <= byteLimit else { throw tooLarge }
        return data
    }

    static func fields(of task: Item) -> [String: Value] {
        var fields = task.meta
        fields["id"] = .int(task.id)
        fields["text"] = .text(task.title)
        fields["project"] = .text(task.project)
        fields["status"] = .text(task.status.rawValue)
        fields["completed"] = .flag(task.done)
        fields["pinned"] = .flag(task.pinned)
        fields["priority"] = .text(task.priority.rawValue)
        fields["parent_id"] = task.parent.map(Value.int)
        return fields
    }

    static func read(_ data: Data, filename: String, now: Date = .now) throws -> [Item] {
        guard data.count <= byteLimit else { throw tooLarge }
        let format = try TaskFileFormat(filename: filename)
        guard var source = String(data: data, encoding: .utf8), !source.utf8.contains(0) else {
            throw ZenError("Save the task file as UTF-8 text and try again.")
        }
        if source.first == "\u{FEFF}" { source.removeFirst() }
        let rows: [Item]
        switch format {
        case .csv:
            rows = try TaskCSV.read(source, tabSeparated: filename.lowercased().hasSuffix(".tsv"), now: now)
        case .json:
            guard let document = try? JSONDecoder().decode(Value.self, from: Data(source.utf8)) else {
                throw ZenError("This JSON could not be read. Check the quotes, brackets and commas.")
            }
            let value = document.fields["todos"] ?? document.fields["tasks"] ?? document
            guard case let .list(records) = value else {
                throw ZenError("Use a JSON array of tasks or an object with a tasks or todos array.")
            }
            guard records.count <= rowLimit else { throw tooLarge }
            rows = try TaskFields.parse(records.map { row in
                if let text = row.string { return ["text": .text(text)] }
                return row.fields
            }, now: now)
        case .text, .markdown:
            rows = try checklist(source, markdown: format == .markdown, now: now)
        case .calendar:
            rows = try TaskCalendar.read(source, now: now)
        }
        guard rows.count <= rowLimit else { throw tooLarge }
        guard !rows.isEmpty else { throw ZenError("No tasks found. Check the file format and try again.") }
        guard Set(rows.map(\.id)).count == rows.count else { throw ZenError("Each task in the file needs a unique ID.") }
        return try rows.map { try TaskFields.validated(portable($0)) }
    }

    private static func checklist(_ input: String, markdown: Bool, now: Date) throws -> [Item] {
        let source = input.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
        // Native project documents have a single front matter header and may
        // include examples of checklists in the project description.
        if markdown, source.hasPrefix("---\n"), let project = try Markdown.declaredProject(in: source) {
            return try Markdown.read(source, project: project, fallback: now).1
        }
        if markdown, source.hasPrefix("# Task Zen\n"), source.contains("<!-- todo:") {
            var result: [Item] = []
            var project = "inbox"
            var lines: [String] = []
            func flush() throws {
                guard !lines.isEmpty else { return }
                result += try Markdown.read(lines.joined(separator: "\n"), project: project, fallback: now).1
                lines.removeAll()
            }
            for line in source.split(separator: "\n") {
                if line.hasPrefix("## ") {
                    try flush()
                    project = try String(line.dropFirst(3)).checkedProject()
                } else if line.hasPrefix("- [") { lines.append(String(line)) }
            }
            try flush()
            return result
        }

        // Plain checklists are literal. Never reinterpret @names, dates or
        // hashtags in someone's prose as capture commands.
        var project = "inbox"
        var rows: [Item] = []
        var ancestors: [(depth: Int, id: Int)] = []
        var fence: String?
        let cli = markdown && source.hasPrefix("# Todo Export\n")
        let priorities: [Character: Priority] = ["🔥": .critical, "❗": .high, "📋": .medium, "📝": .low]
        for raw in source.split(separator: "\n", omittingEmptySubsequences: false) {
            var line = String(raw).trimmed
            if line.isEmpty { continue }
            if markdown {
                if let marker = fence {
                    if line.hasPrefix(marker) { fence = nil }
                    continue
                }
                if line.hasPrefix("~~~") || line.hasPrefix(String(repeating: "\u{60}", count: 3)) {
                    fence = String(line.prefix(3))
                    continue
                }
                if line.hasPrefix("## ") {
                    project = try String(line.dropFirst(3)).checkedProject()
                    ancestors.removeAll()
                    continue
                }
            }
            if ["- ", "* ", "+ ", "• "].contains(String(line.prefix(2))) { line = String(line.dropFirst(2)).trimmed }
            var status = StateOfTask.pending
            if let choice = StateOfTask.allCases.first(where: { line.prefix(4).lowercased() == "[\($0.mark)] " }) {
                status = choice
                line = String(line.dropFirst(4))
            } else if line.hasPrefix("☑") || line.hasPrefix("☐") || line.hasPrefix("☑️") {
                status = line.hasPrefix("☐") ? .pending : .completed
                line = String(line.dropFirst()).trimmed
            } else if markdown { continue }
            var task = Item("", id: rows.count + 1, project: project, now: now)
            if cli, let mark = line.first, let priority = priorities[mark] {
                task.priority = priority
                line = String(line.dropFirst()).trimmed
                var tags: [String] = []
                while let last = line.lastIndex(of: " "), line[line.index(after: last)...].hasPrefix("#") {
                    tags.append(String(line[last...].dropFirst(2)))
                    line.removeSubrange(last...)
                }
                task.setStrings("tags", tags.reversed())
                if let range = line.range(of: " (due: ", options: .backwards), line.hasSuffix(")") {
                    let day = String(line[range.upperBound...].dropLast())
                    if Day.valid(day) { task.due = day; line.removeSubrange(range.lowerBound...) }
                }
            }
            task.title = try line.checkedTitle()
            task.status = status
            if markdown {
                let depth = raw.prefix(while: \.isWhitespace).count
                while let last = ancestors.last, last.depth >= depth { ancestors.removeLast() }
                task.parent = ancestors.last?.id
                ancestors.append((depth, task.id))
            }
            rows.append(task)
            guard rows.count <= rowLimit else { throw tooLarge }
        }
        if fence != nil { throw ZenError("Close the Markdown code block before importing.") }
        return rows
    }
}
