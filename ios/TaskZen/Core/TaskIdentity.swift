import Foundation

extension Item {
    /// A restored backup or discarded edit can reuse a numeric task ID.
    /// Pair it with the original creation stamp, as local alerts do.
    var shortcutID: String { "task.\(id)." + text("created") }
}

extension Book {
    func itemForShortcut(_ identifier: String) -> Item? {
        let parts = identifier.split(separator: ".", maxSplits: 2)
        guard parts.count == 3, parts.first == "task", let key = Int(parts[1]),
              let item = items[key], item.shortcutID == identifier else { return nil }
        return item
    }
}

/// Only the minimal display data needed for Spotlight. Never copy notes,
/// contacts, links, an account name or Reminders metadata into the index.
struct SearchRecord: Equatable, Sendable, Identifiable {
    let id: String
    let number: Int
    let title: String
    let project: String

    init(_ task: Item) {
        id = task.shortcutID
        number = task.id
        title = task.title
        project = task.project
    }

    static func catalog(_ book: Book) -> [String: Self] {
        var results: [String: Self] = [:]
        results.reserveCapacity(book.items.count)
        for item in book.items.values where item.open {
            let record = Self(item)
            results[record.id] = record
        }
        return results
    }
}
