import Foundation

/// Compile once when a search changes. Plain terms use the dashboard's
/// all-word matching. Field expressions add the CLI's boolean search.
struct Query {
    typealias Test = (Item) -> Bool
    private var tokens: [String]
    private var index = 0
    private let now: Date
    private var next: String? { index < tokens.count ? tokens[index] : nil }

    static func compile(_ expression: String, now: Date = .now) throws -> Test {
        guard !expression.trimmed.isEmpty else { return { _ in true } }
        var tokens: [String] = []
        var word = ""
        var quoted = false
        var escaped = false
        func flush() {
            if !word.isEmpty { tokens.append(word); word = "" }
        }
        for char in expression {
            if escaped { word.append(char); escaped = false }
            else if char == "\\" { escaped = true }
            else if char == "\"" { quoted.toggle() }
            else if !quoted && char.isWhitespace { flush() }
            else if !quoted && (char == "(" || char == ")") { flush(); tokens.append(String(char)) }
            else { word.append(char) }
        }
        guard !quoted && !escaped else { throw ZenError("Finish the quote or escape in this search.") }
        flush()
        guard tokens.count < 180 else { throw ZenError("Shorten this expression before searching.") }
        var parser = Query(tokens: tokens, now: now)
        let test = try parser.alternatives()
        guard parser.next == nil else { throw ZenError("Check the parentheses in this search.") }
        return test
    }

    private mutating func alternatives() throws -> Test {
        var group = [try conjunction()]
        while next?.uppercased() == "OR" {
            index += 1
            group.append(try conjunction())
        }
        return { item in group.contains { $0(item) } }
    }

    private mutating func conjunction() throws -> Test {
        var group = [try term()]
        while let token = next, token != ")", token.uppercased() != "OR" {
            if token.uppercased() == "AND" { index += 1 }
            group.append(try term())
        }
        return { item in group.allSatisfy { $0(item) } }
    }

    private mutating func term() throws -> Test {
        guard let token = next, ![")", "AND", "OR"].contains(token.uppercased()) else {
            throw ZenError("Add a word or filter to finish the search.")
        }
        index += 1
        if token == "(" {
            let group = try alternatives()
            guard next == ")" else { throw ZenError("Add a closing parenthesis.") }
            index += 1
            return group
        }
        if token.uppercased() == "NOT" {
            let test = try term()
            return { !test($0) }
        }
        if token.hasPrefix("@") || token.hasPrefix("+") || token.hasPrefix("#") {
            let name = String(token.dropFirst())
            switch token.first {
            case "@": return { ($0.strings("tags") + $0.strings("context")).contains { $0.localizedCaseInsensitiveContains(name) } }
            case "+": return { $0.strings("assignees").contains { $0.localizedCaseInsensitiveContains(name) } }
            default: return { $0.project.localizedCaseInsensitiveContains(name) || String($0.id) == name }
            }
        }
        guard let split = token.firstIndex(of: ":"), !token.contains("://") else {
            return { $0.searchable.localizedStandardContains(token) || $0.status.rawValue.localizedStandardContains(token) }
        }
        let key = String(token[..<split]).lowercased()
        let options = token[token.index(after: split)...].split(separator: ",", omittingEmptySubsequences: false)
        let tests = try options.map { try Self.filter(key, String($0).lowercased(), now) }
        return { item in tests.contains { $0(item) } }
    }

    private static let names = ["text", "description", "note", "project", "tag", "context", "assignee", "stakeholder",
                                "waiting-for", "status", "priority", "effort", "energy", "estimate", "id", "due",
                                "start", "created", "modified", "completed", "archived", "pinned"]

    private static func values(_ key: String, of item: Item) -> [String] {
        switch key {
        case "text": return [item.title]
        case "tag": return item.strings("tags")
        case "context": return item.strings("context")
        case "note": return item.notes
        case "assignee", "stakeholder": return item.strings(key + "s")
        case "waiting-for": return item.strings("waiting_for")
        case "project": return [item.project]
        case "status": return [item.status.rawValue]
        case "priority": return [item.priority.rawValue, "p\(item.priority.rank)"]
        case "energy": return [item.text("energy_level").nonempty ?? "medium"]
        case "completed": return [String(item.done)]
        case "archived": return [String(item.archived)]
        case "pinned": return [String(item.pinned)]
        case "id": return [String(item.id)]
        case "estimate": return item.estimate.map { [String($0)] } ?? []
        case "due", "start": return item.day(key + "_date").map { [$0] } ?? []
        case "created", "modified": return item.day(key).map { [$0] } ?? []
        default: return item.text(key).nonempty.map { [$0] } ?? []
        }
    }

    private static func filter(_ field: String, _ input: String, _ now: Date) throws -> Test {
        guard !input.isEmpty else { throw ZenError("Enter a value after \(field).") }
        if field == "is" {
            let day = Day.key(now)
            switch input {
            case "open": return { $0.open }
            case "active": return { $0.open && $0.status != .blocked && (Day.instant($0.text("defer_until")) ?? .distantPast) <= now }
            case "overdue": return { $0.open && ($0.due ?? "~") < day }
            case "today", "tomorrow", "yesterday":
                let target = Day.natural(input, now: now)
                return { $0.due == target }
            case "archived": return { $0.archived }
            case "pinned": return { $0.pinned }
            default:
                guard let status = StateOfTask(rawValue: input) else { throw ZenError("Unknown status “\(input)”.") }
                return { $0.status == status }
            }
        }
        if field == "has" || field == "missing" {
            guard names.contains(input) else { throw ZenError("Unknown field “\(input)”.") }
            return { values(input, of: $0).isEmpty == (field == "missing") }
        }
        guard names.contains(field) else { throw ZenError("Unknown filter “\(field)”.") }
        if ["due", "start", "created", "modified", "id", "estimate"].contains(field) {
            let numeric = ["id", "estimate"].contains(field)
            func number(_ value: String) -> Int? {
                if numeric { return Int(value) }
                return Int(value.replacingOccurrences(of: "-", with: ""))
            }
            func bound(_ word: String) throws -> Int {
                let value = numeric ? word : Day.natural(word, now: now) ?? ""
                guard let n = number(value) else { throw ZenError("Check the \(field) value “\(word)”.") }
                return n
            }
            let valid: (Int) -> Bool
            if input == "this-week" && !numeric {
                let offset = (Day.calendar.component(.weekday, from: now) + 5) % 7
                let start = try bound(Day.shift(-offset, from: now)), end = try bound(Day.shift(6-offset, from: now))
                valid = { $0 >= start && $0 <= end }
            } else if let dots = input.range(of: "..") {
                let start = try bound(String(input[..<dots.lowerBound]))
                let end = try bound(String(input[dots.upperBound...]))
                guard start <= end else { throw ZenError("Put the earlier value first in the range.") }
                valid = { $0 >= start && $0 <= end }
            } else {
                let comparison = ["<=", ">=", "!=", "<", ">", "="].first(where: input.hasPrefix) ?? ""
                let endpoint = try bound(String(input.dropFirst(comparison.count)))
                switch comparison {
                case "<": valid = { $0 < endpoint }
                case ">": valid = { $0 > endpoint }
                case "<=": valid = { $0 <= endpoint }
                case ">=": valid = { $0 >= endpoint }
                case "!=": valid = { $0 != endpoint }
                default: valid = { $0 == endpoint }
                }
            }
            return { item in values(field, of: item).compactMap(number).contains(where: valid) }
        }
        if input.contains("*") || input.contains("?") {
            let pattern = Array(input)
            return { item in values(field, of: item).contains { match(Array($0.lowercased()), pattern) } }
        }
        return { item in values(field, of: item).contains { $0.lowercased() == input } }
    }

    // Glob matching without handing arbitrary regular expressions to a backtracking engine.
    private static func match(_ text: [Character], _ pattern: [Character]) -> Bool {
        var i = 0, j = 0, star: Int?, mark = 0
        while i < text.count {
            if j < pattern.count && (pattern[j] == "?" || pattern[j] == text[i]) { i += 1; j += 1 }
            else if j < pattern.count && pattern[j] == "*" { star = j; j += 1; mark = i }
            else if let star { j = star + 1; mark += 1; i = mark }
            else { return false }
        }
        return pattern.dropFirst(j).allSatisfy { $0 == "*" }
    }
}
