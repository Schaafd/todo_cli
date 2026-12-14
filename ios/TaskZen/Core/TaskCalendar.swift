import Foundation

/// RFC 5545 VTODO files. Task Zen never imports events, calendars, invites,
/// attendees, embedded files or executable alarm actions.
enum TaskCalendar {
    private static func escape(_ value: String) -> String {
        value.replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
            .replacingOccurrences(of: "\n", with: "\\n").replacingOccurrences(of: ",", with: "\\,")
            .replacingOccurrences(of: ";", with: "\\;")
    }

    private static func unescape(_ value: String, split: Bool = false) -> [String] {
        var escaped = false
        var parts = [String]()
        var field = ""
        for ch in value {
            if escaped {
                field.append(ch == "n" || ch == "N" ? "\n" : ch)
                escaped = false
            } else if ch == "\\" { escaped = true }
            else if ch == "," && split { parts.append(field); field = "" }
            else { field.append(ch) }
        }
        if escaped { field.append("\\") }
        return parts + [field]
    }

    private static func stamp(_ date: Date) -> String {
        date.ISO8601Format().replacingOccurrences(of: "-", with: "").replacingOccurrences(of: ":", with: "")
    }

    // Fold at scalar boundaries. A multibyte title must unfold losslessly.
    private static func fold(_ line: String) -> String {
        var length = 0
        var result = ""
        for scalar in line.unicodeScalars {
            if length + scalar.utf8.count > 75 {
                result += "\r\n "
                length = 1
            }
            result.unicodeScalars.append(scalar)
            length += scalar.utf8.count
        }
        return result + "\r\n"
    }

    static func write(_ items: [Item], now: Date) throws -> Data {
        var result = Data("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Task Zen//Task List//EN\r\n".utf8)
        let when = stamp(now)
        for task in items {
            let created = Day.instant(task.text("created")).map(stamp) ?? when
            let states: [StateOfTask: String] = [.inProgress: "IN-PROCESS", .completed: "COMPLETED", .cancelled: "CANCELLED"]
            var lines = ["BEGIN:VTODO", "UID:taskzen-\(task.id)-\(created)@taskzen.invalid",
                         "DTSTAMP:" + when, "CREATED:" + created, "SUMMARY:" + escape(task.title),
                         "STATUS:" + (states[task.status] ?? "NEEDS-ACTION"),
                         "PRIORITY:\(2 * task.priority.rank - 1)", "X-TASK-ZEN-PROJECT:" + escape(task.project)]
            if task.status == .blocked { lines.append("X-TASK-ZEN-BLOCKED:TRUE") }
            if task.archived { lines.append("X-TASK-ZEN-ARCHIVED:TRUE") }
            if task.pinned { lines.append("X-TASK-ZEN-PINNED:TRUE") }
            if task.done, let finished = Day.instant(task.text("completed_date")) {
                lines.append("COMPLETED:" + stamp(finished))
            }
            if let due = task.due {
                let day = due.replacingOccurrences(of: "-", with: "")
                if let time = task.clock {
                    lines.append("DUE:" + day + "T" + time.replacingOccurrences(of: ":", with: "") + "00")
                } else { lines.append("DUE;VALUE=DATE:" + day) }
            }
            if !task.text("description").isEmpty { lines.append("DESCRIPTION:" + escape(task.text("description"))) }
            for note in task.notes { lines.append("X-TASK-ZEN-NOTE:" + escape(note)) }
            let tags = task.strings("tags")
            if !tags.isEmpty { lines.append("CATEGORIES:" + tags.map(escape).joined(separator: ",")) }
            if let alert = task.alertLead {
                let duration = alert.usesCalendarDays ? "-P\(alert.rawValue / 1440)D" :
                    alert == .onTime ? "PT0M" : "-PT\(alert.rawValue)M"
                lines += ["BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER;RELATED=END:" + duration,
                          "DESCRIPTION:" + escape(task.title), "END:VALARM"]
            }
            lines.append("END:VTODO")
            for line in lines { result.append(contentsOf: fold(line).utf8) }
            guard result.count <= TaskTransfer.byteLimit else { throw TaskTransfer.tooLarge }
        }
        result.append(contentsOf: "END:VCALENDAR\r\n".utf8)
        return result
    }

    private static func date(_ value: String, parameters: [Substring]) throws -> (day: String, clock: String?, date: Date) {
        let invalid = ZenError("Check the date or time zone in the iCalendar task.")
        let utc = value.hasSuffix("Z")
        let input = utc ? String(value.dropLast()) : value
        let b = Array(input.utf8)
        guard b.count == 8 || (b.count == 15 && b[8] == 84),
              b.enumerated().allSatisfy({ $0.offset == 8 || (48...57).contains($0.element) }) else { throw invalid }
        let day = "\(input.prefix(4))-\(input.dropFirst(4).prefix(2))-\(input.dropFirst(6).prefix(2))"
        guard Day.valid(day), let noon = Day.date(day) else { throw invalid }
        if input.count == 8 { return (day, nil, noon) }
        let key = "\(input.dropFirst(9).prefix(2)):\(input.dropFirst(11).prefix(2))"
        var cal = Day.calendar
        if utc { cal.timeZone = TimeZone(secondsFromGMT: 0)! }
        else if let tz = parameters.first(where: { $0.uppercased().hasPrefix("TZID=") }) {
            let name = String(tz.dropFirst(5)).trimmingCharacters(in: CharacterSet(charactersIn: "\""))
            guard let zone = TimeZone(identifier: name) else { throw invalid }
            cal.timeZone = zone
        }
        guard let time = WallClock.date(key, on: day, calendar: cal),
              let seconds = Int(input.suffix(2)), seconds < 60 else { throw invalid }
        let date = time.addingTimeInterval(Double(seconds))
        return (Day.key(date), WallClock.key(date), date)
    }

    private static func alert(_ raw: String) -> AlertLead? {
        if ["PT0M", "PT0S"].contains(raw) { return .onTime }
        for lead in AlertLead.allCases {
            let n = lead.rawValue
            if raw == "-PT\(n)M" || raw == "-PT\(n * 60)S" ||
                (n % 60 == 0 && raw == "-PT\(n / 60)H") ||
                (n % 1_440 == 0 && raw == "-P\(n / 1_440)D") || (lead == .week && raw == "-P1W") {
                return lead
            }
        }
        return nil
    }

    static func read(_ source: String, now: Date) throws -> [Item] {
        var rows = [Item]()
        var current: Item?
        var stack: [String] = []
        var trigger: AlertLead?
        var display = false
        var calendarSeen = false
        let invalid = ZenError("Choose a complete iCalendar file with VTODO tasks.")
        let lines = source.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
            .replacingOccurrences(of: "\n ", with: "").replacingOccurrences(of: "\n\t", with: "")
        for line in lines.split(separator: "\n") {
            guard let colon = line.firstIndex(of: ":") else { throw invalid }
            let params = line[..<colon].split(separator: ";")
            guard let field = params.first?.uppercased() else { throw invalid }
            let raw = String(line[line.index(after: colon)...])
            if field == "BEGIN" {
                guard stack.count < 12 else { throw invalid }
                let component = raw.uppercased()
                if component == "VCALENDAR" { calendarSeen = true }
                if component == "VTODO" {
                    guard stack == ["VCALENDAR"], rows.count < TaskTransfer.rowLimit else { throw invalid }
                    current = Item("", id: rows.count + 1, now: now)
                }
                if component == "VALARM" { trigger = nil; display = false }
                stack.append(component)
                continue
            }
            if field == "END" {
                guard stack.popLast() == raw.uppercased() else { throw invalid }
                if raw.uppercased() == "VALARM", stack.last == "VTODO", display, let trigger {
                    current?.alertLead = trigger
                }
                if raw.uppercased() == "VTODO", var task = current {
                    if task.clock == nil { task.alertLead = nil }
                    rows.append(try task.checked())
                    current = nil
                }
                continue
            }
            guard current != nil else { continue }
            if stack.last == "VALARM" {
                if field == "TRIGGER", params.contains(where: { $0.uppercased() == "RELATED=END" }) {
                    trigger = alert(raw.uppercased())
                }
                if field == "ACTION" { display = raw.uppercased() == "DISPLAY" }
                continue
            }
            guard stack.last == "VTODO" else { continue }
            switch field {
            case "SUMMARY": current?.title = unescape(raw)[0]
            case "DESCRIPTION": current?.setText("description", unescape(raw)[0])
            case "X-TASK-ZEN-PROJECT": current?.project = unescape(raw)[0]
            case "X-TASK-ZEN-NOTE": current?.notes.append(unescape(raw)[0])
            case "X-TASK-ZEN-BLOCKED" where raw == "TRUE": current?.status = .blocked
            case "X-TASK-ZEN-PINNED": current?.pinned = raw == "TRUE"
            case "X-TASK-ZEN-ARCHIVED": current?.archived = raw == "TRUE"
            case "CATEGORIES":
                let tags = current?.strings("tags") ?? []
                current?.setStrings("tags", tags + unescape(raw, split: true))
            case "STATUS":
                switch raw.uppercased() {
                case "COMPLETED": current?.status = .completed
                case "CANCELLED": current?.status = .cancelled
                case "IN-PROCESS": current?.status = .inProgress
                default: break
                }
            case "PRIORITY":
                if let level = Int(raw) {
                    current?.priority = level == 1 ? .critical : (2...4).contains(level) ? .high : level > 5 ? .low : .medium
                }
            case "DUE", "CREATED", "COMPLETED":
                let clock = try date(raw, parameters: params)
                switch field {
                case "DUE":
                    current?.due = clock.day
                    if let time = clock.clock { current?.clock = time }
                case "CREATED": current?.setText("created", Day.stamp(clock.date))
                default:
                    current?.status = .completed
                    current?.setText("completed_date", Day.stamp(clock.date))
                }
            default: break
            }
        }
        guard stack.isEmpty, calendarSeen, !rows.isEmpty else { throw invalid }
        return rows
    }
}
