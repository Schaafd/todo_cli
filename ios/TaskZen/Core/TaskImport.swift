import Foundation

/// All IDs and relationships are scoped to the incoming file. No imported
/// reference can attach itself to a live task with the same number.
struct TaskImport: Sendable {
    struct Options: Equatable, Sendable {
        var project: String?
        var skipDuplicates = true
        var flatten = false
    }

    private struct Match: Hashable {
        let project: String
        let title: String
        let due: String?
        let clock: String?
        let parent: String?

        init(_ task: Item, parent: Item?) {
            project = task.project.lowercased()
            title = task.title.trimmed.lowercased()
            due = task.due
            clock = task.clock
            self.parent = parent?.title.trimmed.lowercased()
        }
    }

    let rows: [Item]
    let duplicates: Int
    let detached: Int
    let projects: [String]
    let requiresPlus: Bool
    private let startingID: Int
    private let revision: Int

    init(_ tasks: [Item], in book: Book, revision: Int, options: Options = Options()) throws {
        guard tasks.count <= TaskTransfer.rowLimit else { throw TaskTransfer.tooLarge }
        guard !tasks.isEmpty, Set(tasks.map(\.id)).count == tasks.count else {
            throw ZenError("Give each task its own ID before importing.")
        }
        let target = try options.project?.checkedProject()
        var spellings = Dictionary(uniqueKeysWithValues: book.pages.keys.map { ($0.lowercased(), $0) })
        var names = Set<String>()
        var seen = Set(book.items.values.map { Match($0, parent: $0.parent.flatMap { book.items[$0] }) })
        let originals = Dictionary(uniqueKeysWithValues: tasks.map { ($0.id, $0) })
        var mapping: [Int: Int] = [:]
        var incoming: [Item] = []
        var matches = 0
        var missing = 0
        let first = book.next
        guard first < Int.max - tasks.count else { throw ZenError("There are no task numbers available for this import.") }
        for source in tasks {
            var row = try TaskFields.validated(TaskTransfer.portable(source))
            let name = target ?? row.project
            let key = name.lowercased()
            if let existing = spellings[key] { row.project = existing }
            else { spellings[key] = name; row.project = name }
            if options.flatten { row.parent = nil }
            let signature = Match(row, parent: row.parent.flatMap { originals[$0] })
            if !seen.insert(signature).inserted {
                matches += 1
                if options.skipDuplicates { continue }
            }
            row.id = first + incoming.count
            mapping[source.id] = row.id
            names.insert(row.project)
            incoming.append(row)
        }

        var index = Dictionary(uniqueKeysWithValues: incoming.map { ($0.id, $0) })
        var reverse = [Int: [Int]]()
        for position in incoming.indices {
            var row = incoming[position]
            if let parent = row.parent {
                if let new = mapping[parent] {
                    guard index[new]?.project == row.project else {
                        throw ZenError("Choose one destination for a parent and its subtasks.")
                    }
                    row.parent = new
                } else { row.parent = nil; missing += 1 }
            }
            let deps = row.requirements
            row.requirements = deps.compactMap { mapping[$0] }
            missing += deps.count - row.requirements.count
            for dependency in row.requirements { reverse[dependency, default: []].append(row.id) }
            if let parent = row.meta["parent_recurring_id"]?.integer {
                if mapping[parent] == nil { missing += 1 }
                row.meta["parent_recurring_id"] = mapping[parent].map(Value.int)
            }
            if let next = row.custom("zenNextID")?.integer {
                if mapping[next] == nil { missing += 1 }
                row.setCustom("zenNextID", mapping[next].map(Value.int))
            }
            incoming[position] = row
        }
        for i in incoming.indices {
            let id = incoming[i].id
            incoming[i].blocks = reverse[id, default: []]
            index[id] = incoming[i]
        }
        // Check the isolated graph before offering the confirmation button.
        // Completed repeating tasks stay historical and do not spawn another
        // occurrence simply because the file was opened.
        let pages = Dictionary(uniqueKeysWithValues: names.map { ($0, ProjectPage($0)) })
        let isolated = Book(items: index, pages: pages, highWater: book.highWater + incoming.count)
        _ = try isolated.validated()

        rows = incoming
        projects = names.sorted { $0.localizedStandardCompare($1) == .orderedAscending }
        duplicates = matches
        detached = missing
        requiresPlus = rows.contains { $0.parent != nil }
        self.revision = revision
        startingID = first
    }

    /// The caller wraps this in one normal, undoable Library.edit transaction.
    func insert(into book: inout Book, revision current: Int) throws {
        guard revision == current, book.next == startingID else {
            throw ZenError("Tasks changed while you were reviewing this file. Check the updated preview.")
        }
        guard !rows.isEmpty else { throw ZenError("There are no new tasks to import.") }
        for project in projects where book.pages[project] == nil { book.pages[project] = ProjectPage(project) }
        for task in rows { book.items[task.id] = task }
        book.highWater += rows.count
    }
}
