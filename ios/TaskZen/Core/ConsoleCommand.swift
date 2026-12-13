import Foundation

enum ConsoleCommand: Equatable {
    case create(String, literal: Bool)
    case lens(Lens)
    case action(String, Int?)
    case rename(Int, String)
    case project(String)
    case search(String)
    case global(String)

    static func parse(_ source: String) throws -> ConsoleCommand {
        var line = source.trimmed
        if line.hasPrefix(":") { line.removeFirst() }
        if line.hasPrefix("todo ") { line.removeFirst(5) }
        func split(_ line: String) -> (String, String) {
            let head = line.prefix(while: { !$0.isWhitespace })
            return (head.lowercased(), String(line.dropFirst(head.count)).trimmed)
        }
        let (verb, tail) = split(line)
        let aliases = ["a": "add", "x": "done", "ls": "list", "l": "list", "rm": "delete",
                       "find": "search", "s": "search", "e": "edit", "t": "today",
                       "u": "undo", "?": "help", "q": "calm", "r": "sync"]
        let op = aliases[verb] ?? verb
        if ["add", "quick"].contains(op) {
            guard !tail.isEmpty else { throw ZenError("Give the task a title, like add Hike #weekend.") }
            return .create(tail, literal: op == "quick")
        }
        if op == "project" || op == "cd" { return .project(tail) }
        if op == "search" { return .search(tail) }
        if op == "list" && tail.hasPrefix("-p ") { return .project(String(tail.dropFirst(3)).trimmed) }
        if op == "list" && tail == "--all" { return .lens(.everything) }
        if ["done", "reopen", "pin", "show", "edit", "delete", "archive"].contains(op) {
            if tail.isEmpty { return .action(op, nil) }
            let (id, text) = split(tail)
            guard let key = Int(id), key > 0 else { throw ZenError("Use the task number, like \(op) 12.") }
            if op == "edit" && !text.isEmpty { return .rename(key, try text.checkedTitle()) }
            guard text.isEmpty else { throw ZenError("\(op) takes one task number.") }
            return .action(op, key)
        }
        if tail.isEmpty {
            if let index = Int(op), let lens = Lens(rawValue: index) { return .lens(lens) }
            let views: [String: Lens] = ["list": .open, "open": .open, "today": .today,
                                        "overdue": .overdue, "pinned": .pinned, "week": .week, "upcoming": .week,
                                        "undated": .undated, "progress": .inProgress, "blocked": .blocked,
                                        "completed": .done, "archived": .archived, "cancelled": .cancelled, "all": .everything]
            if let view = views[op] { return .lens(view) }
            if ["help", "focus", "sync", "undo", "calm", "info", "projects", "sort", "sound", "settings"].contains(op) {
                return .global(op)
            }
        }
        throw ZenError("Unknown command. Try add, done, show, edit, list or help.")
    }
}
