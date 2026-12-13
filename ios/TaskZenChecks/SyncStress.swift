import Foundation

/// Exercise the three-way exchange without EventKit, a real account or a
/// filesystem provider. Each cycle changes disjoint fields on all three sides
/// and reopens the persisted workspace before checking for a second write.
@main
enum SyncStress {
    static func main() throws {
        let start = Day.date("2026-03-07")!
        var original = Book()
        let count = 13
        for id in 1...count {
            var task = Item("Tea \(id)", id: id, project: "A Studio", now: start)
            task.due = Day.shift(id, from: start)
            task.setStrings("tags", ["№\(id)", "cafe\u{301}", "home"])
            task.notes = ["Notes \(id)"]
            task.setCustom("foreign", .list([.text("x"), .int(9007199254740993)]))
            try original.save(task, now: start)
        }
        var rows = (1...count).map { id in
            RemoteRow(identifier: "r\(id)", fingerprint: "fp\(id)", fields: ReminderFields(original.items[id]!))
        }

        let list = Route(id: "temp", name: "Disposable", project: "A Studio")
        let pair = try ReminderPlan.make(book: original, route: list, rows: rows, now: start)
        precondition(pair.linked == count && pair.sent == 0 && pair.received == 0)
        var route = pair.route
        var base = try DrivePlan.make(base: Book(), local: pair.merged, remote: Book(), now: start).merged
        var merges = 0
        let cycles = 500
        for n in 1...cycles {
            let instant = Day.calendar.date(byAdding: .day, value: n, to: start)!
            var cli = base
            var phone = base
            for id in 1...count {
                var local = try phone.item(id)
                local.title = "Proof \(n)-\(id) (draft) @off #🍵 [PINNED]"
                if n % 4 == 0 { local.pinned.toggle() }
                try phone.save(local, now: instant)
                var desk = try cli.item(id)
                desk.priority = Priority.allCases[(n + id) % 4]
                desk.estimate = (n + id) % 90
                try cli.save(desk, now: instant)
                var remote = rows[id - 1].fields
                remote.day = n % 6 == 0 ? nil : Day.shift(id, from: instant)
                remote.done = (n + id) % 3 == 0
                remote.body = n % 7 == 0 ? "" : "Memo \(n)\n🍵 / \(id)"
                rows[id - 1] = RemoteRow(identifier: "r\(id)", fingerprint: "fp\(id)",
                                         fields: remote, completedAt: remote.done ? instant : nil)
            }
            let drive = try DrivePlan.make(base: base, local: phone, remote: cli, now: instant)
            precondition(drive.issues.isEmpty)
            var external = try ReminderPlan.make(book: drive.merged, route: route, rows: rows, now: instant)
            precondition(external.issues.isEmpty && external.operations.count == count)
            for change in external.operations {
                let index = change.id - 1
                precondition(change.original?.identifier == rows[index].identifier)
                guard let fields = change.fields else { preconditionFailure("Unexpected deletion") }
                precondition(fields.day == rows[index].fields.day && fields.body == rows[index].fields.body)
                precondition(fields.done == rows[index].fields.done && fields.title == phone.items[change.id]?.title)
                precondition(fields.priority == cli.items[change.id]?.priority)
                let row = RemoteRow(identifier: "r\(change.id)", fingerprint: "fp\(change.id)",
                                    fields: fields, completedAt: rows[index].completedAt)
                rows[index] = row
                try external.bind(change.id, to: row)
                merges += 1
            }
            let back = try DrivePlan.make(base: drive.merged, local: external.merged,
                                          remote: drive.merged, now: instant)
            precondition(back.issues.isEmpty && back.merged.items.count == count)
            let result = back.merged
            for (id, row) in result.items {
                precondition(row.estimate == cli.items[id]?.estimate && row.pinned == phone.items[id]?.pinned)
                precondition(row.strings("tags") == original.items[id]?.strings("tags"))
                precondition(row.custom("foreign") == original.items[id]?.custom("foreign"))
            }
            let disk = try JSONEncoder().encode(Vault(book: result, routes: [external.route]))
            let reloaded = try JSONDecoder().decode(Vault.self, from: disk).checked()
            let noOp = try ReminderPlan.make(book: reloaded.book, route: reloaded.routes[0], rows: rows, now: instant)
            precondition(noOp.issues.isEmpty && noOp.operations.isEmpty && noOp.merged == result)
            precondition(noOp.route == external.route)
            let stable = try DrivePlan.make(base: result, local: noOp.merged, remote: result, now: instant)
            precondition(stable.updates.isEmpty && stable.received == 0 && stable.sent == 0)
            route = external.route
            base = result
        }
        print("Verified \(merges) simulated phone/desktop/Reminders merges. " +
              "\(cycles) reloads and repeat syncs produced no duplicate rows or extra writes.")
    }
}
