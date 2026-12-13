import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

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

/// Frames share coordinates inside one list or board. Only rows inside
/// the clipped part of a column or list can receive a drop.
struct TaskDragLayout {
    enum Zone: Hashable {
        case strip
        case shortcut(StateOfTask)
        case heading(StateOfTask)
        // A nil status identifies a manual list, which mixes statuses.
        case viewport(StateOfTask?)
        case row(StateOfTask?, Int)
    }
    struct Landing: Equatable {
        let status: StateOfTask?
        var beside: Int?
        var after = false
    }

    var frames: [Zone: CGRect] = [:]

    func target(at point: CGPoint) -> Landing? {
        guard point.x.isFinite, point.y.isFinite else { return nil }
        if let list = frames[.viewport(nil)] {
            return list.contains(point) ? row(at: point, in: nil) : nil
        }
        if frames[.strip]?.contains(point) == true {
            // The spaces between buttons belong to the closest visible
            // status. Measure real centers for wider labels and RTL.
            let centers = StateOfTask.columns.compactMap { status -> (StateOfTask, CGFloat)? in
                guard let rect = frames[.shortcut(status)], !rect.isEmpty else { return nil }
                return (status, rect.midX)
            }
            let nearest = centers.min { (abs($0.1 - point.x), $0.1) < (abs($1.1 - point.x), $1.1) }
            return nearest.map { Landing(status: $0.0) }
        }
        for status in StateOfTask.columns {
            if frames[.heading(status)]?.contains(point) == true { return Landing(status: status) }
            guard frames[.viewport(status)]?.contains(point) == true else { continue }
            return row(at: point, in: status) ?? Landing(status: status)
        }
        return nil
    }

    private func row(at point: CGPoint, in status: StateOfTask?) -> Landing? {
        // Fill gaps between cards. List rows include their own padding
        // and may touch, so never turn a boundary into two destinations.
        for (key, frame) in frames {
            guard case let .row(column, id) = key, column == status else { continue }
            let hit = status == nil ? frame : frame.insetBy(dx: -5, dy: -5)
            if hit.contains(point) { return Landing(status: column, beside: id, after: point.y >= frame.midY) }
        }
        return nil
    }
}
