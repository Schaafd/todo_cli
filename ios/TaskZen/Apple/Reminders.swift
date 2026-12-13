import EventKit
import Foundation
import CryptoKit

struct ReminderList: Identifiable, Equatable {
    var id: String
    var name: String
    var account: String
}

/// The only code with access to the system store. No read, prompt or write
/// happens until the user asks to connect or enables a specific route.
@MainActor
final class Reminders {
    private lazy var store = EKEventStore()

    var authorized: Bool { EKEventStore.authorizationStatus(for: .reminder) == .fullAccess }

    func requestLists() async throws -> [ReminderList] {
        if EKEventStore.authorizationStatus(for: .reminder) == .notDetermined {
            _ = try await store.requestFullAccessToReminders()
        }
        guard authorized else { throw ZenError("Allow full Reminders access for Task Zen in Settings to sync both ways.") }
        return store.calendars(for: .reminder)
            .filter { $0.allowsContentModifications }
            .map { ReminderList(id: $0.calendarIdentifier, name: $0.title, account: $0.source.title) }
            .sorted { ($0.account, $0.name) < ($1.account, $1.name) }
    }

    func read(_ route: Route) async throws -> [RemoteRow] {
        let (_, rows) = try await fetch(route)
        return try rows.map(snapshot).sorted { $0.identifier < $1.identifier }
    }

    private func fetch(_ route: Route) async throws -> (EKCalendar, [EKReminder]) {
        guard authorized else { throw ZenError("Reminders access is off. The list and your local tasks are unchanged.") }
        store.reset()
        guard let list = store.calendars(for: .reminder).first(where: { $0.calendarIdentifier == route.id }),
              list.allowsContentModifications else {
            throw ZenError("The list \(route.name) is missing or read-only. Reconnect it in Sync.")
        }
        let predicate = store.predicateForReminders(in: [list])
        let rows: [EKReminder]? = await withCheckedContinuation { continuation in
            store.fetchReminders(matching: predicate) { continuation.resume(returning: $0) }
        }
        guard let rows, authorized, rows.allSatisfy({ $0.calendar?.calendarIdentifier == route.id }) else {
            throw ZenError("Reminders could not load this list. Retry when it’s available.")
        }
        return (list, rows)
    }

    /// A single relative time alarm can round-trip. Absolute alarms, locations
    /// and multi-alarm schedules are managed by Reminders and stay untouched.
    private func lead(of row: EKReminder) -> AlertLead? {
        guard let alarms = row.alarms, alarms.count == 1, let alarm = alarms.first,
              alarm.absoluteDate == nil, alarm.structuredLocation == nil, alarm.proximity == .none else { return nil }
        return AlertLead.matching(offset: alarm.relativeOffset, due: row.dueDateComponents)
    }

    private func snapshot(_ reminder: EKReminder) throws -> RemoteRow {
        let day: String?
        if let parts = reminder.dueDateComponents {
            guard let y = parts.year, let m = parts.month, let d = parts.day else {
                throw ZenError("A reminder contains an incomplete due date. Check it in Reminders.")
            }
            day = String(format: "%04d-%02d-%02d", y, m, d)
            guard Day.date(day!) != nil else { throw ZenError("Check the due date in Reminders.") }
        } else { day = nil }

        let priority: Priority
        switch reminder.priority {
        case 1: priority = .critical
        case 2...4: priority = .high
        case 6...9: priority = .low
        default: priority = .medium
        }

        let external: String? = reminder.calendarItemExternalIdentifier
        // The shared Markdown needs a stable match key, not a raw account identifier.
        let fingerprint = external?.nonempty.map {
            Data(SHA256.hash(data: Data($0.utf8))).base64EncodedString()
        }
        let clock = reminder.dueDateComponents.flatMap { parts in
            parts.hour.flatMap { WallClock.key(hour: $0, minute: parts.minute ?? 0) }
        }
        let fields = ReminderFields(title: (reminder.title ?? "").trimmed, body: reminder.notes ?? "",
                                    day: day, priority: priority, done: reminder.isCompleted,
                                    clock: clock, lead: lead(of: reminder))
        return RemoteRow(identifier: reminder.calendarItemIdentifier, fingerprint: fingerprint, fields: fields,
                         completedAt: reminder.completionDate, modified: reminder.lastModifiedDate,
                         recurring: reminder.hasRecurrenceRules)
    }

    /// Fetch a second time after review. Prepare all changes before committing
    /// them together. Never re-target a write using a list name or title.
    func apply(_ reviewed: ReminderPlan, expecting snapshotRows: [RemoteRow],
               stillCurrent: () -> Bool) async throws -> ReminderPlan {
        guard reviewed.issues.isEmpty else { throw ZenError("Choose which changes to keep first.") }
        var plan = reviewed
        let (calendar, reminders) = try await fetch(plan.route)
        let fresh = try reminders.map(snapshot).sorted { $0.identifier < $1.identifier }
        guard stillCurrent(), fresh == snapshotRows else {
            throw ZenError("The list changed while you were reviewing it. Sync again to see those changes.")
        }
        let existing = Dictionary(grouping: reminders, by: \.calendarItemIdentifier)
        var saved = [(Int, EKReminder)]()
        do {
            for operation in plan.operations {
                let reminder: EKReminder
                if let source = operation.original {
                    guard let found = existing[source.identifier], found.count == 1 else {
                        throw ZenError("Couldn’t identify a reminder uniquely. The changes have not been committed.")
                    }
                    reminder = found[0]
                } else {
                    reminder = EKReminder(eventStore: store)
                    reminder.calendar = calendar
                }
                if let new = operation.fields {
                    try update(reminder, previous: operation.original?.fields, fields: new, completion: operation.completionDate)
                    try store.save(reminder, commit: false)
                    saved.append((operation.id, reminder))
                } else if operation.original != nil {
                    try store.remove(reminder, commit: false)
                }
            }
            if !plan.operations.isEmpty { try store.commit() }
        } catch {
            store.reset()
            throw error
        }
        for (id, reminder) in saved {
            try plan.bind(id, to: snapshot(reminder))
        }
        plan.route.lastSync = .now
        plan.route.name = calendar.title
        return plan
    }

    private func update(_ row: EKReminder, previous: ReminderFields?, fields: ReminderFields, completion: Date?) throws {
        if previous?.title != fields.title { row.title = try fields.title.checkedTitle() }
        if previous?.body != fields.body { row.notes = fields.body.nonempty }
        if previous?.priority != fields.priority {
            switch fields.priority {
            case .critical: row.priority = 1
            case .high: row.priority = 3
            case .medium: row.priority = 5
            case .low: row.priority = 9
            }
        }
        let rescheduled = previous?.day != fields.day || previous?.clock != fields.clock
        let alarmChanged = previous?.lead != fields.lead || (rescheduled && fields.lead?.usesCalendarDays == true)
        if alarmChanged, row.hasAlarms {
            guard previous?.lead != nil, previous?.lead == lead(of: row), let alarm = row.alarms?.first else {
                throw ZenError("This reminder has a custom alarm. Edit it in Reminders before changing its alert here.")
            }
            row.removeAlarm(alarm)
        }
        if rescheduled {
            let prior = row.dueDateComponents
            if let key = fields.day, let date = Day.date(key) {
                // Retain an external zone and seconds on an independent day edit.
                var parts = prior ?? DateComponents()
                parts.calendar = Calendar(identifier: .gregorian)
                let next = Day.calendar.dateComponents([.year, .month, .day], from: date)
                parts.year = next.year
                parts.month = next.month
                parts.day = next.day
                if previous?.clock != fields.clock {
                    let time = fields.clock.flatMap(WallClock.parts)
                    parts.hour = time?.hour
                    parts.minute = time?.minute
                    parts.second = time == nil ? nil : 0
                    if time == nil { parts.timeZone = nil }
                }
                if row.startDateComponents == nil || row.startDateComponents == prior {
                    row.startDateComponents = parts
                }
                row.dueDateComponents = parts
            } else {
                row.dueDateComponents = nil
                if row.startDateComponents == prior { row.startDateComponents = nil }
            }
        }
        if alarmChanged, let lead = fields.lead {
            row.addAlarm(EKAlarm(relativeOffset: lead.relativeOffset(for: row.dueDateComponents)))
        }
        if row.isCompleted != fields.done {
            if fields.done { row.completionDate = completion ?? .now }
            else { row.isCompleted = false }
        }
    }
}
