import Foundation

/// One parser for the quick composer and terminal. A leading backslash quotes
/// a token. "quick" bypasses parsing entirely.
enum Capture {
    static func parse(_ input: String, id: Int, project: String, now: Date = .now) throws -> Item {
        let words = input.split(whereSeparator: \.isWhitespace).map(String.init)
        var title = [String]()
        var task = Item("", id: id, project: project, now: now)
        var index = 0
        var projectSeen = false
        func append(_ key: String, _ value: String) {
            if !task.strings(key).contains(value) { task.setStrings(key, task.strings(key) + [value]) }
        }
        while index < words.count {
            let word = words[index]
            let lower = word.lowercased()
            let rest = String(word.dropFirst())
            index += 1
            if word.hasPrefix("\\"), word.count > 1 { title.append(word); continue }
            if ["[pin]", "[p]", "[pinned]"].contains(lower) { task.pinned = true; continue }
            if word.hasPrefix("https://") || word.hasPrefix("http://") {
                if !task.text("url").isEmpty { title.append(word) }
                else { task.setText("url", word) }
                continue
            }
            if let key = ["due": "due_date", "start": "start_date", "starts": "start_date",
                          "schedule": "scheduled_date", "scheduled": "scheduled_date"][lower], index < words.count {
                var day = words[index]
                var consumed = 1
                if day.lowercased() == "next", index + 1 < words.count {
                    day += " " + words[index + 1]
                    consumed += 1
                }
                if let parsed = Day.natural(day, now: now) {
                    // Leave "due Friday morning" together for SchedulePhrase.
                    if key == "due_date", index + consumed < words.count,
                       SchedulePhrase.isDayPart(words[index + consumed]) {
                        title.append(word)
                        continue
                    }
                    task.setDay(key, parsed)
                    index += consumed
                    continue
                }
                if day.first?.isNumber == true { throw ZenError("Use a date like 2027-06-12, today or Friday.") }
            }
            if ["!", "^"].contains(word.prefix(1)), let day = Day.natural(rest, now: now) {
                task.setDay(word.hasPrefix("!") ? "due_date" : "start_date", day)
                continue
            }
            if lower.hasPrefix("est:") || lower.hasPrefix("estimate:") {
                let value = lower.split(separator: ":").last.map(String.init) ?? ""
                let digits = value.prefix(while: \.isNumber)
                let unit = String(value.dropFirst(digits.count))
                guard let amount = Int(digits), (0...100_000).contains(amount),
                      ["", "h", "hr", "hour", "hours", "m", "min", "minute", "minutes"].contains(unit) else {
                    throw ZenError("Use est:20m or est:2h for an estimate.")
                }
                task.estimate = amount * (unit.hasPrefix("h") ? 60 : 1)
                continue
            }
            if lower.hasPrefix("energy:") || lower.hasPrefix("focus:") {
                let value = String(lower.drop(while: { $0 != ":" }).dropFirst())
                guard ["high", "medium", "low"].contains(value) else { throw ZenError("Energy can be high, medium or low.") }
                task.setText("energy_level", value)
                continue
            }
            if lower.hasPrefix("tag:") || lower.hasPrefix("ctx:") {
                let name = String(word.dropFirst(4))
                if !name.isEmpty { append(lower.hasPrefix("tag:") ? "tags" : "context", name); continue }
            }
            guard let char = word.first, "#@~*+&%".contains(char), !rest.isEmpty else {
                title.append(word)
                continue
            }
            switch char {
            case "#" where !projectSeen:
                task.project = try rest.checkedProject()
                projectSeen = true
            case "@": append(Markdown.contexts.contains(rest) ? "context" : "tags", rest)
            case "+" where rest.first?.isLetter == true: append("assignees", rest)
            case "&": append("stakeholders", rest)
            case "*": task.setText("effort", rest)
            case "%": task.recurrence = rest
            case "~":
                guard let priority = Priority.parse(rest) else { throw ZenError("Use ~critical, ~high, ~medium or ~low.") }
                task.priority = priority
            default: title.append(word)
            }
        }
        let wordsLeft = try SchedulePhrase.recognize(title.joined(separator: " "), item: &task, now: now)
        task.title = wordsLeft.split(whereSeparator: \.isWhitespace).map {
            $0.hasPrefix("\\") && $0.count > 1 ? String($0.dropFirst()) : String($0)
        }.joined(separator: " ")
        return try task.checked()
    }
}
