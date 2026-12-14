import Foundation

/// Leave unspecified fields alone. An explicit "--due none" clears the date
/// even when adding to Today.
struct CommandFields: Equatable {
    enum Setting: Equatable { case set(String), clear }
    enum Alert: Equatable { case set(AlertLead), clear }
    var title: String?
    var project: String?
    var fromProject: String?
    var priority: Priority?
    var due: Setting?
    var clock: Setting?
    var reminder: Alert?
    var tags: [String] = []
    var contexts: [String] = []
    var preview = false

    func applying(to original: Item, editing: Bool, now: Date = .now) throws -> Item {
        var task = original
        if let fromProject, original.project != fromProject { throw ZenError("No task #\(task.id) in \(fromProject).") }
        if editing {
            if let title { task.title = title }
            if let project { task.project = project }
        }
        if let priority { task.priority = priority }
        switch due {
        case .set(let day): task.due = day
        case .clear: task.due = nil
        case nil: break
        }
        switch clock {
        case .set(let key):
            guard due != .clear else { throw ZenError("A time needs a due date.") }
            if task.due == nil {
                let today = Day.key(now)
                task.due = (WallClock.date(key, on: today) ?? now) > now ? today : Day.shift(1, from: now)
            }
            let hadTime = task.clock != nil
            task.clock = key
            if !hadTime { task.alertLead = .onTime }
        case .clear: task.clock = nil
        case nil: break
        }
        switch reminder {
        case .set(let lead):
            guard task.clock != nil else { throw ZenError("Set a due time with --at before choosing a reminder.") }
            task.alertLead = lead
        case .clear: task.alertLead = nil
        case nil: break
        }
        for (key, values) in [("tags", tags), ("context", contexts)] where !values.isEmpty {
            var names = task.strings(key)
            for name in values where !names.contains(name) { names.append(name) }
            task.setStrings(key, names)
        }
        return try task.checked()
    }
}

enum ConsoleCommand: Equatable {
    case create(String, literal: Bool, fields: CommandFields = CommandFields())
    case lens(Lens, project: String? = nil, filter: String = "", order: Order? = nil)
    case action(String, Int?, scope: String? = nil)
    case update(Int, CommandFields)
    case search(String)
    case batch(CaptureKind, String)
    case global(String)

    static func parse(_ source: String, now: Date = .now) throws -> ConsoleCommand {
        var line = source.trimmed
        if line.hasPrefix(":") { line = String(line.dropFirst()).trimmed }
        if line.hasPrefix("todo ") { line = String(line.dropFirst(5)).trimmed }
        let head = line.prefix(while: { !$0.isWhitespace })
        let verb = head.lowercased()
        let tail = String(line.dropFirst(head.count)).trimmed
        let aliases = ["a": "add", "x": "done", "complete": "done", "ls": "list", "l": "list", "rm": "delete",
                       "find": "search", "s": "search", "e": "edit", "t": "today", "cd": "project",
                       "u": "undo", "?": "help", "--help": "help", "q": "calm", "r": "sync"]
        let op = aliases[verb] ?? verb
        if op == "batch" || op == "steps" {
            return .batch(op == "steps" ? .steps : .tasks, tail)
        }
        if op == "search" {
            // Let the query parser handle its own quoted phrases and operators.
            let filter = tail.replacingOccurrences(of: "“", with: "\"").replacingOccurrences(of: "”", with: "\"")
            if filter.count >= 2 && ((filter.first == "'" && filter.last == "'") ||
                                     (filter.first == "‘" && filter.last == "’")) {
                return .search(String(filter.dropFirst().dropLast()))
            }
            return .search(filter)
        }
        if tail.isEmpty {
            if let index = Int(op), let lens = Lens(rawValue: index) { return .lens(lens) }
            if ["help", "focus", "sync", "import", "export", "undo", "calm", "info", "projects", "sort", "sound", "music",
                "scene", "settings", "board", "boards", "siri", "spotlight", "account", "plus"].contains(op) {
                return .global(op)
            }
        }
        let views: [String: Lens] = ["list": .open, "open": .open, "today": .today,
                                    "overdue": .overdue, "pinned": .pinned, "week": .week, "upcoming": .week,
                                    "undated": .undated, "progress": .inProgress, "blocked": .blocked,
                                    "completed": .done, "archived": .archived, "cancelled": .cancelled, "all": .everything]
        if let view = views[op] {
            let args = try Arguments(tail, values: ["project", "tag", "priority", "sort", "status"],
                                     switches: ["all", "today", "overdue", "pinned", "priority-sort"])
            guard args.words.isEmpty else { throw ZenError("Try list -p studio or list --today.") }
            return try browse(view, args)
        }
        if op == "project" {
            let name = try Arguments(tail).words.joined(separator: " ")
            return .lens(.open, project: name.isEmpty || name == "~" ? nil : try name.checkedProject())
        }
        if op == "add" || op == "quick" {
            let args = try Arguments(tail, values: ["project", "priority", "due", "at", "remind", "tag", "context"],
                                     switches: ["dry-run"])
            let text = args.words.joined(separator: " ").trimmed
            guard !text.isEmpty else { throw ZenError("Give the task a title, like add Hike #weekend.") }
            var fields = try args.fields(now: now)
            fields.preview = args.has("dry-run")
            return .create(text, literal: op == "quick", fields: fields)
        }
        if ["done", "reopen", "pin", "show", "edit", "delete", "archive"].contains(op) {
            let args = try Arguments(tail, values: op == "edit"
                                     ? ["project", "priority", "due", "at", "remind", "text", "from-project"] : ["project"])
            if tail.isEmpty { return .action(op, nil) }
            guard let first = args.words.first, let id = Int(first), id > 0 else {
                throw ZenError("Use the task number, like \(op) 12.")
            }
            if op == "edit" {
                var fields = try args.fields(now: now)
                if args.words.count > 1 {
                    guard fields.title == nil else { throw ZenError("Give a title once, in the command or with --text.") }
                    fields.title = try args.words.dropFirst().joined(separator: " ").checkedTitle()
                }
                if fields != CommandFields(fromProject: fields.fromProject) { return .update(id, fields) }
                return .action(op, id, scope: fields.fromProject)
            }
            guard args.words.count == 1 else { throw ZenError("\(op) takes one task number.") }
            return .action(op, id, scope: try args["project"]?.checkedProject())
        }
        throw ZenError("Unknown command. Try add, done, show, edit, list or help.")
    }

    private static func browse(_ view: Lens, _ args: Arguments) throws -> ConsoleCommand {
        var lens = args.has("all") ? Lens.everything : view
        var terms: [String] = []
        let order = args["sort"] ?? (args.has("priority-sort") ? "priority" : nil)
        if let order, Order(rawValue: order) == nil { throw ZenError("Sort by agenda, priority, id, title or manual.") }
        if let status = args["status"] {
            guard let state = StateOfTask(rawValue: status) else { throw ZenError("Check the task status.") }
            if lens == .open { lens = .everything; terms.append("NOT is:archived") }
            terms.append("status:\(state.rawValue)")
        }
        if (args.has("overdue") || view == .overdue) && (args.has("today") || view == .today) {
            throw ZenError("Choose either today or overdue.")
        }
        for (key, option) in [("today", Lens.today), ("overdue", .overdue), ("pinned", .pinned)] where args.has(key) {
            if lens == .open { lens = option }
            else if lens != option { terms.append("is:\(key)") }
        }
        if let priority = try args.priority() { terms.append("priority:\(priority.rawValue)") }
        for tag in try args.names("tag") { terms.append("(tag:\(tag) OR context:\(tag))") }
        return .lens(lens, project: try args["project"]?.checkedProject(),
                     filter: terms.joined(separator: " "), order: order.flatMap(Order.init(rawValue:)))
    }
}

/// No shell expansion or execution. Parse flags before any edits so a typo
/// can't become a replacement title. Accept iOS smart quotes and dashes.
private struct Arguments {
    var words: [String] = []
    private var options: [String: [String]] = [:]
    subscript(_ key: String) -> String? { options[key]?.last }
    func has(_ key: String) -> Bool { options[key] != nil }

    init(_ source: String, values: Set<String> = [], switches: Set<String> = []) throws {
        let aliases = ["-p": "project", "-c": "context", "-t": "tag", "-a": "all", "--filter-priority": "priority"]
        var pending: String?
        var literal = false
        for (raw, quoted) in try Self.tokens(source) {
            let word = raw.hasPrefix("—") && raw.count > 1 ? "--" + String(raw.dropFirst()) : raw
            let flag = !quoted && !literal && word.hasPrefix("-") && word.count > 1
            if let key = pending {
                guard !flag, !raw.trimmed.isEmpty else { throw ZenError("Give --\(key) a value.") }
                options[key, default: []].append(raw)
                pending = nil
            } else if !flag { words.append(raw) }
            else if word == "--" { literal = true }
            else {
                let parts = word.split(separator: "=", maxSplits: 1, omittingEmptySubsequences: false)
                let name = String(parts[0])
                let key = aliases[name] ?? (name.hasPrefix("--") ? String(name.dropFirst(2)) : name)
                if switches.contains(key), parts.count == 1 { options[key] = ["true"] }
                else if values.contains(key) {
                    if parts.count == 1 { pending = key }
                    else {
                        let value = String(parts[1])
                        guard !value.trimmed.isEmpty else { throw ZenError("Give --\(key) a value.") }
                        options[key, default: []].append(value)
                    }
                } else { throw ZenError("Unknown option \(name). Put -- before a literal title.") }
            }
        }
        if let pending { throw ZenError("Give --\(pending) a value.") }
    }

    private static func tokens(_ source: String) throws -> [(String, Bool)] {
        let quotes: [Character: Character] = ["\"": "\"", "'": "'", "“": "”", "‘": "’"]
        var result: [(String, Bool)] = []
        var word = ""
        var quoted = false
        var closing: Character?
        var input = source.makeIterator()
        while let c = input.next() {
            if c == closing { closing = nil }
            else if let closing {
                if c == "\\", let next = input.next() {
                    if next != closing && next != "\\" { word.append(c) }
                    word.append(next)
                } else { word.append(c) }
            } else if (word.isEmpty || word.last == "="), let end = quotes[c] {
                quoted = word.isEmpty
                closing = end
            } else if c.isWhitespace {
                if !word.isEmpty || quoted { result.append((word, quoted)) }
                word = ""
                quoted = false
            } else { word.append(c) }
        }
        guard closing == nil else { throw ZenError("Close the quote before running this command.") }
        if !word.isEmpty || quoted { result.append((word, quoted)) }
        return result
    }

    func priority() throws -> Priority? {
        guard let value = self["priority"] else { return nil }
        guard let result = Priority.parse(value) else { throw ZenError("Use critical, high, medium or low for priority.") }
        return result
    }

    func names(_ key: String) throws -> [String] {
        let names = options[key] ?? []
        for name in names where !name.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || "_-".contains($0)) }) {
            throw ZenError("Use letters A–Z, numbers, underscores or hyphens for --\(key).")
        }
        return names
    }

    func fields(now: Date) throws -> CommandFields {
        var fields = CommandFields()
        fields.project = try self["project"]?.checkedProject()
        fields.fromProject = try self["from-project"]?.checkedProject()
        fields.title = try self["text"]?.checkedTitle()
        fields.priority = try priority()
        if let due = self["due"] {
            if ["clear", "none", "remove"].contains(due.lowercased()) { fields.due = .clear }
            else if let day = Day.natural(due, now: now) { fields.due = .set(day) }
            else { throw ZenError("Use a due date like today, Friday, 2027-06-12 or none.") }
        }
        if let time = self["at"] {
            fields.clock = time.lowercased() == "none" ? .clear : .set(try SchedulePhrase.explicitTime(time))
        }
        if let reminder = self["remind"]?.lowercased() {
            let leads: [String: AlertLead] = ["on-time": .onTime, "5m": .five, "15m": .fifteen, "30m": .thirty,
                                               "1h": .hour, "2h": .twoHours, "1d": .day, "2d": .twoDays, "1w": .week]
            if reminder == "none" { fields.reminder = .clear }
            else if let lead = leads[reminder] { fields.reminder = .set(lead) }
            else { throw ZenError("Use on-time, 5m, 15m, 30m, 1h, 2h, 1d, 2d, 1w or none.") }
        }
        fields.tags = try names("tag")
        fields.contexts = try names("context")
        return fields
    }
}
