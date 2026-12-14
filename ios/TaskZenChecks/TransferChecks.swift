import Foundation

extension ZenCheck {
    static func transfers(_ root: URL) throws {
        func read(_ name: String) throws -> [Item] {
            try TaskTransfer.read(Data(contentsOf: root.appendingPathComponent(name)), filename: name, now: now)
        }
        func parse(_ text: String, as ext: String) throws -> [Item] {
            try TaskTransfer.read(Data(text.utf8), filename: "list." + ext, now: now)
        }
        let project = try read("study.md")
        let cli = try read("cli.json")
        let table = try read("cli.csv")
        let checklist = try read("cli.md")
        check(checklist.count == 5 && checklist[0].title == cli[0].title)
        check(checklist[0].priority == .high && checklist[0].due == "2027-03-14" && checklist.last?.done == true)
        let due = try read("cli.ics")
        check(cli.count == 5 && project.map(\.title) == cli.map(\.title))
        check(cli[0].notes == ["a\nb", "c"] && cli[0].estimate == 0)
        check(cli[1].parent == 4 && cli[2].requirements == [4])
        check(cli.last?.done == true && cli.last?.text("completed_date").hasSuffix(".061723+00:00") == true)
        check(table.map(\.title) == cli.map(\.title) && cli[0].text("description") == table[0].text("description"))
        check(due.count == 1 && due[0].due == "2027-03-14" && due[0].priority == .high)
        for kind in [TaskFileFormat.csv, .json, .calendar] {
            try TaskTransfer.encode(cli, as: kind, now: now).write(to: root.appendingPathComponent("mobile." + kind.rawValue))
        }

        var parent = Item("=SUM(1,2) \"print\" 🚲 Café", id: 1, project: "water", now: now)
        parent.setText("description", "first, \"quoted\"\r\nsecond\nthird")
        parent.setStrings("tags", ["a;b", "π", "morning, light"])
        parent.notes = ["Sparrow\nand stream", "Two notes"]
        parent.pinned = true
        parent.due = "2027-03-14"
        parent.clock = "16:00"
        parent.alertLead = .thirty
        parent.setCustom("zenReminder", .text("device-private"))
        parent.setCustom("opaque", .text("other-private"))
        parent.setCustom("zenOrder", .int(800))
        parent.priority = .critical
        parent.blocks = [2]
        var child = Item("@home tomorrow at 2 pm", id: 2, project: "water", now: now)
        child.parent = 1
        child.requirements = [1]
        child.setStatus(.completed, now: now)
        child.recurrence = "daily"
        child.setCustom("zenManagedRepeat", .flag(true))
        var spare = Item(String(repeating: "☁️", count: 80), id: 7, project: "🌙 Night", now: now)
        spare.setStatus(.blocked)
        spare.setText("description", "END:VTODO\nBEGIN:VEVENT")
        let tasks = [parent, child, spare]
        for format in TaskFileFormat.allCases {
            let data = try TaskTransfer.encode(tasks, as: format, now: now)
            let raw = String(decoding: data, as: UTF8.self)
            check(!raw.contains("device-private") && !raw.contains("other-private"))
            if format == .calendar {
                check(raw.components(separatedBy: "\r\n").allSatisfy { $0.utf8.count <= 75 })
                check(raw.contains("TRIGGER;RELATED=END:-PT30M"))
            }
            if format == .csv { check(raw.contains("\"\t=SUM") && raw.contains("\"\t@home")) }
            let restored = try TaskTransfer.read(data, filename: "list." + format.rawValue, now: now)
            check(Set(restored.map(\.title)) == Set(tasks.map(\.title)), format.title)
            check(restored.filter(\.done).count == 1 && restored.contains { $0.status == .blocked })
            if format == .text { continue }
            let first = restored.first { $0.title == parent.title }!
            check(first.due == parent.due && first.clock == parent.clock && first.alertLead == .thirty, format.title)
            check(first.pinned && first.priority == .critical && first.strings("tags") == parent.strings("tags"))
            check(first.notes == parent.notes && first.project == "water")
            if format == .calendar { continue }
            check(first.text("description") == parent.text("description"))
            check(restored.first { $0.id == 2 }?.parent == 1)
            if format != .csv { check(first.manualRank == 800) }

            var vault = Vault()
            try vault.book.save(Item("Different task", id: 1, project: "Water", now: now))
            let previous = vault.book
            let plan = try TaskImport(restored, in: vault.book, revision: 3)
            check(plan.requiresPlus && plan.duplicates == 0 && plan.detached == 0)
            mustFail { try vault.edit("Stale") { try plan.insert(into: &$0, revision: 4) } }
            check(vault.history.isEmpty && vault.book == previous)
            try vault.edit("Imported") { try plan.insert(into: &$0, revision: 3) }
            check(vault.book.items.count == 4 && vault.history.count == 1)
            check(vault.book.items[1] == previous.items[1])
            let main = vault.book.items.values.first { $0.title == parent.title }!
            let step = vault.book.items.values.first { $0.title == child.title }!
            check(step.parent == main.id && step.requirements == [main.id] && main.blocks == [step.id])
            check(main.project == "Water" && main.custom("zenReminder") == nil)
            let again = try TaskImport(restored, in: vault.book, revision: 4)
            check(again.rows.isEmpty && again.duplicates == 3)
            try vault.undo()
            check(vault.book.items == previous.items && vault.book.pages == previous.pages)
        }

        let copy = try TaskImport([child], in: Book(), revision: 0)
        check(copy.detached == 2 && !copy.requiresPlus && copy.rows.first?.requirements == [])
        let change = TaskImport.Options(project: "Plans", skipDuplicates: false, flatten: true)
        let simple = try TaskImport(tasks, in: Book(), revision: 0, options: change)
        check(!simple.requiresPlus && simple.projects == ["Plans"])
        let flat = try parse("\u{FEFF}Title,Due Date,Time,Reminder,Done\r\nFirst,2027-02-01,09:15,0,false", as: "CSV")
        check(flat[0].title == "First" && flat[0].alertLead == .onTime)
        let local = try parse("title;project\nRead;weekend", as: "csv")
        check(local[0].project == "weekend")
        check(try parse("title\tpriority\nRead\tP1", as: "tsv").first?.priority == .critical)
        let typical = try parse(#"{"tasks":[{"title":"Tea"},{"name":"Ink","done":true,"id":1}]}"#, as: "json")
        check(typical[0].id == 2 && typical[1].done)
        let lines = try parse("## Walks\n- [ ] By the lake\n  * [X] Picnic\n~~~\n- [ ] code\n~~~", as: "md")
        check(lines.count == 2 && lines[1].done && lines[1].parent == 1)
        let plain = try parse("Water #herbs tomorrow\n[x] Bread\n- Home", as: "txt")
        check(plain.count == 3 && plain[0].due == nil && plain[0].project == "inbox" && plain[1].done)
        for file in ["no extension", "book.pdf", "photos.png"] { mustFail { _ = try TaskFileFormat(filename: file) } }
        for csv in ["NoTitle\nFirst", "Text,Title\nx,x", "Text,Description\nFirst", "Text\n\"Open",
                    "Text\n\"ok\"oops", "Text,Due\nx,2026-02-29", "Title,Time\nx,11:20",
                    "Title,Completed,Status\nx,true,pending", "Title,ID\nx,1\ny,1", "Text,Project\nx,../work"] {
            mustFail { _ = try parse(csv, as: "csv") }
        }
        for json in ["[]", "{}", "[1]", "null", #"[{"title":"bad","id":-1}]"#, #"[{"title":"bad","tags":[1]}]"#] {
            mustFail { _ = try parse(json, as: "json") }
        }
        mustFail { _ = try parse("BEGIN:VCALENDAR\nBEGIN:VEVENT\nEND:VEVENT\nEND:VCALENDAR", as: "ics") }
        mustFail { _ = try parse("BEGIN:VCALENDAR\nBEGIN:VTODO\nSUMMARY:walk\nEND:VCALENDAR", as: "ics") }
        mustFail { _ = try parse("### Prose without tasks", as: "md") }
        mustFail { _ = try TaskTransfer.read(Data([0xff, 0xfe]), filename: "tasks.txt") }
        var cycle = parent
        cycle.parent = 2
        mustFail { _ = try TaskImport([cycle, child], in: Book(), revision: 0) }
    }
}
