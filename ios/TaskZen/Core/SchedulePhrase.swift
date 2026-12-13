import Foundation

/// Keep free-form scheduling offline and inspectable. Only whole, unquoted
/// tokens are eligible. Explicit CLI fields have already been extracted.
enum SchedulePhrase {
    private static let reminder = expression(
        #"(?:and\s+)?(?:remind(?:\s+me)?|alert(?:\s+me)?)?\s*(?:on\s+time|(?:(\d+|a|an|one|the)\s*)?(minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\s+(?:ahead(?:\s+of\s+time)?|before|early))"#)
    private static let clock = expression(
        #"(?:(?:at|by)\s+)?(noon|midnight|(?:\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?)|(?:\d{1,2}:\d{2}))"#)
    private static let relative = expression(#"(?:due\s+)?in\s+(\d{1,4})\s+(minutes?|mins?|hours?|hrs?|days?|weeks?)"#)
    private static let part = #"morning|afternoon|evening"#
    // A lowercase "sat", "sun" or "wed" can be ordinary prose. A prefix
    // ("on sun", "next wed") or a capitalized abbreviation is unambiguous.
    private static let day = expression(
        #"(?!(?-i:sun|sat|wed)\b)(?:(?:by|on|for|due)\s+)?"# +
        #"((?:the )?day after tomorrow|today|tomorrow|yesterday|tmrw?|tonight|next (?:week|month)|"# +
        #"(?:next )?(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)|"# +
        #"\d{4}-\d{2}-\d{2}|this(?=\s+(?:\#(part))\b))(?:\s+(\#(part)))?"#)

    static func isDayPart(_ word: String) -> Bool {
        ["morning", "afternoon", "evening"].contains(word.lowercased().trimmingCharacters(in: .punctuationCharacters))
    }

    private static func expression(_ body: String) -> NSRegularExpression {
        // Anchors deliberately exclude HTML fragments, escaped tokens, URLs and tags.
        try! NSRegularExpression(pattern: #"(?<!\S)"# + body + #"[,.!]?(?=\s|$)"#, options: .caseInsensitive)
    }

    private static func take(_ pattern: NSRegularExpression, from text: inout String) -> [String]? {
        let range = NSRange(text.startIndex..., in: text)
        guard let match = pattern.firstMatch(in: text, range: range), let whole = Range(match.range, in: text) else { return nil }
        let values = (0..<match.numberOfRanges).map { index -> String in
            guard let range = Range(match.range(at: index), in: text) else { return "" }
            return String(text[range]).lowercased()
        }
        text.replaceSubrange(whole, with: " ")
        return values
    }

    static func explicitTime(_ value: String) throws -> String {
        var text = value.trimmed
        guard let match = take(clock, from: &text), text.trimmed.isEmpty else {
            throw ZenError("Use a time like 4 pm, 9:30 am or 16:00.")
        }
        return try readTime(match[1])
    }

    private static func readTime(_ value: String) throws -> String {
        if value == "noon" { return "12:00" }
        if value == "midnight" { return "00:00" }
        let compact = value.filter { $0 != " " && $0 != "." }
        let am = compact.hasSuffix("am"), pm = compact.hasSuffix("pm")
        let parts = compact.dropLast(am || pm ? 2 : 0).split(separator: ":")
        let problem = ZenError("Use a time like 4 pm, 9:30 am or 16:00.")
        guard var hour = parts.first.flatMap({ Int($0) }) else { throw problem }
        if am || pm {
            guard (1...12).contains(hour) else { throw problem }
            hour = hour % 12 + (pm ? 12 : 0)
        }
        guard let key = WallClock.key(hour: hour, minute: parts.count == 2 ? Int(parts[1]) ?? -1 : 0) else { throw problem }
        return key
    }

    // "On time" alone may be part of a title. Treat it as a reminder
    // only if the task also names a deadline or asks for an alert.
    private static func hasDeadline(_ text: String) -> Bool {
        let range = NSRange(text.startIndex..., in: text)
        return [clock, day, relative].contains { $0.firstMatch(in: text, range: range) != nil }
    }

    static func recognize(_ input: String, item: inout Item, now: Date) throws -> String {
        var text = input
        var time: String?
        var lead: AlertLead?
        var candidate = text
        if let alarm = take(reminder, from: &candidate),
           !alarm[2].isEmpty || item.due != nil || alarm[0].contains("remind") || alarm[0].contains("alert") ||
           hasDeadline(candidate) {
            text = candidate
            let amount = Int(alarm[1].isEmpty || alarm[1].first?.isNumber == false ? "1" : alarm[1])
            let unit = alarm[2].first
            let scale = unit == "w" ? 10080 : unit == "d" ? 1440 : unit == "h" ? 60 : 1
            guard let amount, amount <= 10080,
                  let option = AlertLead(rawValue: unit == nil ? 0 : amount * scale) else {
                throw ZenError("Try 5, 15 or 30 minutes before, 1 or 2 hours, 1 or 2 days, or a week.")
            }
            lead = option
        }
        if let match = take(clock, from: &text) {
            time = try readTime(match[1])
            if take(clock, from: &text) != nil {
                throw ZenError("Use one time per task. Choose Multiple to give each task its own time.")
            }
        }
        if item.due == nil, let match = take(relative, from: &text), let amount = Int(match[1]) {
            switch match[2].first {
            case "m", "h":
                guard time == nil else { throw ZenError("Choose a clock time or a delay in minutes.") }
                let date = now.addingTimeInterval(Double(amount) * (match[2].first == "m" ? 60 : 3600))
                item.due = Day.key(date)
                time = WallClock.key(date)
            default:
                item.due = Day.shift(amount * (match[2].first == "w" ? 7 : 1), from: now)
            }
        }
        if item.due == nil, let match = take(day, from: &text) {
            let phrase = match[1]
            switch phrase {
            case "this": item.due = Day.key(now)
            case "tonight":
                item.due = Day.key(now)
                time = time ?? "19:00"
            case "the day after tomorrow", "day after tomorrow": item.due = Day.shift(2, from: now)
            default:
                guard let date = Day.natural(phrase, now: now) else { throw ZenError("Check the due date.") }
                item.due = date
            }
            if time == nil && !match[2].isEmpty {
                time = match[2] == "morning" ? "09:00" : match[2] == "afternoon" ? "14:00" : "18:00"
            }
        }
        if let time = time ?? (lead != nil ? "09:00" : nil) {
            if item.due == nil {
                let today = Day.key(now)
                item.due = (WallClock.date(time, on: today) ?? now) > now ? today : Day.shift(1, from: now)
            }
            item.clock = time
            item.alertLead = lead ?? .onTime
        }
        if item.due != nil {
            text = text.replacingOccurrences(of: #"(?i)^\s*remind me to\s+"#, with: "", options: .regularExpression)
        }
        return item.due == nil ? text : text.trimmed.trimmingCharacters(in: CharacterSet(charactersIn: ","))
    }
}
