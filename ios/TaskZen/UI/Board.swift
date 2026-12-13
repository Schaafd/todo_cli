import SwiftUI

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
                    .frame(width: 44, height: 44).contentShape(Rectangle())
            }.accessibilityLabel("More options").accessibilityIdentifier("more")
        }.padding(.leading, 20).padding(.trailing, 10)
            .padding(.top, compact ? 0 : 13).padding(.bottom, compact ? 0 : 22)
    }
}

/// A single landing area covers the entire row, including the spaces
/// between the buttons. Measure the actual positions for Dynamic Type and RTL.
private struct StatusStrip: View {
    @EnvironmentObject private var desk: Desk
    @Namespace private var space
    @State private var centers: [StateOfTask: CGFloat] = [:]
    @State private var hovered: StateOfTask?
    let columns: [StateOfTask: [Item]]
    let visible: StateOfTask?
    let compact: Bool
    let inline: Bool
    let captioned: Bool
    let go: (StateOfTask) -> Void

    var body: some View {
        HStack(spacing: 6) {
            ForEach(StateOfTask.columns, id: \.self) { status in
                StatusTarget(hovered: hovered == status, status: status, count: columns[status, default: []].count,
                             active: status == visible, inline: inline, captioned: captioned) { go(status) }
                    .onGeometryChange(for: CGFloat.self) { $0.frame(in: .named(space)).midX } action: {
                        centers[status] = $0
                    }
            }
        }
        .padding(.horizontal, 15).padding(.bottom, compact ? 5 : 12)
        .coordinateSpace(name: space)
        .contentShape(Rectangle())
        .onDrop(of: [TaskDrag.contentType], delegate: StatusDrop(desk: desk, centers: centers, hovered: $hovered))
    }
}

struct StatusDrop: DropDelegate {
    let desk: Desk
    let centers: [StateOfTask: CGFloat]
    @Binding var hovered: StateOfTask?

    func target(at x: CGFloat) -> StateOfTask? {
        guard x.isFinite else { return nil }
        // Break an exact tie consistently in visual order.
        return centers.min { (abs($0.value - x), $0.value) < (abs($1.value - x), $1.value) }?.key
    }

    func dropEntered(info: DropInfo) { hovered = target(at: info.location.x) }
    func dropExited(info: DropInfo) { hovered = nil }
    func dropUpdated(info: DropInfo) -> DropProposal? {
        let next = target(at: info.location.x)
        if hovered != next { hovered = next }
        return DropProposal(operation: next == nil ? .cancel : .move)
    }

    func performDrop(info: DropInfo) -> Bool {
        hovered = nil
        let providers = info.itemProviders(for: [TaskDrag.contentType])
        guard providers.count == 1, let provider = providers.first, let status = target(at: info.location.x) else {
            return false
        }
        _ = provider.loadTransferable(type: TaskDrag.self) { [weak desk] result in
            Task { @MainActor in
                guard let desk else { return }
                switch result {
                case .success(let token): _ = desk.accept([token], status: status)
                case .failure: desk.library.inform("Couldn't move this card. Drag it again.")
                }
            }
        }
        return true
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
    @State private var hovered = false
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
                .dropDestination(for: TaskDrag.self) { tokens, _ in
                    desk.accept(tokens, status: status)
                } isTargeted: { hovered = $0 }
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
                        .dropDestination(for: TaskDrag.self) { tokens, _ in
                            desk.accept(tokens, status: status)
                        } isTargeted: { hovered = $0 }
                    }.padding(.horizontal, 10).padding(.bottom, 14)
                }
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
            Button { desk.selection = item.id; desk.openEditor(item) } label: {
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
            }.buttonStyle(.plain).accessibilityIdentifier("task-\(item.id)")
                // The text owns the drag. The checkmark and overflow menu
                // are separate controls with their own long-press behavior.
                .onDrag { desk.token(item).provider() } preview: { DragPreview(item: item) }
                .accessibilityHint("Edit task. Drag to a status or choose a move action.")
                .accessibilityActions { moves }
            Menu {
                Section("Move to") { moves }
                Divider()
                ItemMenu(item: item)
            } label: {
                Image(systemName: "ellipsis").font(.headline).frame(width: 44, height: 44).contentShape(Rectangle())
            }.accessibilityLabel("Move or edit \(item.title)").accessibilityIdentifier("card-menu-\(item.id)")
        }.padding(2)
            .background(Color.white.opacity(active ? 0.13 : 0.075), in: RoundedRectangle(cornerRadius: 16))
            .background(Color.ink.opacity(0.72), in: RoundedRectangle(cornerRadius: 16))
            .overlay(RoundedRectangle(cornerRadius: 16)
                .strokeBorder(active ? item.status.accent : Color.white.opacity(0.15), lineWidth: active ? 1.4 : 0.6))
            .contentShape(Rectangle())
            .modifier(RowDestination(item: item))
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
