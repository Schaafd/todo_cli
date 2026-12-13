import Foundation

@main
enum ZenCheck {
    static let now = Day.date("2026-12-12")!
    static var count = 0

    static func check(_ passed: Bool, _ detail: String = "", file: StaticString = #fileID, line: UInt = #line) {
        precondition(passed, detail, file: file, line: line)
        count += 1
    }

    static func mustFail(_ body: () throws -> Void, file: StaticString = #fileID, line: UInt = #line) {
        do { try body(); check(false, "Expected an error", file: file, line: line) }
        catch { count += 1 }
    }

    static func main() throws {
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        try roundtrip(root)
        try bookAndDrive(root)
        print("\(count) Task Zen checks passed.")
    }

    static func roundtrip(_ root: URL) throws {
        let file = root.appendingPathComponent("study.md")
        let (page, tasks) = try Markdown.read(String(contentsOf: file, encoding: .utf8), project: "study")
        check(page.label == "Study room")
        check(tasks.count == 5)
        check(tasks.first?.due == "2027-03-14")
        check(tasks.first?.text("due_date") == "2027-03-14T00:05:00.001199+13:00")
        check(tasks.first?.title == "Read @home, @work & <!-- id:9 --> [PIN] 漢字")
        check(tasks.first { $0.id == 5 }?.parent == 4)
        check(tasks.first { $0.id == 9 }?.requirements == [4])
        let copy = try Markdown.read(page.markdown(tasks), project: "study")
        check(page == copy.0 && tasks == copy.1)
        var changed = tasks
        changed[0].title += " ✓"
        changed[0].touch(now)
        try page.markdown(changed).write(to: file, atomically: true, encoding: .utf8)

        var hike = try Capture.parse("Hike #weekend due tomorrow est:45m @home ~high [pin]", id: 18, project: "inbox", now: now)
        check(hike.due == "2026-12-13")
        hike.setStatus(.completed, now: now)
        hike.notes = ["Bring rain gear"]
        try ProjectPage("weekend").markdown([hike]).write(to: root.appendingPathComponent("weekend.md"), atomically: true, encoding: .utf8)

        let (_, old) = try Markdown.read("- [ ] Mail @home <!-- id:7 -->\n  - Note: Keep this\n- [x] Film", project: "old")
        check(old[1].id == 8 && old[1].done)
        check(old[0].strings("context") == ["home"] && old[0].notes == ["Keep this"])
        for broken in ["- [ ] Bad <!-- id:3 --> <!-- todo: {", "- [x] Lost <!-- todo:{} -->",
                       "- [ ] a <!-- id:1 -->\n- [ ] b <!-- id:1 -->", "---\nname: wrong\n---\n", "~~~\n"] {
            mustFail { _ = try Markdown.read(broken, project: "study") }
        }
        for broken in ["#foo", "Hike #../bad", "Hike ~urgent", "Hike due 2026-02-29", "Hike est:10days"] {
            mustFail { _ = try Capture.parse(broken, id: 2, project: "inbox") }
        }
    }
}

extension ZenCheck {
    static func bookAndDrive(_ cases: URL) throws {
        let root = cases.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let connection = try DriveConnection.make(for: root)
        let empty = try connection.coordinated(write: false) { try DriveFiles.read(at: $0) }
        check(empty.book == Book())
        var book = Book()
        var one = Item("Call the studio", id: 1, now: now)
        one.due = "2026-12-12"
        try book.save(one, now: now)
        var child = Item("Find number", id: 2, now: now)
        child.parent = 1
        try book.save(child, now: now)
        var next = Item("Print", id: 3, project: "Grüße", now: now)
        next.requirements = [1]
        try book.save(next, now: now)
        check(book.items[1]?.blocks == [3] && book.next == 4)
        let old = book
        var cyclic = book
        one.requirements = [3]
        try cyclic.save(one)
        mustFail { _ = try cyclic.validated() }
        mustFail { try book.delete(1) }
        mustFail { try book.addProject("INBOX") }
        var moved = try book.item(1)
        moved.project = "home"
        try book.save(moved)
        check(book.items[2]?.project == "home")
        let move = Edit("Move", from: old, to: book)
        let reversed = try move.reversing(book)
        check(reversed == old)
        try book.toggle(2)
        mustFail { _ = try move.reversing(book) }
        book = old

        let publish = try DrivePlan.make(base: Book(), local: book, remote: empty.book)
        check(publish.sent == 3 && publish.updates.count == 2)
        try connection.coordinated(write: true) { try empty.apply(publish, at: $0) }
        let remote = try DriveFiles.read(at: root)
        check(remote.book == publish.merged)
        let base = remote.book
        let rest = try DrivePlan.make(base: base, local: base, remote: base)
        check(rest.updates.isEmpty && rest.issues.isEmpty)
        var here = base, there = base
        here.items[1]?.pinned = true
        there.items[1]?.title = "Call at noon"
        let merge = try DrivePlan.make(base: base, local: here, remote: there)
        check(merge.merged.items[1]?.title == "Call at noon" && merge.merged.items[1]?.pinned == true)
        check(merge.updates.count == 1)
        here.items[1]?.title = "Call in an hour"
        let conflict = try DrivePlan.make(base: base, local: here, remote: there)
        check(conflict.issues.first?.fields == ["Title"] && conflict.updates.isEmpty)
        let resolved = try DrivePlan.make(base: base, local: here, remote: there, decisions: [1: .there])
        check(resolved.merged == there)
        var missing = base
        missing.items[2] = nil
        let partial = try DrivePlan.make(base: base, local: base, remote: missing)
        check(partial.issues.count == 1 && partial.updates.isEmpty)
        mustFail { _ = try DrivePlan.make(base: base, local: here, remote: Book()) }

        var collision = base
        try collision.save(Item("A", id: 4))
        var other = base
        try other.save(Item("B", id: 4))
        let both = try DrivePlan.make(base: base, local: collision, remote: other, decisions: [4: .both])
        check(both.merged.items.count == 5 && both.merged.items[5]?.title == "A")

        let changedFile = root.appendingPathComponent("projects/inbox.md")
        let original = try Data(contentsOf: changedFile)
        let changed = original + Data("\nNew text.\n".utf8)
        try changed.write(to: changedFile, options: .atomic)
        mustFail { try remote.apply(merge, at: root) }
        let unchanged = try Data(contentsOf: changedFile)
        check(unchanged == changed)
        let link = root.appendingPathComponent("projects/alias.md")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: changedFile)
        mustFail { _ = try DriveFiles.read(at: root) }
        check(RepeatRule.next("weekdays", after: now) == "2026-12-14")
        var recurring = Item("Write", id: 4, now: now)
        recurring.due = Day.key(now)
        recurring.recurrence = "weekly"
        recurring.setCustom("zenManagedRepeat", .flag(true))
        try book.save(recurring)
        try book.toggle(4)
        check(book.items[5]?.due == "2026-12-19")
        try book.toggle(4)
        try book.toggle(4)
        check(book.items.count == 5)
    }
}
