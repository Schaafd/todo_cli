import SwiftUI
import UniformTypeIdentifiers

/// No task title, notes, or URLs leave the app. A token from another
/// workspace, an earlier revision, or a different layout is never accepted.
struct TaskDrag: Codable, Transferable {
    let session: UUID
    let revision: Int
    let task: Int
    let board: Bool

    static let contentType = UTType(exportedAs: "com.schaafd.taskzen.card", conformingTo: .data)

    static var transferRepresentation: some TransferRepresentation {
        CodableRepresentation(contentType: contentType).visibility(.ownProcess)
    }
}

extension Desk {
    func token(_ item: Item) -> TaskDrag {
        TaskDrag(session: dragSession, revision: library.revision, task: item.id, board: board)
    }

    func accept(_ drops: [TaskDrag], status: StateOfTask? = nil, beside target: Item? = nil,
                after: Bool = false) -> Bool {
        guard drops.count == 1, let drop = drops.first,
              drop.session == dragSession, drop.board == board else { return false }
        guard drop.revision == library.revision, let item = library.book.items[drop.task] else {
            library.inform("Tasks changed. Drag again.")
            return false
        }
        return relocate(item, to: status, beside: target, after: after)
    }

    @discardableResult
    func relocate(_ item: Item, to status: StateOfTask?, beside target: Item? = nil, after: Bool = false) -> Bool {
        guard !picking, board ? status != nil : (status == nil && library.settings.order == .manual) else { return false }
        let rows = agenda.rows
        let label = status.flatMap { $0 == item.status ? nil : "Moved to \($0.label)" } ?? "Reordered"
        guard library.edit(label, { book in
            try book.move(item, to: status, beside: target, after: after, visible: rows)
        }) else { return false }
        if status == .completed, !item.done { complete() }
        selection = item.id
        reconcileSelection()
        if selection == item.id { jump = selection }
        return true
    }

    func reorder(_ item: Item, down: Bool) {
        let rows = board ? agenda.rows.filter { $0.status == item.status } : agenda.rows
        guard let i = rows.firstIndex(of: item) else { return }
        let j = down ? i + 1 : i - 1
        guard rows.indices.contains(j) else { library.inform(down ? "Already last" : "Already first"); return }
        relocate(item, to: board ? item.status : nil, beside: rows[j], after: down)
    }

    func shiftColumn(_ item: Item, delta: Int) {
        let columns = StateOfTask.columns
        guard board, let position = columns.firstIndex(of: item.status), columns.indices.contains(position + delta) else { return }
        relocate(item, to: columns[position + delta])
    }
}

struct BoardButton: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    var body: some View {
        Button { desk.toggleBoard() } label: {
            Image(systemName: desk.board ? "list.bullet" : "rectangle.split.3x1")
                .font(.body.weight(.medium))
                .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                .overlay(alignment: .bottomTrailing) {
                    if !library.hasPlus {
                        Image(systemName: "lock.fill").font(.system(size: 10))
                            .foregroundStyle(Color.jade).padding(3)
                            .background(Color.ink, in: Circle()).offset(x: 8, y: 6)
                    }
                }
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }.buttonStyle(.plain)
            .accessibilityLabel(desk.board ? "List view" : library.hasPlus ? "Board view" : "Board view, requires Plus")
            .accessibilityIdentifier("board")
            .accessibilityShowsLargeContentViewer {
                Label(desk.board ? "List" : "Board", systemImage: desk.board ? "list.bullet" : "rectangle.split.3x1")
            }
    }
}

struct ReorderActions: View {
    @EnvironmentObject private var desk: Desk
    let item: Item
    var body: some View {
        Button("Move up", systemImage: "arrow.up") { desk.reorder(item, down: false) }
        Button("Move down", systemImage: "arrow.down") { desk.reorder(item, down: true) }
    }
}

struct ReorderHandle: View {
    let item: Item
    @EnvironmentObject private var desk: Desk
    @State private var options = false
    var body: some View {
        // A menu would also claim the long press used to start a drag.
        Button { options = true } label: {
            Image(systemName: "line.3.horizontal").foregroundStyle(Color.dim)
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .draggable(desk.token(item)) { DragPreview(item: item) }
        .accessibilityLabel("Reorder \(item.title)").accessibilityActions { ReorderActions(item: item) }
        .accessibilityHint("Drag, or choose a move action.")
        .accessibilityIdentifier("reorder-\(item.id)")
        .confirmationDialog("Reorder task", isPresented: $options, titleVisibility: .visible) {
            ReorderActions(item: item)
            Button("Cancel", role: .cancel) {}
        }
    }
}

struct DragPreview: View {
    var item: Item
    var body: some View {
        Label(item.title, systemImage: item.status.symbol)
            .font(.headline).foregroundStyle(Color.cream).lineLimit(2)
            .padding().frame(maxWidth: 290, alignment: .leading)
            .background(Color.ink, in: RoundedRectangle(cornerRadius: 16))
    }
}

struct RowDestination: ViewModifier {
    let item: Item
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @State private var hovered = false
    @State private var height: CGFloat = 44

    @ViewBuilder func body(content: Content) -> some View {
        if !desk.board && library.settings.order == .manual && !desk.picking {
            content
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
                .contentShape(Rectangle())
                .overlay {
                    if hovered {
                        RoundedRectangle(cornerRadius: 14).strokeBorder(Color.jade, lineWidth: 2)
                            .allowsHitTesting(false)
                    }
                }
                .dropDestination(for: TaskDrag.self) { tokens, location in
                    desk.accept(tokens, beside: item, after: location.y > height / 2)
                } isTargeted: { hovered = $0 }
        } else { content }
    }
}
