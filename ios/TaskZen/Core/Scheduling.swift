import Foundation

/// Calendar labels travel between machines. A due time stays at 16:00 local
/// even when a different device writes the Markdown or daylight saving changes.
enum WallClock {
    static func key(hour: Int, minute: Int) -> String? {
        guard (0..<24).contains(hour), (0..<60).contains(minute) else { return nil }
        return String(format: "%02d:%02d", hour, minute)
    }

    static func key(_ date: Date) -> String {
        let parts = Day.calendar.dateComponents([.hour, .minute], from: date)
        return key(hour: parts.hour ?? 0, minute: parts.minute ?? 0)!
    }

    static func suggestedTime(on day: String?, now: Date = .now) -> String {
        guard day == Day.key(now) else { return "09:00" }
        let next = now.addingTimeInterval(3600)
        return Day.key(next) == day ? key(next) : "23:59"
    }

    static func parts(_ key: String) -> (hour: Int, minute: Int)? {
        let bytes = Array(key.utf8)
        guard bytes.count == 5, bytes[2] == 58, [0, 1, 3, 4].allSatisfy({ (48...57).contains(bytes[$0]) }) else { return nil }
        let hour = Int(bytes[0] - 48) * 10 + Int(bytes[1] - 48)
        let minute = Int(bytes[3] - 48) * 10 + Int(bytes[4] - 48)
        return hour < 24 && minute < 60 ? (hour, minute) : nil
    }

    static func date(_ key: String, on day: String, calendar: Calendar = Day.calendar) -> Date? {
        guard Day.valid(day), let parts = parts(key) else { return nil }
        let fields = day.split(separator: "-").map { Int($0)! }
        let start = DateComponents(year: fields[0], month: fields[1], day: fields[2])
        guard let date = calendar.date(from: start),
              let result = calendar.date(bySettingHour: parts.hour, minute: parts.minute, second: 0, of: date,
                                         matchingPolicy: .nextTimePreservingSmallerComponents, repeatedTimePolicy: .first),
              calendar.isDate(result, inSameDayAs: date) else { return nil }
        return result
    }
}

enum AlertLead: Int, Codable, CaseIterable, Identifiable, Sendable {
    case onTime = 0, five = 5, fifteen = 15, thirty = 30, hour = 60, twoHours = 120
    case day = 1440, twoDays = 2880, week = 10080

    var id: Int { rawValue }
    var title: String {
        switch self {
        case .onTime: return "On time"
        case .hour: return "1 hour before"
        case .twoHours: return "2 hours before"
        case .day: return "Day before"
        case .twoDays: return "2 days before"
        case .week: return "Week before"
        default: return "\(rawValue) minutes before"
        }
    }

    var usesCalendarDays: Bool { rawValue >= 1440 }

    func date(before due: Date, calendar: Calendar = Day.calendar) -> Date? {
        if usesCalendarDays {
            return calendar.date(byAdding: .day, value: -(rawValue / 1440), to: due)
        }
        return calendar.date(byAdding: .minute, value: -rawValue, to: due)
    }

    /// EventKit stores a number of seconds. A calendar day can be 23 or 25
    /// hours, or have a half-hour change. Use the reminder's own time zone.
    func relativeOffset(for parts: DateComponents?) -> TimeInterval {
        let fixed = -Double(rawValue) * 60
        guard usesCalendarDays, let parts, parts.year != nil, parts.month != nil,
              parts.day != nil, parts.hour != nil else { return fixed }
        var calendar = Day.calendar
        if let zone = parts.timeZone { calendar.timeZone = zone }
        guard let due = calendar.date(from: parts), let fire = date(before: due, calendar: calendar) else { return fixed }
        return fire.timeIntervalSince(due)
    }

    static func matching(offset: TimeInterval, due: DateComponents?) -> AlertLead? {
        // Also understand existing fixed-duration presets from Reminders.
        if let minutes = Int(exactly: -offset / 60), let preset = Self(rawValue: minutes) { return preset }
        return allCases.first { $0.usesCalendarDays && $0.relativeOffset(for: due) == offset }
    }
}

extension Item {
    var clock: String? {
        get {
            guard let value = custom("zenDueTime")?.string, WallClock.parts(value) != nil, due != nil else { return nil }
            return value
        }
        set {
            setCustom("zenDueTime", newValue.map(Value.text))
            if newValue == nil { alertLead = nil }
        }
    }

    var alertLead: AlertLead? {
        get {
            guard let minutes = custom("zenAlertMinutes")?.integer, clock != nil else { return nil }
            return AlertLead(rawValue: minutes)
        }
        set { setCustom("zenAlertMinutes", newValue.map { .int($0.rawValue) }) }
    }

    var dueInstant: Date? {
        guard let day = due, let clock else { return nil }
        return WallClock.date(clock, on: day)
    }

    var alertInstant: Date? {
        guard let lead = alertLead, let instant = dueInstant else { return nil }
        return lead.date(before: instant)
    }

    func deadline(now: Date = .now) -> String? {
        guard let due else { return nil }
        let day = Day.short(due, now: now)
        guard let time = dueInstant else { return day }
        return day + " · " + time.formatted(date: .omitted, time: .shortened)
    }
}

/// A notification is superseded by a native alarm only *after* a confirmed
/// matching sync. Pausing sync leaves existing native alarms active. Any
/// newly scheduled or changed alert still needs its own local notification.
struct LocalAlert: Equatable, Sendable, Identifiable {
    let id: String
    let title: String
    let date: Date
    let due: Date
    let lead: AlertLead

    static let prefix = "taskzen.alert."
    static func upcoming(in vault: Vault, now: Date = .now) -> [LocalAlert] {
        let routes = Dictionary(grouping: vault.routes, by: \.project)
        return vault.book.items.values.compactMap { item -> LocalAlert? in
            guard item.open, let lead = item.alertLead, let due = item.dueInstant,
                  let date = lead.date(before: due), date > now else { return nil }
            if let pair = routes[item.project]?.first?.links[item.id],
               Day.sameInstant(pair.created, item.text("created")), !pair.previous.done,
               pair.previous.day == item.due, pair.previous.clock == item.clock, pair.previous.lead == lead {
                return nil
            }
            return LocalAlert(id: prefix + String(item.id) + "." + item.text("created"),
                              title: item.title, date: date, due: due, lead: lead)
        }.sorted { $0.date == $1.date ? $0.id < $1.id : $0.date < $1.date }
    }
}
