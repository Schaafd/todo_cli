import Foundation

/// Project text outside task rows stays with the project, including unknown YAML
/// fields and code samples. Only a project that actually changed is rewritten.
struct ProjectPage: Codable, Equatable, Identifiable, Sendable {
    var id: String
    var label: String
    var preface: String
    var archived: Bool

    init(_ name: String, label: String? = nil) {
        id = name
        self.label = label?.nonempty ?? name.displayName
        preface = ""
        archived = false
    }

    func markdown(_ tasks: [Item]) throws -> String {
        let name = try id.checkedProject()
        var header = preface
        if header.isEmpty {
            func quoted(_ text: String) throws -> String {
                String(decoding: try JSONEncoder().encode(text), as: UTF8.self)
            }
            header = "---\nname: \(try quoted(name))\ndisplay_name: \(try quoted(label))\n---\n\n# \(label)"
        }
        var blocks = [header]
        let sorted = tasks.sorted { $0.id < $1.id }
        for (title, rows) in [
            ("Pinned", sorted.filter { !$0.done && $0.pinned }),
            ("Active", sorted.filter { !$0.done && !$0.pinned }),
            ("Completed", sorted.filter(\.done))
        ] where !rows.isEmpty {
            blocks.append("## \(title) Tasks\n\n" + (try rows.map(Markdown.line)).joined(separator: "\n"))
        }
        return blocks.joined(separator: "\n\n") + "\n"
    }
}

enum Markdown {
    private static let idPattern = try! NSRegularExpression(pattern: #"<!--\s*id\s*:\s*(\d+)\s*-->"#)
    private static let tokenPattern = try! NSRegularExpression(
        pattern: #"(?<!\S)(?:[@+&*][\w.-]+|ctx:[\w.-]+|[%][\w:-]+|[!^]\d{4}-\d\d-\d\d|~(?:low|medium|high|critical)|\[PINNED\]|\(waiting: [^)]+\)|\(parent: \d+\))(?=\s|$)"#
    )
    private static let marker = "<!-- todo:"
    static let contexts: Set<String> = ["home", "office", "work", "computer", "phone", "online", "errands"]

    static func line(_ item: Item) throws -> String {
        let task = try item.checked()
        let title = task.title.replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<!--", with: "&lt;!--")
        var parts = ["- [\(task.status.mark)]", title, "<!-- id:\(task.id) -->"]
        var meta = task.meta
        for (key, prefix) in [("tags", "@"), ("context", "ctx:"), ("assignees", "+"), ("stakeholders", "&")] {
            let values = task.strings(key)
            if !values.isEmpty && values.allSatisfy({ !$0.isEmpty && $0.range(of: #"[^\w.-]"#, options: .regularExpression) == nil }) {
                parts += values.map { prefix + $0 }
                meta[key] = nil
            }
        }
        if let due = task.due { parts.append("!" + due) }
        if let start = task.day("start_date") { parts.append("^" + start) }
        for (key, prefix) in [("effort", "*"), ("recurrence", "%")] {
            let token = prefix + task.text(key)
            let range = NSRange(token.startIndex..., in: token)
            if tokenPattern.firstMatch(in: token, range: range)?.range == range {
                parts.append(token)
                meta[key] = nil
            }
        }
        if task.priority != .medium { parts.append("~" + task.priority.rawValue) }
        if task.pinned { parts.append("[PINNED]") }
        if let id = task.parent { parts.append("(parent: \(id))") }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        let text = String(decoding: try encoder.encode(meta), as: UTF8.self)
            .replacingOccurrences(of: "<", with: #"\u003c"#)
            .replacingOccurrences(of: ">", with: #"\u003e"#)
        parts.append(marker + text + " -->")
        return parts.joined(separator: " ")
    }

    static func read(_ content: String, project name: String, fallback: Date = Date(timeIntervalSince1970: 0))
        throws -> (ProjectPage, [Item]) {
        guard try name.checkedProject() == name else { throw ZenError("Invalid project filename.") }
        let raw = content.replacingOccurrences(of: "\r\n", with: "\n")
        var lines = raw.components(separatedBy: "\n")[...]
        var page = ProjectPage(name)
        var prose = [String]()
        if lines.first?.trimmed == "---" {
            lines.removeFirst()
            guard let end = lines.firstIndex(where: { $0 == "---" || $0 == "..." }) else {
                throw ZenError("Unclosed project header in \(name).md.")
            }
            for line in lines[..<end] {
                if line.hasPrefix("name:"), let value = try yamlValue(line), value != name {
                    throw ZenError("\(name).md declares a different project. Fix the name before syncing.")
                }
                if line.hasPrefix("display_name:"), let label = try yamlValue(line) { page.label = label }
                if line.lowercased() == "archived: true" { page.archived = true }
            }
            prose = ["---"] + Array(lines[...end])
            lines = lines.dropFirst(end - lines.startIndex + 1)
        }
        var rows: [Item] = []
        let ns = raw as NSString
        var next = idPattern.matches(in: raw, range: NSRange(location: 0, length: ns.length))
            .compactMap { Int(ns.substring(with: $0.range(at: 1))) }.max() ?? 0
        var fence: String?
        var followsTask = false
        var seen = Set<Int>()
        for line in lines {
            let trimmed = line.trimmed
            if let active = fence {
                if trimmed.hasPrefix(active), trimmed.allSatisfy({ $0 == active.first }) { fence = nil }
                prose.append(line)
                continue
            }
            if trimmed.hasPrefix("~~~") || trimmed.hasPrefix(String(repeating: "\u{60}", count: 3)) {
                fence = String(trimmed.prefix(3))
                prose.append(line)
                followsTask = false
                continue
            }
            if followsTask && line.hasPrefix("  - ") {
                detail(String(line.dropFirst(4)), to: &rows[rows.count - 1])
                continue
            }
            followsTask = false
            guard line.hasPrefix("- ["), line.dropFirst(4).hasPrefix("]"),
                  line.dropFirst(5).first?.isWhitespace == true,
                  let status = StateOfTask.allCases.first(where: { $0.mark == line.dropFirst(3).prefix(1).lowercased() }) else {
                if !["## Pinned Tasks", "## Active Tasks", "## Completed Tasks"].contains(line) { prose.append(line) }
                continue
            }
            let body = String(line.dropFirst(5)).trimmed
            var task = try parse(body, project: name, next: &next, fallback: fallback)
            task.status = status
            if task.done {
                task.meta["progress"] = nil
                if task.meta["completed_date"] == nil { task.meta["completed_date"] = .text(Day.stamp(fallback)) }
            } else {
                task.meta["completed_date"] = nil
                task.meta["completed_by"] = nil
            }
            guard seen.insert(task.id).inserted else { throw ZenError("Duplicate #\(task.id) in \(name).md.") }
            rows.append(task)
            followsTask = true
        }
        guard fence == nil else { throw ZenError("Close the code block in \(name).md before editing.") }
        while prose.last?.trimmed.isEmpty == true { prose.removeLast() }
        page.preface = prose.joined(separator: "\n")
        return (page, try rows.map { try $0.checked() })
    }

    private static func yamlValue(_ line: String) throws -> String? {
        let value = String(line.drop(while: { $0 != ":" }).dropFirst()).trimmed
        if value.hasPrefix("\"") { return try JSONDecoder().decode(String.self, from: Data(value.utf8)) }
        if value.hasPrefix("'") && value.hasSuffix("'") {
            return String(value.dropFirst().dropLast()).replacingOccurrences(of: "''", with: "'").nonempty
        }
        if ["null", "~", ""].contains(value) { return nil }
        return value.components(separatedBy: " #").first
    }

    private static func parse(_ body: String, project: String, next: inout Int, fallback: Date) throws -> Item {
        var source = body
        let payload = body.range(of: marker)
        let legacy = payload == nil
        var fields: [String: Value] = [:]
        if let range = payload {
            guard body.hasSuffix("-->") else { throw ZenError("Incomplete task metadata in \(project).md.") }
            let json = body[range.upperBound...].dropLast(3)
            fields = try JSONDecoder().decode([String: Value].self, from: Data(json.utf8))
            source = String(body[..<range.lowerBound])
        }
        let ns = source as NSString
        var title = ""
        let range = NSRange(location: 0, length: ns.length)
        let id: Int
        if let boundary = idPattern.matches(in: source, range: range).last {
            guard let parsed = Int(ns.substring(with: boundary.range(at: 1))) else { throw ZenError("Task ID too large.") }
            id = parsed
            if legacy {
                source = idPattern.stringByReplacingMatches(in: source, range: range, withTemplate: "")
            } else {
                title = ns.substring(to: boundary.range.location).trimmed
                    .replacingOccurrences(of: "&lt;!--", with: "<!--")
                    .replacingOccurrences(of: "&amp;", with: "&")
                source = ns.substring(from: NSMaxRange(boundary.range))
            }
        } else {
            guard legacy, next < Int.max - 1 else { throw ZenError("Bad or missing task ID in \(project).md.") }
            next += 1
            id = next
        }
        var task = Item(title, id: id, project: project, now: fallback)
        task.meta.merge(fields) { _, current in current }
        let dates = ["!": "due_date", "^": "start_date"]
        for key in dates.values { task.meta[key] = nil }
        let tokens = source as NSString
        var tail = ""
        var cursor = 0
        for match in tokenPattern.matches(in: source, range: NSRange(location: 0, length: tokens.length)) {
            tail += tokens.substring(with: NSRange(location: cursor, length: match.range.location - cursor))
            let token = tokens.substring(with: match.range)
            let prefix = String(token.prefix(1))
            let value = String(token.dropFirst())
            if let key = dates[prefix] {
                guard Day.date(value) != nil else { throw ZenError("Invalid date on #\(id).") }
                if fields[key]?.string.map({ String($0.prefix(10)) }) == value { task.meta[key] = fields[key] }
                else { task.setDay(key, value) }
            } else if token == "[PINNED]" { task.pinned = true }
            else if prefix == "~" { task.priority = Priority(rawValue: value) ?? .medium }
            else if prefix == "*" { task.setText("effort", value) }
            else if prefix == "%" { task.recurrence = value }
            else if token.hasPrefix("(parent: ") { task.parent = Int(token.dropFirst(9).dropLast()) }
            else if token.hasPrefix("(waiting: ") {
                task.setStrings("waiting_for", token.dropFirst(10).dropLast().split(separator: ",").map { String($0).trimmed })
            } else {
                let context = token.hasPrefix("ctx:") || (legacy && prefix == "@" && contexts.contains(value))
                let key = context ? "context" : prefix == "+" ? "assignees" : prefix == "&" ? "stakeholders" : "tags"
                task.setStrings(key, task.strings(key) + [token.hasPrefix("ctx:") ? String(token.dropFirst(4)) : value])
            }
            cursor = NSMaxRange(match.range)
        }
        tail += tokens.substring(from: cursor)
        let extra = tail.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        task.title = [title, extra].filter { !$0.isEmpty }.joined(separator: " ")
        return task
    }

    private static func detail(_ line: String, to task: inout Item) {
        let parts = line.components(separatedBy: ": ")
        let value = parts.dropFirst().joined(separator: ": ")
        switch parts.first {
        case "Note": task.notes.append(value)
        case "URL": task.setText("url", value)
        case "Files": task.setStrings("files", value.components(separatedBy: ", "))
        case "Estimate", "Time spent":
            if let minutes = Int(value.trimmingCharacters(in: CharacterSet(charactersIn: "m"))) {
                task.meta[parts.first == "Estimate" ? "time_estimate" : "time_spent"] = .int(minutes)
            }
        case "Progress":
            if let n = Double(value.trimmingCharacters(in: CharacterSet(charactersIn: "%"))) { task.progress = n / 100 }
        default:
            task.setText("description", [task.text("description"), line].filter { !$0.isEmpty }.joined(separator: "\n"))
        }
    }
}
