import SwiftUI
import UIKit

/// No task title, notes, or URLs leave the app. A token from another
/// workspace, an earlier revision, or a different layout is never accepted.
struct TaskDrag {
    let session: UUID
    let revision: Int
    let task: Int
    let board: Bool
}

extension Desk {
    func token(_ item: Item) -> TaskDrag {
        TaskDrag(session: dragSession, revision: library.revision, task: item.id, board: board)
    }

    func accept(_ drop: TaskDrag, status: StateOfTask? = nil, beside target: Item? = nil,
                after: Bool = false) -> Bool {
        guard drop.session == dragSession, drop.board == board else { return false }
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
    @EnvironmentObject private var desk: Desk
    let item: Item
    @State private var options = false
    var body: some View {
        Image(systemName: "line.3.horizontal").foregroundStyle(Color.dim)
            .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
            .frame(width: 44, height: 44).contentShape(Rectangle())
            .modifier(MoveHandle(item: item) { options = true })
            .accessibilityLabel("Reorder \(item.title)").accessibilityActions { ReorderActions(item: item) }
            .accessibilityHint("Hold and drag, or tap to choose a move.")
            .accessibilityIdentifier("reorder-\(item.id)")
            .confirmationDialog("Reorder task", isPresented: $options, titleVisibility: .visible) {
                Button("Move up") { desk.reorder(item, down: false) }
                Button("Move down") { desk.reorder(item, down: true) }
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

/// One local gesture space per board or list. Keep the floating preview
/// outside the scroll view so it can follow the user's finger.
struct MoveSurface: ViewModifier {
    @StateObject private var drag = TaskLift()
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    let board: Bool

    func body(content: Content) -> some View {
        content
            .coordinateSpace(name: TaskLift.space)
            .environmentObject(drag)
            .overlay {
                if let item = drag.source { FloatingCard(item: item, pointer: drag.pointer) }
            }
            .onGeometryChange(for: CGSize.self) { $0.size } action: { size in
                drag.cancel()
                if !board { drag.layout.frames[.viewport(nil)] = CGRect(origin: .zero, size: size) }
            }
            .onDisappear { drag.cancel() }
            .onChange(of: desk.picking) { _, _ in drag.cancel() }
            .onChange(of: desk.query) { _, _ in drag.cancel() }
            .onChange(of: desk.lens) { _, _ in drag.cancel() }
            .onChange(of: desk.project) { _, _ in drag.cancel() }
            .onChange(of: library.settings.order) { _, _ in drag.cancel() }
            .onChange(of: library.revision) { _, _ in drag.cancel() }
    }
}

struct MoveHandle: ViewModifier {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var drag: TaskLift
    let item: Item
    let activate: () -> Void

    func body(content: Content) -> some View {
        content
            .overlay {
                GeometryReader { geometry in
                    let frame = geometry.frame(in: .named(TaskLift.space))
                    TaskTouch(tap: activate) { state, local in
                        let point = CGPoint(x: frame.minX + local.x, y: frame.minY + local.y)
                        switch state {
                        case .began: drag.begin(item, at: point, desk: desk)
                        case .changed: drag.move(item.id, to: point)
                        case .ended: drag.finish(item.id, at: point, desk: desk)
                        default:
                            if drag.source?.id == item.id { drag.cancel() }
                        }
                    }
                    .frame(width: geometry.size.width, height: geometry.size.height)
                    .accessibilityHidden(true)
                }
            }
            .accessibilityElement(children: .combine)
            .accessibilityRemoveTraits(.isImage)
            .accessibilityAddTraits(.isButton)
            .accessibilityAction { activate() }
    }
}

struct MoveDestination: ViewModifier {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var drag: TaskLift
    @EnvironmentObject private var library: Library
    let item: Item
    var board = false

    @ViewBuilder func body(content: Content) -> some View {
        if board || (library.settings.order == .manual && !desk.picking) {
            content
                .modifier(DropZone(zone: .row(board ? item.status : nil, item.id)))
                .opacity(drag.source?.id == item.id ? 0.48 : 1)
                .overlay(alignment: drag.landing?.after == true ? .bottom : .top) {
                    if drag.landing?.beside == item.id {
                        Capsule().fill(Color.jade).frame(height: 3).allowsHitTesting(false)
                    }
                }
                .onDisappear { if drag.source?.id == item.id { drag.cancel() } }
        } else { content }
    }
}

/// A press owns the gesture only once the finger has rested on the card.
/// An immediate pan still belongs to the nested horizontal/vertical scrollers.
@MainActor
final class TaskLift: ObservableObject {
    nonisolated static let space = "TaskZen.Movement"
    var layout = TaskDragLayout()
    @Published private(set) var source: Item?
    @Published private(set) var landing: TaskDragLayout.Landing?
    private var token: TaskDrag?
    let pointer = Pointer()

    /// Only the floating preview needs to update on every touch sample.
    final class Pointer: ObservableObject {
        @Published var location = CGPoint.zero
    }

    func begin(_ item: Item, at point: CGPoint, desk: Desk) {
        guard source == nil, !desk.picking, desk.board || desk.library.settings.order == .manual,
              desk.library.book.items[item.id] == item else { return }
        token = desk.token(item)
        pointer.location = point
        source = item
        if desk.library.settings.haptics { UIImpactFeedbackGenerator(style: .light).impactOccurred() }
    }

    func move(_ id: Int, to point: CGPoint) {
        guard source?.id == id else { return }
        pointer.location = point
        let destination = layout.target(at: point)
        let next = destination?.beside == id ? nil : destination
        if landing != next { landing = next }
    }

    func finish(_ id: Int, at point: CGPoint, desk: Desk) {
        guard let token, token.task == id else { return }
        move(id, to: point)
        defer { cancel() }
        guard let landing else { return }
        let row = landing.beside.flatMap { desk.library.book.items[$0] }
        guard landing.beside == nil || row != nil else { return }
        _ = desk.accept(token, status: landing.status, beside: row, after: landing.after)
    }

    func cancel() {
        if source != nil { source = nil }
        if landing != nil { landing = nil }
        token = nil
    }
}

struct DropZone: ViewModifier {
    @EnvironmentObject private var drag: TaskLift
    let zone: TaskDragLayout.Zone

    func body(content: Content) -> some View {
        content
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .named(TaskLift.space)) } action: {
                drag.layout.frames[zone] = $0
            }
            .onDisappear { drag.layout.frames[zone] = nil }
    }
}

private struct FloatingCard: View {
    let item: Item
    @ObservedObject var pointer: TaskLift.Pointer

    var body: some View {
        GeometryReader { proxy in
            let edge = min(145, proxy.size.width / 2)
            DragPreview(item: item)
                .shadow(color: .black.opacity(0.42), radius: 14, y: 6)
                .position(x: min(proxy.size.width - edge, max(edge, pointer.location.x)),
                          y: max(30, pointer.location.y - 62))
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// The recognizers live on the card title or grip only. No window-wide gestures,
/// changes to scrolling preferences or exported task data are needed.
private struct TaskTouch: UIViewRepresentable {
    let tap: () -> Void
    let press: (UIGestureRecognizer.State, CGPoint) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isAccessibilityElement = false
        view.accessibilityElementsHidden = true
        let hold = UILongPressGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.held(_:)))
        hold.minimumPressDuration = 0.34
        hold.allowableMovement = 13
        let open = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.tapped))
        open.require(toFail: hold)
        view.addGestureRecognizer(hold)
        view.addGestureRecognizer(open)
        return view
    }

    func updateUIView(_ uiView: UIView, context: Context) { context.coordinator.surface = self }

    @MainActor final class Coordinator: NSObject {
        var surface: TaskTouch
        init(_ surface: TaskTouch) { self.surface = surface }
        @objc func tapped() { surface.tap() }
        @objc func held(_ press: UILongPressGestureRecognizer) {
            surface.press(press.state, press.location(in: press.view))
        }
    }
}
