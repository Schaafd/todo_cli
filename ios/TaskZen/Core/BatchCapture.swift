import Foundation

enum CaptureKind: String, CaseIterable, Identifiable {
    case one = "Single", tasks = "Multiple", steps = "Subtasks"
    var id: Self { self }
}

/// Splitting is a suggestion. The user can inspect, edit or remove every line
/// before the same parser as single capture checks each date and project.
enum BatchCapture {
    static let limit = 100

    // Use the same boundary for a new parent and for steps attached to an
    // existing task. Don't turn a relative reminder into another task.
    private static let relativeAlert = #"(?:remind|alert)(?:\h+me)?\h+(?:on\h+time|(?:(?:\d+|a|an|one|the)\h*)?(?:minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\h+(?:before|early|ahead))"#
    private static let separator = #"(?:,\h*(?:and\h+)?|\h+and\h+)(?!\h*(?:and\h+)?\#(relativeAlert))"#

    static func split(_ input: String, kind: CaptureKind) -> [String] {
        guard kind != .one else { return [input] }
        let verbs = "add|ask|book|bring|buy|call|cancel|check|clean|collect|confirm|create|do|draft|drop|email|file|find|finish|fix|get|go|invite|make|meet|order|pack|pay|pick|plan|post|prepare|print|read|remind|renew|reply|review|run|schedule|send|share|ship|start|submit|take|test|text|update|visit|walk|wash|write"
        var text = input.replacingOccurrences(of: "\r\n", with: "\n")
        if kind == .steps, let split = text.range(of: #":\s+|\s+[-–—]\s+"#, options: .regularExpression),
           !text[..<split.lowerBound].contains("\n") {
            text.replaceSubrange(split, with: "\n")
        }
        // An ordinary sentence like “buy bread and butter” stays together.
        // “and remind me 30 minutes before” belongs to the previous task.
        let clause = #"(?i)(?:,?\h+(?:and\h+)?then\h+|[;•\r]\s*|\.\h+(?=(?:next,?\h+)?(?:\#(verbs))\b)|\#(separator)(?=(?:\#(verbs))\b))"#
        text = text.replacingOccurrences(of: clause, with: "\n", options: .regularExpression)
        var parts = text.components(separatedBy: "\n")
        if kind == .steps, let heading = parts.first {
            let actions = parts.dropFirst().joined(separator: "\n")
            let fragments = (actions.isEmpty ? heading : actions)
                .replacingOccurrences(of: "(?i)" + separator, with: "\n", options: .regularExpression)
                .components(separatedBy: "\n")
            parts = actions.isEmpty ? fragments : [heading] + fragments
        }
        return parts.compactMap {
            $0.trimmed.replacingOccurrences(of: #"(?i)^(?:[-*]\s+(?:\[[ x]\]\s+)?|\d+[.)]\s+|next,\s+)"#,
                                           with: "", options: .regularExpression).trimmed.nonempty
        }
    }

    /// A task that already exists supplies the parent. Apply the same step
    /// delimiters to every clause without using a synthetic parent task.
    static func splitChildren(_ text: String) -> [String] {
        split(text, kind: .tasks).flatMap { line in
            line.replacingOccurrences(of: "(?i)" + separator, with: "\n", options: .regularExpression)
                .split(separator: "\n").compactMap { String($0).trimmed.nonempty }
        }
    }

    static func children(_ lines: [String], project: String, literal: Bool, now: Date = .now) throws -> [Item] {
        let items = try prepare(lines, kind: .tasks, project: project, lens: .open, literal: literal, now: now)
        guard items.allSatisfy({ $0.project == project }) else {
            throw ZenError("A subtask belongs in its parent’s project.")
        }
        return items
    }

    static func prepare(_ lines: [String], kind: CaptureKind, project: String, lens: Lens,
                        literal: Bool, now: Date = .now) throws -> [Item] {
        guard !lines.isEmpty, lines.count <= limit else { throw ZenError("Enter 1–\(limit) tasks at a time.") }
        guard kind != .steps || lines.count > 1 else { throw ZenError("Put a parent title first, then add at least one step.") }
        var rows = [Item]()
        for (index, line) in lines.enumerated() {
            do {
                let name = kind == .steps ? rows.first?.project ?? project : project
                var item = literal ? Item(try line.checkedTitle(), id: index + 1, project: name, now: now) :
                    try Capture.parse(line, id: index + 1, project: name, now: now)
                guard kind != .steps || index == 0 || item.project == name else {
                    throw ZenError("A subtask belongs in its parent’s project.")
                }
                if kind == .steps && index > 0 { item.parent = 1 }
                item.applyDefaults(for: lens, now: now)
                rows.append(item)
            } catch {
                if kind == .one { throw error }
                throw ZenError("Line \(index + 1) · \(error.localizedDescription)")
            }
        }
        return rows
    }
}

extension Item {
    mutating func applyDefaults(for lens: Lens, now: Date) {
        if lens == .today && due == nil { due = Day.key(now) }
        if lens == .pinned { pinned = true }
        if lens == .inProgress { status = .inProgress }
        if lens == .blocked { status = .blocked }
        if RepeatRule.next(recurrence, after: now) != nil { setCustom("zenManagedRepeat", .flag(true)) }
    }
}

extension Book {
    /// Allocate fresh IDs at commit time. A sync can land while the composer
    /// is open, so preview IDs must never be used as persistent references.
    @discardableResult
    mutating func insertBatch(_ drafts: [Item], now: Date = .now) throws -> Int {
        guard !drafts.isEmpty, drafts.count <= BatchCapture.limit, highWater < Int.max - drafts.count else {
            throw ZenError("Check the number of tasks in this batch.")
        }
        var candidate = self
        let first = candidate.next
        for (position, row) in drafts.enumerated() {
            var item = row
            item.id = candidate.next
            if row.parent != nil {
                guard position > 0 && row.parent == drafts.first?.id && row.project == drafts.first?.project else {
                    throw ZenError("Each step needs its parent in the same project.")
                }
                item.parent = first
            }
            try candidate.save(item, now: now)
        }
        self = candidate
        return first
    }
}
