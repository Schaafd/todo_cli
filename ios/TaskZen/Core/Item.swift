import Foundation

struct ZenError: LocalizedError, Equatable {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

extension String {
    var trimmed: String { trimmingCharacters(in: .whitespacesAndNewlines) }
    var nonempty: String? { isEmpty ? nil : self }
    var displayName: String {
        replacingOccurrences(of: "_", with: " ").replacingOccurrences(of: "-", with: " ").capitalized
    }

    func checkedProject() throws -> String {
        let name = trimmed
        guard !name.isEmpty, !name.hasPrefix("."), !name.contains("/"), !name.contains("\\"),
              name.utf8.count <= 240, name.rangeOfCharacter(from: .controlCharacters) == nil else {
            throw ZenError("Use a project name without a leading dot, slash or control character.")
        }
        return name
    }

    func checkedTitle() throws -> String {
        let title = trimmed
        guard !title.isEmpty, title.unicodeScalars.count <= 500,
              title.unicodeScalars.allSatisfy({ $0.value >= 0x20 && $0.value != 0x7f }) else {
            throw ZenError("Enter a single line of 1–500 characters. Longer thoughts fit in Notes.")
        }
        return title
    }
}

/// Preserve fields this app doesn't edit, including nested CLI extensions and large IDs.
enum Value: Equatable, Codable, Sendable {
    case text(String), number(Decimal), flag(Bool), list([Value]), object([String: Value]), null

    init(from decoder: Decoder) throws {
        let box = try decoder.singleValueContainer()
        if box.decodeNil() { self = .null }
        else if let b = try? box.decode(Bool.self) { self = .flag(b) }
        else if let s = try? box.decode(String.self) { self = .text(s) }
        else if let n = try? box.decode(Decimal.self) { self = .number(n) }
        else if let list = try? box.decode([Value].self) { self = .list(list) }
        else { self = .object(try box.decode([String: Value].self)) }
    }

    func encode(to encoder: Encoder) throws {
        var box = encoder.singleValueContainer()
        switch self {
        case .null: try box.encodeNil()
        case let .text(value): try box.encode(value)
        case let .number(value): try box.encode(value)
        case let .flag(value): try box.encode(value)
        case let .list(value): try box.encode(value)
        case let .object(value): try box.encode(value)
        }
    }

    var string: String? { if case let .text(value) = self { return value }; return nil }
    var integer: Int? {
        if case let .number(value) = self { return Int(NSDecimalNumber(decimal: value).stringValue) }
        return nil
    }
    var array: [Value] { if case let .list(value) = self { return value }; return [] }
    var fields: [String: Value] { if case let .object(value) = self { return value }; return [:] }
    static func int(_ n: Int) -> Self { .number(Decimal(n)) }
}

enum Day {
    // A CLI due day is a calendar label. Midnight UTC is not yesterday in Chicago.
    static var calendar: Calendar {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = .autoupdatingCurrent
        cal.firstWeekday = 2
        cal.minimumDaysInFirstWeek = 4
        return cal
    }

    static func key(_ date: Date = .now) -> String {
        let day = calendar.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", day.year!, day.month!, day.day!)
    }

    /// Validate a stored calendar label without allocating a Date for each
    /// row on every edit. Build a Date only to display or shift it.
    static func valid(_ label: String) -> Bool {
        let bytes = Array(label.utf8)
        guard bytes.count == 10, bytes[4] == 45, bytes[7] == 45 else { return false }
        var year = 0, month = 0, day = 0
        for i in bytes.indices where i != 4 && i != 7 {
            guard (48...57).contains(bytes[i]) else { return false }
            let n = Int(bytes[i]) - 48
            if i < 4 { year = year * 10 + n }
            else if i < 7 { month = month * 10 + n }
            else { day = day * 10 + n }
        }
        guard year > 0, (1...12).contains(month), (1...31).contains(day) else { return false }
        switch month {
        case 2: return day <= ((year % 400 == 0 || (year % 4 == 0 && year % 100 != 0)) ? 29 : 28)
        case 4, 6, 9, 11: return day <= 30
        default: return true
        }
    }

    static func date(_ key: String) -> Date? {
        let parts = key.prefix(10).split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3, (1...9999).contains(parts[0]), (1...12).contains(parts[1]), (1...31).contains(parts[2]),
              let d = calendar.date(from: DateComponents(year: parts[0], month: parts[1], day: parts[2], hour: 12)),
              self.key(d) == String(key.prefix(10)) else { return nil }
        return d
    }

    static func shift(_ amount: Int, from: Date = .now) -> String {
        key(calendar.date(byAdding: .day, value: amount, to: from) ?? from)
    }

    static func stamp(_ date: Date = .now) -> String {
        // The CLI stores microseconds. Foundation's fractional formatter
        // can truncate to milliseconds again each time a date is saved.
        let seconds = date.timeIntervalSinceReferenceDate
        let whole = seconds.rounded(.down)
        let micros = Int(((seconds - whole) * 1_000_000).rounded())
        // Carry before formatting so rounding can cross midnight.
        let carry = micros == 1_000_000
        let base = Date(timeIntervalSinceReferenceDate: carry ? whole + 1 : whole)
        let clock = base.ISO8601Format().dropLast() // Replace Z with Python's UTC offset.
        if micros == 0 || carry { return clock + "+00:00" }
        return clock + String(format: ".%06d+00:00", micros)
    }

    static func sameInstant(_ first: String, _ second: String) -> Bool {
        if first == second { return true }
        guard let a = instant(first), let b = instant(second) else { return false }
        // A one-microsecond difference can be slightly smaller in binary.
        return abs(a.timeIntervalSince(b)) < 0.0000005
    }

    static func instant(_ stamp: String) -> Date? {
        // Earlier Foundation versions require the fractional flag to match
        // the input. Using .time(...) alone drops the date and zone.
        let style = Date.ISO8601FormatStyle(includingFractionalSeconds: stamp.contains("."))
        return try? Date(stamp, strategy: style)
    }

    static func natural(_ text: String, now: Date) -> String? {
        let input = text.lowercased()
        switch input {
        case "today", "tod": return key(now)
        case "yesterday": return shift(-1, from: now)
        case "tomorrow", "tmr", "tmrw": return shift(1, from: now)
        case "next week": return shift(7, from: now)
        case "next month": return calendar.date(byAdding: .month, value: 1, to: now).map(key)
        default: break
        }
        let name = input.replacingOccurrences(of: "next ", with: "")
        let weekdays = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]
        if let target = weekdays.firstIndex(where: { $0 == name || $0.prefix(3) == name }) {
            let gap = (target + 1 - calendar.component(.weekday, from: now) + 7) % 7
            return shift(gap == 0 ? 7 : gap, from: now)
        }
        return input.count == 10 && date(input) != nil ? input : nil
    }

    static func short(_ value: String, now: Date = .now) -> String {
        if value == key(now) { return "Today" }
        if value == shift(1, from: now) { return "Tomorrow" }
        if value == shift(-1, from: now) { return "Yesterday" }
        guard let d = date(value) else { return value }
        if calendar.isDate(d, equalTo: now, toGranularity: .year) {
            return d.formatted(.dateTime.month(.abbreviated).day())
        }
        return d.formatted(.dateTime.month(.abbreviated).day().year())
    }
}

enum StateOfTask: String, Codable, CaseIterable, Sendable {
    case pending, inProgress = "in_progress", completed, cancelled, blocked
    var label: String { rawValue.displayName }
    var mark: String {
        switch self {
        case .pending: return " "
        case .inProgress: return "/"
        case .completed: return "x"
        case .cancelled: return "-"
        case .blocked: return "!"
        }
    }
    var symbol: String {
        switch self {
        case .pending: return "circle"
        case .inProgress: return "circle.lefthalf.filled"
        case .completed: return "checkmark.circle.fill"
        case .cancelled: return "xmark.circle"
        case .blocked: return "exclamationmark.circle"
        }
    }
}

enum Priority: String, Codable, CaseIterable, Sendable {
    case critical, high, medium, low
    var rank: Int { Self.allCases.firstIndex(of: self)! + 1 }
    var label: String { "P\(rank) · \(rawValue.capitalized)" }
    static func parse(_ input: String) -> Priority? {
        allCases.first { $0.rawValue == input.lowercased() || "p\($0.rank)" == input.lowercased() }
    }
}

struct Item: Identifiable, Codable, Equatable, Sendable {
    var id: Int
    var title: String
    var project: String
    var status: StateOfTask = .pending
    var priority: Priority = .medium
    var pinned = false
    var parent: Int?
    var meta: [String: Value]

    init(_ title: String, id: Int, project: String = "inbox", now: Date = .now) {
        self.title = title
        self.id = id
        self.project = project
        let stamp = Value.text(Day.stamp(now))
        meta = ["created": stamp, "modified": stamp]
    }

    var done: Bool { status == .completed }
    var open: Bool { !done && status != .cancelled && !archived }
    var archived: Bool {
        get { meta["archived"] == .flag(true) }
        set { meta["archived"] = newValue ? .flag(true) : nil }
    }
    var due: String? {
        get { day("due_date") }
        set { setDay("due_date", newValue) }
    }
    var estimate: Int? {
        get { meta["time_estimate"]?.integer }
        set { meta["time_estimate"] = newValue.map(Value.int) }
    }
    var spent: Int {
        get { meta["time_spent"]?.integer ?? 0 }
        set { meta["time_spent"] = newValue > 0 ? .int(newValue) : nil }
    }
    var progress: Double {
        get {
            if done { return 1 }
            guard case let .number(number) = meta["progress"] else { return 0 }
            return min(1, max(0, NSDecimalNumber(decimal: number).doubleValue))
        }
        set { meta["progress"] = newValue > 0 && newValue < 1 ? .number(Decimal(newValue)) : nil }
    }
    var notes: [String] {
        get { strings("notes") }
        set { setStrings("notes", newValue) }
    }
    var requirements: [Int] {
        get { links("depends_on") }
        set { setLinks("depends_on", newValue) }
    }
    var blocks: [Int] {
        get { links("blocks") }
        set { setLinks("blocks", newValue) }
    }
    var recurrence: String {
        get { text("recurrence") }
        set { setText("recurrence", newValue) }
    }
    var modified: String { text("modified") }
    var searchable: String {
        ([title, project, "#\(id)", text("description"), text("location"), text("url"), priority.rawValue]
         + ["tags", "context", "assignees", "notes"].flatMap(strings)).joined(separator: "\n")
    }

    func text(_ key: String) -> String { meta[key]?.string ?? "" }
    func strings(_ key: String) -> [String] { meta[key]?.array.compactMap(\.string) ?? [] }
    func links(_ key: String) -> [Int] { meta[key]?.array.compactMap(\.integer) ?? [] }
    func day(_ key: String) -> String? {
        guard let stamp = meta[key]?.string else { return nil }
        // A completion at 9 pm is still today's work even when UTC is
        // already tomorrow. Due and start dates are floating calendar days.
        if key == "created" || key == "modified" || key == "completed_date",
           let instant = Day.instant(stamp) { return Day.key(instant) }
        return String(stamp.prefix(10))
    }
    mutating func setText(_ key: String, _ value: String) { meta[key] = value.nonempty.map(Value.text) }
    mutating func setStrings(_ key: String, _ values: [String]) {
        meta[key] = values.isEmpty ? nil : .list(values.map(Value.text))
    }
    mutating func setLinks(_ key: String, _ values: [Int]) {
        meta[key] = values.isEmpty ? nil : .list(values.map(Value.int))
    }
    mutating func setDay(_ key: String, _ value: String?) {
        if key == "due_date", value == nil { clock = nil }
        if day(key) != value {
            let time = String(text(key).dropFirst(10)).nonempty ?? "T00:00:00+00:00"
            meta[key] = value.map { .text($0 + time) }
        }
    }
    mutating func touch(_ date: Date = .now) { meta["modified"] = .text(Day.stamp(date)) }
    mutating func setStatus(_ value: StateOfTask, now: Date = .now) {
        guard status != value else { return }
        if value == .completed {
            meta["completed_date"] = .text(Day.stamp(now))
            meta["progress"] = nil
        } else {
            meta["completed_date"] = nil
            meta["completed_by"] = nil
        }
        status = value
    }

    func checked() throws -> Self {
        var task = self
        guard id > 0, id < Int.max else { throw ZenError("Invalid task ID. Check the project file.") }
        task.project = try project.checkedProject()
        task.title = try title.checkedTitle()
        for key in ["start_date", "due_date", "scheduled_date", "defer_until"] {
            if let day = day(key), !Day.valid(day) { throw ZenError("Check the \(key.displayName) on #\(id).") }
        }
        guard (0...10_000_000).contains(estimate ?? 0), (0...10_000_000).contains(spent) else {
            throw ZenError("Enter minutes between 0 and 10,000,000.")
        }
        return task
    }
}
