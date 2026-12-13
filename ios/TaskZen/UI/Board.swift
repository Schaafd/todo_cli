import SwiftUI
import UIKit

private extension StateOfTask {
    var boardName: String {
        switch self {
        case .pending: return "To do"
        case .inProgress: return "In progress"
        case .completed: return "Done"
        default: return label
        }
    }
    var accent: Color {
        switch self {
        case .pending: return .sky
        case .inProgress: return .sun
        case .blocked: return .coral
        case .completed: return .jade
        case .cancelled: return .lilac
        }
    }
}

struct BoardView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    @State private var visible: StateOfTask?
    @StateObject private var drag = BoardDrag()
    var agenda: Agenda
    var size: CGSize
    var wide: Bool

    private var compact: Bool { size.height < 550 || type.isAccessibilitySize }
    private var width: CGFloat {
        if type.isAccessibilitySize { return min(470, max(180, size.width - 40)) }
        if size.width >= 960 || (size.width >= 860 && type <= .xLarge) { return min(380, (size.width - 72) / 3) }
        if size.width >= 600 { return (size.width - 56) / 2 }
        return min(450, max(205, size.width - 52))
    }
    private var heading: String {
        if let project = desk.project { return library.book.label(project) }
        return desk.lens == .open ? "All tasks" : desk.lens.title
    }

    var body: some View {
        VStack(spacing: 0) {
            header
            if !desk.query.isEmpty { FilterStrip().padding(.horizontal) }
            StatusStrip(columns: agenda.columns, visible: visible, compact: compact,
                        inline: wide && size.width >= 740 && type <= .xLarge,
                        captioned: !compact && size.width >= 345 && type <= .xxLarge, go: go)
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(alignment: .top, spacing: 12) {
                    ForEach(StateOfTask.columns, id: \.self) { status in
                        BoardColumn(status: status, items: agenda.columns[status, default: []],
                                    children: agenda.children, compact: compact)
                            .frame(width: width).id(status)
                    }
                }.scrollTargetLayout()
            }
            .contentMargins(.horizontal, 15, for: .scrollContent)
            .scrollTargetBehavior(.viewAligned)
            .scrollPosition(id: $visible, anchor: .leading)
            .onAppear { visible = startingColumn }
            .onChange(of: desk.lens) { _, _ in go(to: startingColumn) }
            .onChange(of: desk.project) { _, _ in go(to: startingColumn) }
            .onChange(of: desk.jump) { _, id in
                if let id, let status = library.book.items[id]?.status { go(to: status) }
            }
            Dock(compact: compact || size.width < 360)
        }
        .coordinateSpace(name: BoardDrag.space)
        .environmentObject(drag)
        .overlay {
            if let item = drag.source { FloatingCard(item: item, pointer: drag.pointer) }
        }
        .onDisappear { drag.cancel() }
        .onChange(of: size) { _, _ in drag.cancel() }
        .onChange(of: library.revision) { _, _ in drag.cancel() }
        .fontDesign(desk.terminal ? .monospaced : nil)
        .background(LinearGradient(colors: [.black.opacity(0.18), .clear, .black.opacity(0.42)],
                                   startPoint: .top, endPoint: .bottom).ignoresSafeArea())
    }

    private var startingColumn: StateOfTask {
        if let selected = desk.selection, let item = library.book.items[selected] { return item.status }
        switch desk.lens {
        case .done: return .completed
        case .cancelled: return .cancelled
        case .blocked: return .blocked
        case .inProgress: return .inProgress
        default: return .pending
        }
    }

    private func go(to status: StateOfTask) {
        withAnimation(desk.motion == .off ? nil : .easeInOut(duration: 0.24)) { visible = status }
    }

    private var header: some View {
        HStack(spacing: 5) {
            Button { desk.portal = true } label: {
                HStack(spacing: 10) {
                    if !type.isAccessibilitySize { Mark(size: 26) }
                    VStack(alignment: .leading, spacing: 4) {
                        if !compact {
                            Text(desk.project == nil || desk.lens == .open ? "BOARD" : desk.lens.title.uppercased())
                                .font(.caption.weight(.semibold)).tracking(2).foregroundStyle(desk.scene.highlight)
                        }
                        Text(heading)
                            .font(.system(compact ? .headline : .title, design: desk.terminal ? .monospaced : .serif))
                            .lineLimit(1).minimumScaleFactor(0.7)
                    }
                    Image(systemName: "chevron.down").font(.caption.weight(.semibold))
                }.frame(minHeight: 44).contentShape(Rectangle())
            }.buttonStyle(.plain).accessibilityHint("Choose a list or project").accessibilityIdentifier("current-list")
            Spacer(minLength: 0)
            BoardButton()
            Menu {
                Button("Scene & sound", systemImage: "photo") { desk.show(.sound) }
                Button("Settings", systemImage: "gearshape") { desk.show(.settings) }
                Button("Sync & backup", systemImage: "icloud") { desk.show(.sync) }
                Button("Activity", systemImage: "chart.bar") { desk.show(.insights) }
                Divider()
                Button("Add multiple tasks", systemImage: "text.badge.plus") { desk.show(.batch(.tasks, "")) }
                Button("Undo", systemImage: "arrow.uturn.backward") { library.undo() }.disabled(library.vault.history.isEmpty)
                Button("Command", systemImage: "chevron.right.square") { desk.show(.command) }
                Button("How to use boards", systemImage: "questionmark.circle") { desk.show(.help) }
            } label: {
                Image(systemName: library.review != nil || library.syncProblem != nil ? "exclamationmark.icloud" : "ellipsis")
                    .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                    .frame(width: 44, height: 44).contentShape(Rectangle())
            }.accessibilityLabel("More options").accessibilityIdentifier("more")
        }.padding(.leading, 20).padding(.trailing, 10)
            .padding(.top, compact ? 0 : 13).padding(.bottom, compact ? 0 : 22)
    }
}

/// A press owns the gesture only once the finger has rested on the card.
/// An immediate pan still belongs to the nested horizontal/vertical scrollers.
@MainActor
private final class BoardDrag: ObservableObject {
    nonisolated static let space = "TaskZen.Board"
    var layout = BoardLayout()
    @Published private(set) var source: Item?
    @Published private(set) var landing: BoardLayout.Landing?
    private var token: TaskDrag?
    let pointer = Pointer()

    /// Only the floating preview needs to update on every touch sample.
    final class Pointer: ObservableObject {
        @Published var location = CGPoint.zero
    }

    func begin(_ item: Item, at point: CGPoint, desk: Desk) {
        guard source == nil, desk.board, desk.library.book.items[item.id] == item else { return }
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
        _ = desk.accept([token], status: landing.status, beside: row, after: landing.after)
    }

    func cancel() {
        if source != nil { source = nil }
        if landing != nil { landing = nil }
        token = nil
    }
}

private struct BoardZone: ViewModifier {
    @EnvironmentObject private var drag: BoardDrag
    let zone: BoardLayout.Zone

    func body(content: Content) -> some View {
        content
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .named(BoardDrag.space)) } action: {
                drag.layout.frames[zone] = $0
            }
            .onDisappear { drag.layout.frames[zone] = nil }
    }
}

private struct FloatingCard: View {
    let item: Item
    @ObservedObject var pointer: BoardDrag.Pointer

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

/// The recognizers live on the text area only. No window-wide gestures,
/// changes to scrolling preferences or exported task data are needed.
private struct CardTouch: UIViewRepresentable {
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
        var surface: CardTouch
        init(_ surface: CardTouch) { self.surface = surface }
        @objc func tapped() { surface.tap() }
        @objc func held(_ press: UILongPressGestureRecognizer) {
            surface.press(press.state, press.location(in: press.view))
        }
    }
}

private struct StatusStrip: View {
    @EnvironmentObject private var drag: BoardDrag
    let columns: [StateOfTask: [Item]]
    let visible: StateOfTask?
    let compact: Bool
    let inline: Bool
    let captioned: Bool
    let go: (StateOfTask) -> Void

    var body: some View {
        HStack(spacing: 6) {
            ForEach(StateOfTask.columns, id: \.self) { status in
                StatusTarget(hovered: drag.landing?.status == status, status: status, count: columns[status, default: []].count,
                             active: status == visible, inline: inline, captioned: captioned) { go(status) }
                    .modifier(BoardZone(zone: .shortcut(status)))
            }
        }
        .padding(.horizontal, 15).padding(.bottom, compact ? 5 : 12)
        .modifier(BoardZone(zone: .strip))
    }
}

private struct StatusTarget: View {
    let hovered: Bool
    let status: StateOfTask
    let count: Int
    let active: Bool
    let inline: Bool
    let captioned: Bool
    let go: () -> Void

    var body: some View {
        let stacked = captioned && !inline
        let shape = RoundedRectangle(cornerRadius: stacked ? 15 : 24, style: .continuous)
        Button(action: go) {
            VStack(spacing: 3) {
                HStack(spacing: 5) {
                    Image(systemName: status.symbol).font(.system(size: 16, weight: .medium))
                    if inline { Text(status.boardName).lineLimit(1).minimumScaleFactor(0.8) }
                    Text("\(count)").monospacedDigit().lineLimit(1).minimumScaleFactor(0.7)
                }.font(.subheadline.weight(.medium))
                    .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                if stacked {
                    Text(status == .inProgress ? "Doing" : status.boardName)
                        .font(.caption2.weight(.medium)).lineLimit(1).minimumScaleFactor(0.78)
                        .padding(.horizontal, 3)
                }
            }
            .frame(maxWidth: .infinity, minHeight: stacked ? 55 : 44)
            .foregroundStyle(hovered || active ? Color.ink : status.accent)
            .background(hovered || active ? status.accent : Color.ink.opacity(0.89), in: shape)
            .overlay(shape.strokeBorder(hovered ? Color.white : status.accent.opacity(0.49),
                                        lineWidth: hovered ? 3 : 0.8))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityLabel(status.boardName).accessibilityValue(count == 1 ? "1 task" : "\(count) tasks")
        .accessibilityHint("Show column or drop a task here").accessibilityAddTraits(active ? .isSelected : [])
        .accessibilityIdentifier("column-" + status.rawValue)
        .accessibilityShowsLargeContentViewer { Label(status.boardName, systemImage: status.symbol) }
    }
}

private struct BoardColumn: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @Environment(\.colorSchemeContrast) private var contrast
    @EnvironmentObject private var drag: BoardDrag
    private var hovered: Bool { drag.landing?.status == status }
    let status: StateOfTask
    let items: [Item]
    let children: [Int: [Item]]
    let compact: Bool

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 9) {
                Circle().fill(status.accent).frame(width: 9, height: 9)
                Text(status.boardName).font(.headline)
                Spacer()
                Text("\(items.count)").foregroundStyle(status.accent).monospacedDigit()
            }.foregroundStyle(.white).padding(.horizontal, 17).frame(minHeight: compact ? 44 : 56)
                .accessibilityElement(children: .combine).accessibilityAddTraits(.isHeader)
                .contentShape(Rectangle())
                .modifier(BoardZone(zone: .heading(status)))
            ScrollViewReader { proxy in
                ScrollView(.vertical, showsIndicators: false) {
                    LazyVStack(spacing: 10) {
                        ForEach(items) { item in
                            BoardCard(item: item, children: children[item.id, default: []]).id(item.id)
                        }
                        VStack(spacing: 8) {
                            if items.isEmpty {
                                Image(systemName: "rectangle.stack.badge.plus").font(.title2)
                                Text("Drag a task here").font(.subheadline)
                                    .multilineTextAlignment(.center)
                            } else {
                                Image(systemName: "arrow.down.to.line").font(.caption)
                            }
                        }
                        .foregroundStyle(hovered ? status.accent : Color.dim)
                        .frame(maxWidth: .infinity, minHeight: items.isEmpty ? 118 : 49)
                        .overlay(RoundedRectangle(cornerRadius: 15)
                            .strokeBorder(status.accent.opacity(hovered ? 1 : 0.36),
                                          style: StrokeStyle(lineWidth: 1, dash: [4, 5])))
                        .contentShape(Rectangle()).accessibilityHidden(true)
                    }.padding(.horizontal, 10).padding(.bottom, 14)
                }
                .modifier(BoardZone(zone: .viewport(status)))
                .refreshable { await library.sync() }
                .onChange(of: desk.jump, initial: true) { _, id in
                    guard let id, items.contains(where: { $0.id == id }) else { return }
                    proxy.scrollTo(id, anchor: .center)
                    desk.jump = nil
                }
            }
        }.frame(maxHeight: .infinity)
            .background {
                let shade = desk.terminal ? Color.console : desk.scene.shade
                let solid = opaque || contrast == .increased || library.settings.contrast
                LinearGradient(colors: [shade.opacity(solid ? 1 : 0.86), shade.opacity(solid ? 1 : 0.42),
                                        shade.opacity(solid ? 1 : 0.69)],
                               startPoint: .top, endPoint: .bottom)
                    .clipShape(RoundedRectangle(cornerRadius: 23))
            }
            .overlay(RoundedRectangle(cornerRadius: 23)
                .strokeBorder(hovered ? status.accent : Color.white.opacity(0.17), lineWidth: hovered ? 2 : 0.7))
    }
}

private struct BoardCard: View {
    @EnvironmentObject private var drag: BoardDrag
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    let item: Item
    let children: [Item]

    private var detail: String {
        var parts: [String] = []
        if desk.project == nil { parts.append(library.book.label(item.project)) }
        if let date = item.deadline(now: desk.date) { parts.append(date) }
        if let lead = item.alertLead, lead != .onTime { parts.append(lead.title) }
        if !children.isEmpty { parts.append("\(children.filter(\.done).count)/\(children.count) steps") }
        if item.archived { parts.append("Archived") }
        return parts.joined(separator: " · ")
    }

    var body: some View {
        let active = desk.selection == item.id
        HStack(alignment: .top, spacing: 2) {
            CheckButton(item: item)
            VStack(alignment: .leading, spacing: 8) {
                if item.pinned || item.priority.rank < 3 || item.alertLead != nil || item.parent != nil {
                    indicators
                }
                Text(item.title).font(.body.weight(.medium)).foregroundStyle(Color.white)
                    .strikethrough(item.done).lineLimit(type.isAccessibilitySize ? nil : 5)
                    .fixedSize(horizontal: false, vertical: true)
                if !detail.isEmpty {
                    Text(detail).font(.footnote)
                        .foregroundStyle(item.open && (item.due ?? "~") < desk.agenda.today ? Color.sun : Color.white.opacity(0.8))
                }
            }.padding(.vertical, 13).frame(maxWidth: .infinity, minHeight: 48, alignment: .leading)
                .multilineTextAlignment(.leading).contentShape(Rectangle())
                .overlay {
                    GeometryReader { geometry in
                        let frame = geometry.frame(in: .named(BoardDrag.space))
                        CardTouch(tap: open) { state, local in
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
                .accessibilityAddTraits(.isButton)
                .accessibilityIdentifier("task-\(item.id)")
                .accessibilityAction { open() }
                .accessibilityHint("Edit task. Hold, then drag to a status or choose a move action.")
                .accessibilityActions { moves }
            Menu {
                Section("Move to") { moves }
                Divider()
                ItemMenu(item: item)
            } label: {
                Image(systemName: "ellipsis").font(.headline).dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                    .frame(width: 44, height: 44).contentShape(Rectangle())
            }.accessibilityLabel("Move or edit \(item.title)").accessibilityIdentifier("card-menu-\(item.id)")
        }.padding(2)
            .background(Color.white.opacity(active ? 0.13 : 0.075), in: RoundedRectangle(cornerRadius: 16))
            .background(Color.ink.opacity(0.72), in: RoundedRectangle(cornerRadius: 16))
            .overlay(RoundedRectangle(cornerRadius: 16)
                .strokeBorder(active ? item.status.accent : Color.white.opacity(0.15), lineWidth: active ? 1.4 : 0.6))
            .contentShape(Rectangle())
            .modifier(BoardZone(zone: .card(item.status, item.id)))
            .opacity(drag.source?.id == item.id ? 0.48 : 1)
            .overlay(alignment: drag.landing?.after == true ? .bottom : .top) {
                if drag.landing?.beside == item.id {
                    Capsule().fill(Color.jade).frame(height: 3).allowsHitTesting(false)
                }
            }
            .onDisappear { if drag.source?.id == item.id { drag.cancel() } }
    }

    private func open() {
        desk.selection = item.id
        desk.openEditor(item)
    }

    private var moves: some View {
        Group {
            ForEach(StateOfTask.columns.filter { $0 != item.status }, id: \.self) { destination in
                Button {
                    desk.relocate(item, to: destination)
                } label: { Label(destination.boardName, systemImage: destination.symbol) }
                .accessibilityLabel("Move to " + destination.boardName)
                .accessibilityIdentifier("move-to-" + destination.rawValue)
            }
            ReorderActions(item: item)
        }
    }

    private var indicators: some View {
        HStack(spacing: 8) {
            if item.parent != nil { Image(systemName: "arrow.turn.down.right").accessibilityLabel("Subtask") }
            if item.pinned { Image(systemName: "pin.fill").foregroundStyle(Color.sun).accessibilityLabel("Pinned") }
            if item.alertLead != nil { Image(systemName: "bell.fill").accessibilityLabel("Reminder") }
            if item.priority.rank < 3 { Text(item.priority.label).foregroundStyle(item.priority.tint) }
        }.font(.caption.weight(.medium)).foregroundStyle(item.status.accent)
    }
}
