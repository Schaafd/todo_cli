import SwiftUI

/// Mask a second copy of the same typeset text so each line of a wrapped
/// title gets its own strike, even with large text and right-to-left layout.
struct TaskTitle: View {
    @EnvironmentObject private var desk: Desk
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var drawn = false
    let item: Item

    var body: some View {
        let animate = !reduced && desk.isFinishing(item)
        Text(item.title)
            .strikethrough(item.done && !animate)
            .overlay(alignment: .leading) {
                if animate {
                    Text(item.title)
                        .strikethrough(color: desk.terminal ? Color.jade : desk.surfaceScene.highlight)
                        .mask(alignment: .leading) {
                            Rectangle().scaleEffect(x: drawn ? 1 : 0, y: 1, anchor: .leading)
                        }
                        .accessibilityHidden(true).allowsHitTesting(false)
                        .onAppear { withAnimation(.easeInOut(duration: 0.38)) { drawn = true } }
                        .onDisappear { drawn = false }
                }
            }
    }
}

struct CheckButton: View {
    @EnvironmentObject private var desk: Desk
    let item: Item
    var terminal = false
    var body: some View {
        GeometryReader { geo in
            let picked = desk.picked.contains(item.id)
            Button {
                if desk.picking {
                    if picked { desk.picked.remove(item.id) }
                    else { desk.picked.insert(item.id) }
                } else {
                    let frame = geo.frame(in: .named("workspace"))
                    desk.toggle(item, at: CGPoint(x: frame.midX, y: frame.midY))
                }
            } label: {
                Group {
                    if desk.picking {
                        Image(systemName: picked ? "checkmark.square.fill" : "square")
                            .font(.title2).foregroundStyle(desk.surfaceScene.highlight)
                    } else if terminal {
                        Text("[\(item.status.mark)]").font(.system(.callout, design: .monospaced).weight(.semibold))
                            .foregroundStyle(item.done ? Color.jade : item.priority.tint)
                            .lineLimit(1).minimumScaleFactor(0.35)
                    } else {
                        Image(systemName: item.status.symbol)
                            .font(.system(size: 24, weight: .light))
                            .foregroundStyle(item.done ? desk.surfaceScene.highlight :
                                              item.status == .blocked ? Color.sun : .white.opacity(0.91))
                    }
                }.frame(maxWidth: .infinity, maxHeight: .infinity).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel((desk.picking ? (picked ? "Deselect " : "Select ") : (item.done ? "Reopen " : "Complete ")) + item.title)
            .accessibilityValue(item.status.label)
            .accessibilityIdentifier("toggle-\(item.id)")
        }
        .frame(width: 44, height: 48)
    }
}

struct ItemMenu: View {
    @EnvironmentObject private var desk: Desk
    let item: Item

    var body: some View {
        Button { desk.openEditor(item) } label: { Label("Edit", systemImage: "square.and.pencil") }
        Button { desk.show(.details(item.id)) } label: { Label("Details", systemImage: "info.circle") }
        Button { desk.pin(item) } label: {
            Label(item.pinned ? "Unpin" : "Pin", systemImage: item.pinned ? "pin.slash" : "pin")
        }
        if item.open {
            Button {
                desk.selection = item.id
                desk.show(.focus)
            } label: { Label("Focus on this", systemImage: "timer") }
        }
        Button {
            _ = desk.library.edit(item.archived ? "Unarchived" : "Archived") { book in
                var value = try book.item(item.id)
                value.archived.toggle()
                try book.save(value)
            }
        } label: {
            Label(item.archived ? "Unarchive" : "Archive", systemImage: "archivebox")
        }
        Button(role: .destructive) { desk.deletion = item } label: { Label("Delete", systemImage: "trash") }
    }
}

struct CalmRow: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk
    @Environment(\.dynamicTypeSize) private var type
    var item: Item
    var children: [Item]
    var today: String
    var wide: Bool
    var compact: Bool { library.settings.compact && !type.isAccessibilitySize }

    private var subtitle: String {
        var bits: [String] = []
        if desk.project == nil { bits.append(library.book.label(item.project)) }
        if item.status != .pending && !item.done { bits.append(item.status.label) }
        if let minutes = item.estimate, minutes > 0 { bits.append("\(minutes) min") }
        if !children.isEmpty {
            let label = children.count == 1 ? "subtask" : "subtasks"
            bits.append("\(children.filter(\.done).count)/\(children.count) \(label)")
        }
        if let value = item.deadline(now: desk.date), desk.lens != .today {
            bits.insert(value, at: 0)
        } else if let clock = item.dueInstant {
            bits.insert(clock.formatted(date: .omitted, time: .shortened), at: 0)
        }
        if let lead = item.alertLead, lead != .onTime { bits.append("Reminder · " + lead.title) }
        if type.isAccessibilitySize && item.pinned { bits.append("Pinned") }
        if item.priority.rank < 3 { bits.append(item.priority.rawValue.capitalized) }
        return bits.joined(separator: "  ·  ")
    }

    var body: some View {
        let selected = desk.picking ? desk.picked.contains(item.id) : desk.selection == item.id
        HStack(alignment: type.isAccessibilitySize ? .top : .center, spacing: 4) {
            CheckButton(item: item)
            Button {
                desk.keyboardSelection = false
                desk.selection = item.id
                if desk.picking {
                    if selected { desk.picked.remove(item.id) } else { desk.picked.insert(item.id) }
                } else if !wide || selected { desk.openEditor(item) }
            } label: {
                HStack(spacing: 8) {
                    VStack(alignment: .leading, spacing: 5) {
                        HStack(alignment: .firstTextBaseline, spacing: 6) {
                            if item.parent != nil {
                                Image(systemName: "arrow.turn.down.right").foregroundStyle(.white.opacity(0.8))
                            }
                            TaskTitle(item: item).font(compact ? .callout : .body)
                                .foregroundStyle(.white.opacity(item.done ? 0.8 : 1))
                                .lineLimit(type.isAccessibilitySize ? nil : 3).multilineTextAlignment(.leading)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        if (!compact || item.clock != nil) && !subtitle.isEmpty {
                            Text(subtitle).font(.footnote)
                                .foregroundStyle((item.open && (item.due ?? "~") < today) ? Color.sun : .white.opacity(0.78))
                                .multilineTextAlignment(.leading)
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading)
                    if let lead = item.alertLead {
                        Image(systemName: "bell.fill").font(.caption).foregroundStyle(desk.surfaceScene.highlight)
                            .accessibilityLabel("Reminder · " + lead.title)
                            .accessibilityHidden(lead != .onTime)
                    }
                    if item.pinned && !type.isAccessibilitySize {
                        Image(systemName: "pin.fill").font(.footnote).foregroundStyle(Color.sun).rotationEffect(.degrees(24))
                            .accessibilityLabel("Pinned")
                    }
                    if item.priority == .critical && !type.isAccessibilitySize {
                        Image(systemName: "exclamationmark.2").foregroundStyle(Color.coral).font(.caption.bold())
                            .accessibilityLabel("Critical")
                    }
                }
                .frame(minHeight: compact ? 44 : 50).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("task-\(item.id)")
            .accessibilityAddTraits(selected && (wide || desk.picking) ? .isSelected : [])
            .accessibilityHint(desk.picking ? "Toggle selection" : wide && !selected ? "Select this row" : "Edit task. Touch and hold for more actions.")
            .accessibilityActions { ItemMenu(item: item) }
            .contextMenu { ItemMenu(item: item) }
            if library.settings.order == .manual && !desk.picking { ReorderHandle(item: item) }
        }
        .padding(.vertical, compact ? 0 : 7)
        .modifier(MoveDestination(item: item))
        .padding(.trailing, 10)
        .overlay(alignment: .bottom) { Divider().overlay(.white.opacity(0.14)).padding(.leading, 48) }
        .background {
            if selected && (wide || desk.picking || desk.keyboardSelection) {
                RoundedRectangle(cornerRadius: 14).fill(desk.surfaceScene.highlight.opacity(0.13))
                    .overlay(RoundedRectangle(cornerRadius: 14).strokeBorder(desk.surfaceScene.highlight.opacity(0.52)))
            }
        }
    }
}

struct EmptyAgenda: View {
    @EnvironmentObject private var desk: Desk
    let agenda: Agenda
    @Environment(\.dynamicTypeSize) private var type
    var body: some View {
        VStack(spacing: 12) {
            if let problem = agenda.problem {
                Text(problem).multilineTextAlignment(.center)
            } else {
                Text(!desk.query.isEmpty ? "No matches" : desk.lens == .open && desk.library.book.items.isEmpty
                     ? "A quiet beginning" : desk.lens == .today || desk.lens == .overdue ? "Nothing due here" : "All clear")
                    .font(desk.terminal ? .system(.headline, design: .monospaced) : .system(.title2, design: .serif))
                    .foregroundStyle(Color.cream)
            }
            let layout = type.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 10)) : AnyLayout(HStackLayout(spacing: 16))
            layout {
                if !desk.query.isEmpty {
                    Button("Clear filter") { desk.query = ""; desk.selectFirst() }
                } else {
                    Button { desk.show(.quick) } label: { Label("Add a task", systemImage: "plus") }
                    if desk.lens != .open || desk.project != nil {
                        Button("All open") { desk.choose(.open) }
                    } else if desk.library.book.items.isEmpty {
                        Button("Connect lists") { desk.show(.sync) }
                    }
                }
            }.font(.subheadline.weight(.medium)).tint(desk.terminal ? Color.jade : desk.surfaceScene.highlight)
                .buttonStyle(.bordered).buttonBorderShape(.capsule)
        }.frame(maxWidth: .infinity).padding(.vertical, 26)
    }
}

struct ListHeading: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    let agenda: Agenda
    var body: some View {
        HStack(spacing: 8) {
            if desk.picking {
                Text("\(desk.picked.count) selected").font(.subheadline)
                Spacer()
                Button("All") { desk.picked = Set(agenda.rows.map(\.id)) }
                Button("Cancel") { desk.picking = false; desk.picked = [] }
            } else {
                Button {
                    desk.show(.insights)
                } label: {
                    HStack(spacing: 9) {
                        if agenda.showsListProgress && agenda.listTotal > 0 {
                            ZStack {
                                Circle().stroke(.white.opacity(0.24), lineWidth: 2.6)
                                Circle().trim(from: 0, to: agenda.listProgress)
                                    .stroke(desk.surfaceScene.highlight, style: StrokeStyle(lineWidth: 2.6, lineCap: .round))
                                    .rotationEffect(.degrees(-90))
                            }.frame(width: 18, height: 18)
                            ViewThatFits(in: .horizontal) {
                                Text("\(agenda.listDone) of \(agenda.listTotal) complete")
                                Text("\(agenda.listDone)/\(agenda.listTotal)")
                            }.font(.subheadline.weight(.medium)).foregroundStyle(.white.opacity(0.94))
                        } else {
                            Image(systemName: "chart.bar").accessibilityHidden(true)
                            Text(agenda.rows.count == 1 ? "1 task" : "\(agenda.rows.count) tasks")
                                .font(.subheadline.weight(.medium))
                        }
                    }.frame(minHeight: 44)
                }.buttonStyle(.plain).accessibilityHint("Open activity")
                Spacer(minLength: 0)
                BoardButton()
                Menu {
                    Picker("Sort by", selection: Binding(get: { library.settings.order }, set: { value in
                        library.preference(\.order, value)
                        desk.selectFirst()
                    })) {
                        ForEach(Order.allCases, id: \.self) { Text($0.label).tag($0) }
                    }
                    Button { desk.picking = true } label: { Label("Select tasks", systemImage: "checkmark.circle") }
                        .disabled(agenda.rows.isEmpty)
                    Button { desk.show(.search) } label: { Label("Filter", systemImage: "magnifyingglass") }
                    if desk.lens == .today { KeepTodayToggle() }
                    Button { Task { await library.sync() } } label: { Label("Sync now", systemImage: "arrow.triangle.2.circlepath") }
                        .disabled(!library.connected || library.working)
                } label: {
                    Image(systemName: "slider.horizontal.3").font(.body.weight(.medium))
                        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                        .frame(width: 44, height: 44).contentShape(Rectangle())
                }.accessibilityLabel("Sort, filter and select tasks")
                    .accessibilityShowsLargeContentViewer { Label("List options", systemImage: "slider.horizontal.3") }
            }
        }.tint(desk.surfaceScene.highlight).padding(.leading, 13)
        .padding(.trailing, desk.picking ? 8 : 0)
    }
}

struct FilterStrip: View {
    @EnvironmentObject private var desk: Desk
    var body: some View {
        HStack(spacing: 8) {
            Button { desk.show(.search) } label: {
                Label(desk.query, systemImage: "magnifyingglass").font(.subheadline).lineLimit(1)
            }
            Spacer()
            Button { desk.query = ""; desk.selectFirst() } label: {
                Image(systemName: "xmark.circle.fill").frame(width: 44, height: 44)
            }.accessibilityLabel("Clear filter")
        }.padding(.leading, 12).tint(desk.terminal ? Color.jade : desk.surfaceScene.highlight)
    }
}

struct CalmList: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @Environment(\.dynamicTypeSize) private var type
    let agenda: Agenda
    var height: CGFloat
    var wide: Bool
    var body: some View {
        let rows = desk.presentedRows(agenda)
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 0) {
                    if !wide { CalmHero(height: height, wide: false) }
                    ListHeading(agenda: agenda)
                    if !desk.query.isEmpty { FilterStrip() }
                    if rows.isEmpty { EmptyAgenda(agenda: agenda) }
                    ForEach(rows) { task in
                        CalmRow(item: task, children: agenda.children[task.id, default: []], today: agenda.today, wide: wide)
                            .id(task.id)
                    }.animation(desk.taskEditAnimation, value: library.revision)
                    Color.clear.frame(height: 24)
                }
                .padding(.horizontal, wide ? 20 : 15)
                .background(alignment: .top) {
                    if !wide {
                        GeometryReader { size in
                            let first = max(0, min(size.size.height, height - 25))
                            LinearGradient(colors: [.clear, desk.surfaceScene.shade.opacity(opaque || library.settings.contrast ? 1 : 0.72)],
                                           startPoint: .top, endPoint: .bottom)
                                .frame(height: 72).offset(y: first-40)
                            desk.surfaceScene.shade.opacity(opaque || library.settings.contrast ? 1 : 0.72)
                                .frame(height: max(0, size.size.height - first - 32) + 200).offset(y: first+32)
                        }
                    }
                }
            }
            .scrollIndicators(.hidden)
            .mask {
                VStack(spacing: 0) {
                    Color.white
                    LinearGradient(colors: [.white, .clear], startPoint: .top, endPoint: .bottom)
                        .frame(height: opaque ? 0 : 18)
                }
            }
            .refreshable { await library.sync() }
            .modifier(MoveSurface(board: false))
            .onChange(of: desk.jump) { _, id in
                if let id {
                    withAnimation(desk.reduceMotion ? nil : .easeInOut(duration: 0.22)) { proxy.scrollTo(id, anchor: .center) }
                    desk.jump = nil
                }
            }
        }
    }
}
