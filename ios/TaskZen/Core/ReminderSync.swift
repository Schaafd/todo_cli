import Foundation

/// Only fields both systems can express participate in the merge. EventKit
/// native repeat rules, complex alarms, URLs, flags and locations stay put.
struct ReminderFields: Codable, Hashable, Sendable {
    var title: String
    var body: String
    var day: String?
    var priority: Priority
    var done: Bool
    var clock: String?
    var lead: AlertLead?

    init(_ item: Item) {
        title = item.title
        let description = item.text("description")
        // Clearing a shared description must not publish a different set of
        // local notes on the next sync.
        body = !description.isEmpty || item.custom("zenUseDescription") == .flag(true)
            ? description : item.notes.joined(separator: "\n")
        day = item.due
        clock = item.clock
        lead = item.alertLead
        priority = item.priority
        done = item.done
    }

    init(title: String, body: String, day: String?, priority: Priority, done: Bool,
         clock: String? = nil, lead: AlertLead? = nil) {
        self.title = title
        self.body = body
        self.day = day
        self.priority = priority
        self.done = done
        self.clock = day == nil ? nil : clock
        self.lead = self.clock == nil ? nil : lead
    }

    func applied(to original: Item, completedAt: Date?, now: Date) -> Item {
        var item = original
        item.title = title
        if ReminderFields(original).body != body {
            if item.text("description").isEmpty && !item.notes.isEmpty && item.custom("zenUseDescription") != .flag(true) {
                item.notes = body.isEmpty ? [] : [body]
            } else {
                if !item.notes.isEmpty && body.isEmpty { item.setCustom("zenUseDescription", .flag(true)) }
                item.setText("description", body)
            }
        }
        item.due = day
        if item.clock != clock { item.clock = clock }
        if item.alertLead != lead { item.alertLead = lead }
        item.priority = priority
        if item.done != done { item.setStatus(done ? .completed : .pending, now: completedAt ?? now) }
        return item
    }
}

struct RemoteRow: Equatable, Sendable {
    let identifier: String
    let fingerprint: String?
    let fields: ReminderFields
    var completedAt: Date?
    var modified: Date?
    var recurring = false
}

struct Pair: Codable, Equatable, Sendable {
    var identifier: String
    var fingerprint: String?
    var created: String
    var previous: ReminderFields
}

struct Route: Identifiable, Codable, Equatable, Sendable {
    var id: String
    var name: String
    var project: String
    var links: [Int: Pair] = [:]
    var paused = false
    var lastSync: Date?
}

struct ReminderOperation: Sendable {
    let id: Int
    let original: RemoteRow?
    let fields: ReminderFields?
    let completionDate: Date?
}

struct ReminderPlan: Sendable {
    var route: Route
    var merged: Book
    var issues: [Disagreement] = []
    var operations: [ReminderOperation] = []
    var received = 0
    var linked = 0
    var ignored = 0

    var sent: Int { operations.count }

    static func make(book: Book, route: Route, rows: [RemoteRow], choices: [Int: Keep] = [:],
                     now: Date = .now) throws -> Self {
        var plan = Self(route: route, merged: book)
        try plan.merged.addProject(route.project)
        // Use the local EventKit key first. The external ID survives a device
        // change, but it isn't guaranteed unique for recurring occurrences.
        var byID: [String: RemoteRow] = [:]
        var byFingerprint: [String: [RemoteRow]] = [:]
        for row in rows {
            guard !row.identifier.isEmpty, byID.updateValue(row, forKey: row.identifier) == nil else {
                throw ZenError("This list returned duplicate reminder identifiers. Try again when it finishes syncing.")
            }
            do { _ = try row.fields.title.checkedTitle() }
            catch {
                throw ZenError("A reminder in \(route.name) has an empty, multiline or very long title. Give it a single line of 1–500 characters and sync again.")
            }
            if let external = row.fingerprint { byFingerprint[external, default: []].append(row) }
        }
        var consumed = Set<String>()
        var pending = [Item]()
        let local = book.items.filter { $0.value.project == route.project }
        let keys = Set(local.keys).union(route.links.keys)
        for id in keys.sorted() {
            let pair = route.links[id]
            let item = local[id]
            if let existing = book.items[id], item == nil {
                throw ZenError("Task #\(existing.id) moved to \(existing.project). Disconnect the old list before reassigning it.")
            }
            let saved = item?.custom("zenReminder")?.string
            let external = pair?.fingerprint ?? saved
            var row = pair.flatMap { byID[$0.identifier] }
            if row == nil, let external {
                let possible = byFingerprint[external] ?? []
                guard possible.count <= 1 else {
                    throw ZenError("More than one reminder matches #\(id). Review the repeating reminders in this list.")
                }
                row = possible.first
            }
            if let row, !consumed.insert(row.identifier).inserted {
                throw ZenError("Two tasks reference the same reminder. Review #\(id) before syncing.")
            }
            // Deleted on both sides.
            if item == nil && row == nil {
                plan.route.links[id] = nil
                continue
            }
            // Brand-new, unlinked work. Never publish archived or cancelled rows.
            if row == nil && pair == nil, let item {
                if !item.archived && item.status != .cancelled { pending.append(item) }
                else { plan.ignored += 1 }
                continue
            }

            var differences = Reconcile()
            var fields: ReminderFields?
            if let item, let row {
                let here = ReminderFields(item)
                let there = row.fields
                if let pair, !Day.sameInstant(pair.created, item.text("created")) {
                    differences.collisions = ["Task ID reused"]
                } else if here == there { fields = here }
                else if let base = pair?.previous {
                    fields = ReminderFields(
                        title: differences.field("Title", base.title, here.title, there.title),
                        body: differences.field("Notes", base.body, here.body, there.body),
                        day: differences.field("Due day", base.day, here.day, there.day),
                        priority: differences.field("Priority", base.priority, here.priority, there.priority),
                        done: differences.field("Completion", base.done, here.done, there.done),
                        clock: differences.field("Time", base.clock, here.clock, there.clock),
                        lead: differences.field("Reminder", base.lead, here.lead, there.lead))
                    if (fields?.day == nil && (here.clock != nil && here.clock != base.clock ||
                                               there.clock != nil && there.clock != base.clock)) ||
                        (fields?.clock == nil && (here.lead != nil && here.lead != base.lead ||
                                                  there.lead != nil && there.lead != base.lead)) {
                        differences.collisions.append("Schedule")
                    }
                } else { differences.collisions = ["No common revision"] }
            } else {
                differences.collisions = [item == nil ? "Deleted in Task Zen" : "Missing from Reminders"]
            }

            if !differences.collisions.isEmpty {
                let counterpart = row.map { remote in
                    remote.fields.applied(to: Item("", id: id, project: route.project, now: now),
                                          completedAt: remote.completedAt, now: now)
                }
                switch choices[id] {
                case .here: fields = item.map(ReminderFields.init)
                case .there: fields = row?.fields
                default:
                    plan.issues.append(Disagreement(id: id, here: item, there: counterpart, fields: differences.collisions))
                    continue
                }
            }
            if let fields {
                let template = item ?? Item("", id: id, project: route.project, now: now)
                let applied = fields.applied(to: template, completedAt: row?.completedAt, now: now)
                if let row { try checkRepeat(applied, row: row) }
                if applied != item {
                    try plan.merged.save(applied, now: now)
                    plan.received += 1
                }
                if let row, row.fields == fields { try plan.bind(id, to: row) }
                else { plan.write(applied, row: row) }
            } else {
                if item != nil {
                    try plan.merged.delete(id)
                    plan.received += 1
                }
                if row != nil {
                    plan.operations.append(ReminderOperation(id: id, original: row, fields: nil, completionDate: nil))
                }
                plan.route.links[id] = nil
            }
        }

        // A crash between an EventKit commit and our local atomic save must
        // not double-create a reminder. Only coalesce unique, identical rows.
        let free = rows.filter { !consumed.contains($0.identifier) }
        let candidates = Dictionary(grouping: free, by: \.fields)
        let newTasks = Dictionary(grouping: pending, by: ReminderFields.init)
        for item in pending {
            let fields = ReminderFields(item)
            let matching = candidates[fields] ?? []
            if matching.count == 1, newTasks[fields]?.count == 1, let row = matching.first {
                try checkRepeat(item, row: row)
                consumed.insert(row.identifier)
                try plan.bind(item.id, to: row)
                plan.linked += 1
            } else if item.custom("zenReminder") != nil && choices[item.id] != .here {
                // A portable key may refer to a different list. This route
                // has never seen that reminder, so absence is not a deletion.
                plan.issues.append(Disagreement(id: item.id, here: item, there: nil,
                                                  fields: ["Unmatched reminder link"], allowsRemote: false))
            } else { plan.write(item, row: nil) }
        }
        for row in free.sorted(by: { $0.identifier < $1.identifier }) where !consumed.contains(row.identifier) {
            let blank = Item("", id: plan.merged.next, project: route.project, now: now)
            let task = row.fields.applied(to: blank, completedAt: row.completedAt, now: now)
            try plan.merged.save(task, now: now)
            try plan.bind(task.id, to: row)
            plan.received += 1
        }
        _ = try plan.merged.validated()
        return plan
    }

    // Check both an existing pair and an identical match during first
    // connection, before either system can schedule a second copy.
    private static func checkRepeat(_ item: Item, row: RemoteRow) throws {
        if row.recurring && item.custom("zenManagedRepeat") == .flag(true) {
            throw ZenError("Task #\(item.id) repeats in both apps. Turn off one rule before syncing.")
        }
    }

    private mutating func write(_ item: Item, row: RemoteRow?) {
        operations.append(ReminderOperation(id: item.id, original: row, fields: ReminderFields(item),
                                            completionDate: Day.instant(item.text("completed_date"))))
    }

    mutating func bind(_ id: Int, to row: RemoteRow) throws {
        let item = try merged.item(id)
        route.links[id] = Pair(identifier: row.identifier, fingerprint: row.fingerprint,
                               created: item.text("created"), previous: row.fields)
        merged.items[id]?.setCustom("zenReminder", row.fingerprint.map(Value.text))
        // Keep the source of the shared note in Markdown, too. If another
        // editor clears a description, separate annotations must stay private.
        if !item.text("description").isEmpty { merged.items[id]?.setCustom("zenUseDescription", .flag(true)) }
    }
}
