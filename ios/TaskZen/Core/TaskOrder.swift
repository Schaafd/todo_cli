import Foundation

extension StateOfTask {
    static let columns: [Self] = [.pending, .inProgress, .blocked, .completed, .cancelled]
}

extension Lens {
    /// In date and project boards a card stays visible when completed or
    /// cancelled. Explicit status views and search predicates stay exact.
    func includesClosedCard(_ item: Item, today: String, through end: String) -> Bool {
        guard !item.archived, item.done || item.status == .cancelled else { return false }
        switch self {
        case .open: return true
        case .today: return item.due == today
        case .overdue: return (item.due ?? "~") < today
        case .pinned: return item.pinned
        case .week: return (item.due ?? "") > today && (item.due ?? "~") <= end
        case .undated: return item.due == nil
        default: return false
        }
    }
}

extension Item {
    /// Keep ranks exactly representable by clients that read JSON numbers
    /// as doubles. Leave gaps so almost every drag edits just one task.
    static let orderSpace = 1_048_576
    static let orderLimit = 8_000_000_000_000_000

    var manualRank: Int {
        if let rank = custom("zenOrder")?.integer, (-Self.orderLimit...Self.orderLimit).contains(rank) {
            return rank
        }
        return min(id, 4_000_000_000) * Self.orderSpace
    }
}

extension Book {
    /// The caller supplies the currently visible, manually sorted rows.
    /// The surrounding Vault edit validates and records the entire action.
    mutating func move(_ source: Item, to status: StateOfTask? = nil, beside target: Item? = nil,
                       after: Bool = false, visible: [Item], now: Date = .now) throws {
        guard source == items[source.id], visible.contains(source) else {
            throw ZenError("This task changed. Try the move again.")
        }
        guard target?.id != source.id else { return }
        if let target, target != items[target.id] || (status != nil && target.status != status) {
            throw ZenError("The destination changed. Try the move again.")
        }
        var row = source
        if let status { row.setStatus(status, now: now) }
        var peers = visible.filter { status == nil || $0.status == status }
        let oldIndex = peers.firstIndex { $0.id == source.id }
        if let oldIndex { peers.remove(at: oldIndex) }
        let index: Int
        if let target {
            guard let anchor = peers.firstIndex(of: target) else { throw ZenError("That task is no longer in view.") }
            index = anchor + (after ? 1 : 0)
        } else {
            index = peers.count
        }
        guard index != oldIndex || row.status != source.status else { return }
        let lower = index > 0 ? peers[index - 1].manualRank : nil
        let upper = index < peers.count ? peers[index].manualRank : nil
        let rank: Int?
        switch (lower, upper) {
        case let (.some(a), .some(b)): rank = b - a > 1 ? a + (b - a) / 2 : nil
        case let (.some(a), nil): rank = a + Item.orderSpace
        case let (nil, .some(b)): rank = b - Item.orderSpace
        case (nil, nil): rank = row.manualRank
        }
        if let rank, (-Item.orderLimit...Item.orderLimit).contains(rank) {
            if rank != row.manualRank { row.setCustom("zenOrder", .int(rank)) }
        } else {
            // After repeated insertions in a single gap, rebalance the
            // affected column once. Never touch hidden or filtered tasks.
            guard peers.count < Item.orderLimit / Item.orderSpace - 1 else {
                throw ZenError("This view is too large to reorder.")
            }
            for (offset, neighbor) in peers.enumerated() {
                guard items[neighbor.id] == neighbor else { throw ZenError("The order changed. Try the move again.") }
                let value = (offset + (offset < index ? 1 : 2)) * Item.orderSpace
                if value != neighbor.manualRank {
                    items[neighbor.id]?.setCustom("zenOrder", .int(value))
                    items[neighbor.id]?.touch(now)
                }
            }
            row.setCustom("zenOrder", .int((index + 1) * Item.orderSpace))
        }
        try save(row, now: now)
    }
}
