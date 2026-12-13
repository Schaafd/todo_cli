import AppIntents
import Combine
import CoreSpotlight
import Foundation
import UniformTypeIdentifiers

@available(iOS 18, macCatalyst 18, *)
extension ZenTaskEntity: IndexedEntity {}

protocol TaskIndexing: Sendable {
    func update(_ book: Book?, rebuild: Bool) async throws -> Int
}

/// A dedicated domain and a complete-protection index keep these results
/// on this device and unavailable while locked. A cold start reconciles
/// deletions even if sync or an earlier index operation was interrupted.
actor DeviceIndex: TaskIndexing {
    private let domain = "com.schaafd.TaskZen.tasks"
    private let index = CSSearchableIndex(name: "TaskZen", protectionClass: .complete)
    private var last: [String: SearchRecord]?

    func update(_ book: Book?, rebuild: Bool) async throws -> Int {
        guard CSSearchableIndex.isIndexingAvailable() else {
            throw ZenError("Spotlight is unavailable. Check Search in Settings.")
        }
        let current = book.map(SearchRecord.catalog) ?? [:]
        do {
            let previous: [String: SearchRecord]
            if !rebuild, book != nil, let last {
                previous = last
                let removed = last.keys.filter { current[$0] == nil }
                if !removed.isEmpty { try await index.deleteSearchableItems(withIdentifiers: removed) }
            } else {
                try await index.deleteSearchableItems(withDomainIdentifiers: [domain])
                previous = [:]
            }
            let changed = current.values.filter { previous[$0.id] != $0 }
            for i in stride(from: 0, to: changed.count, by: 200) {
                let chunk = changed[i..<min(i + 200, changed.count)]
                try await index.indexSearchableItems(chunk.map(searchableItem))
            }
            last = current
            return current.count
        } catch {
            last = nil
            throw error
        }
    }

    private func searchableItem(_ record: SearchRecord) -> CSSearchableItem {
        let fields = CSSearchableItemAttributeSet(contentType: .text)
        fields.title = record.title
        fields.displayName = record.title
        fields.contentDescription = "Task Zen · \(record.project) · #\(record.number)"
        fields.keywords = ["Task Zen", record.project]
        let item = CSSearchableItem(uniqueIdentifier: record.id, domainIdentifier: domain, attributeSet: fields)
        if #available(iOS 18, macCatalyst 18, *) {
            item.associateAppEntity(ZenTaskEntity(record))
        }
        item.expirationDate = .distantFuture
        return item
    }
}

/// Serialize whole index updates, keeping only the latest pending snapshot.
/// Turning search off queues a deletion even during a large import.
@MainActor
final class TaskIndex: ObservableObject {
    @Published private(set) var count = 0
    @Published private(set) var working = false
    @Published private(set) var problem: String?
    private var pending: (book: Book?, rebuild: Bool)?
    private var writer: (any TaskIndexing)?
    private var enabled = false

    var available: Bool { writer != nil }

    func start(_ vault: Vault, writer: any TaskIndexing = DeviceIndex()) {
        self.writer = writer
        refresh(vault, rebuild: true)
    }

    func refresh(_ vault: Vault, rebuild: Bool = false) {
        guard let writer else { return }
        let include = vault.preferences.spotlight == true
        guard rebuild || include || enabled || problem != nil else { return }
        enabled = include
        pending = (include ? vault.book : nil, rebuild || pending?.rebuild == true)
        guard !working else { return }
        working = true
        Task {
            defer { working = false }
            while let next = pending {
                pending = nil
                do {
                    count = try await writer.update(next.book, rebuild: next.rebuild)
                    problem = nil
                } catch {
                    problem = next.book == nil
                        ? "Couldn’t remove Spotlight results. Unlock this device and retry."
                        : "Couldn’t refresh Spotlight. Check Search in Settings and retry."
                }
            }
        }
    }
}
