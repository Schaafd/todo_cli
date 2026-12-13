import SwiftUI

struct Terminal: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    let agenda: Agenda
    var size: CGSize
    var wide: Bool
    var short: Bool { size.height < 505 }
    private var largeText: Bool { type.isAccessibilitySize && size.width < 565 }

    var body: some View {
        VStack(spacing: 0) {
            lineOne
            if !short && !type.isAccessibilitySize { banner }
            if type.isAccessibilitySize { viewMenu } else { tabs }
            if !desk.query.isEmpty { FilterStrip() }
            HStack(spacing: 0) {
                terminalList
                if wide {
                    Divider().overlay(.white.opacity(0.2))
                    inspector.frame(width: size.width * 0.37)
                }
            }
            Rectangle().fill(Color.sky.opacity(0.20)).frame(height: 1)
            if !short { prompt }
            bottom
        }
        .font(.system(.subheadline, design: .monospaced))
        .tint(Color.jade)
    }

    private var lineOne: some View {
        HStack(spacing: 6) {
            Button { desk.toggleMode() } label: {
                HStack(spacing: 7) {
                    Image(systemName: "sun.horizon").foregroundStyle(Color.sun)
                    if !largeText { Text("calm").fontWeight(.medium) }
                }.frame(minWidth: 44, minHeight: 44)
            }.accessibilityIdentifier("mode").accessibilityLabel("Calm mode")
                .accessibilityShowsLargeContentViewer { Label("Calm mode", systemImage: "sun.horizon") }
            Spacer()
            Button { desk.portal = true } label: {
                Group {
                    if largeText { Image(systemName: "circle.circle") }
                    else { Text("~/\(desk.project ?? "zen")").lineLimit(1) }
                }.foregroundStyle(Color.sky).frame(minWidth: 44, minHeight: 44)
            }.accessibilityLabel("Open portals").accessibilityValue(desk.currentName)
                .accessibilityShowsLargeContentViewer { Label("Portals", systemImage: "circle.circle") }
            Spacer()
            BoardButton()
            Button { desk.show(.help) } label: {
                Text(largeText ? "?" : "[?]").foregroundStyle(Color.lilac).frame(minWidth: 44, minHeight: 44)
            }.accessibilityLabel("Help")
                .accessibilityShowsLargeContentViewer { Label("Help", systemImage: "questionmark.circle") }
            Button { desk.show(.settings) } label: {
                Image(systemName: "gearshape").foregroundStyle(.white).frame(width: 44, height: 44)
            }.accessibilityLabel("Settings")
                .accessibilityShowsLargeContentViewer { Label("Settings", systemImage: "gearshape") }
        }.padding(.leading, 16).padding(.trailing, 6)
            .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
    }

    private var banner: some View {
        Button { desk.show(.insights) } label: {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 9) {
                    VStack(alignment: .leading, spacing: -1.0) {
                        Text("▀█▀ ▄▀▄ █▀▀ █▄▀   ▀▀█ █▀▀ █▄ █").foregroundStyle(Color.jade)
                        Text(" █  █▀█ ▀▀█ █▀▄    █  █▀▀ █ ▀█").foregroundStyle(Color.sky)
                        Text(" ▀  ▀ ▀ ▀▀▀ ▀ ▀   ▀▀▀ ▀▀▀ ▀  ▀").foregroundStyle(Color.lilac)
                    }
                    .font(.system(size: size.width < 370 ? 10 : 12, weight: .regular, design: .monospaced))
                    .lineLimit(1).minimumScaleFactor(0.8)
                    .accessibilityElement(children: .ignore).accessibilityLabel("Task Zen")
                    Spacer()
                    if !type.isAccessibilitySize && size.width > 325 {
                        VStack(spacing: 3) {
                            Text(agenda.open == 0 ? "(^o^)" : "(^_^)").foregroundStyle(Color.sun)
                            Text(agenda.open == 0 ? "clear!" : "steady").font(.system(size: 11, design: .monospaced))
                                .foregroundStyle(Color.dim)
                        }.accessibilityHidden(true)
                    }
                }
                HStack(spacing: 10) {
                    Text("\(agenda.open) open").foregroundStyle(.white)
                    Text("\(agenda.counts[.overdue, default: 0]) late").foregroundStyle(Color.coral)
                    ProgressView(value: agenda.progress).tint(Color.jade).frame(minWidth: 28)
                    Text(agenda.progress, format: .percent.precision(.fractionLength(0))).foregroundStyle(Color.jade)
                }.font(.system(.caption, design: .monospaced).weight(.medium))
            }
            .padding(.horizontal, 18).padding(.top, 10).padding(.bottom, 15)
        }.buttonStyle(.plain)
    }

    // The scrolling strip can be wider than the entire screen at AX sizes.
    // Keep the active view visible, with all of the other views one tap away.
    private var viewMenu: some View {
        Menu {
            ForEach(Lens.allCases) { view in
                Button {
                    desk.choose(view, project: desk.project)
                } label: {
                    Label("\(view.title) (\(agenda.counts[view, default: 0]))",
                          systemImage: desk.lens == view ? "checkmark" : view.icon)
                }
            }
        } label: {
            HStack {
                Text(desk.lens.title.lowercased()).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
                Image(systemName: "chevron.down").imageScale(.small)
            }
            .font(.system(.footnote, design: .monospaced).weight(.medium))
            .foregroundStyle(Color.console).padding(.horizontal, 12).frame(minHeight: 44)
            .background(Color.jade, in: RoundedRectangle(cornerRadius: 6))
        }
        .accessibilityIdentifier("terminal-view-\(desk.lens.rawValue)")
        .accessibilityLabel("Change list").accessibilityValue(desk.lens.title)
        .padding(.horizontal, 12).padding(.vertical, 4)
    }

    private var tabs: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal) {
                HStack(spacing: 5) {
                    ForEach(Lens.allCases) { view in
                        let selected = desk.lens == view
                        Button {
                            desk.choose(view, project: desk.project)
                        } label: {
                            HStack(spacing: 7) {
                                if view.rawValue <= 9 { Text("\(view.rawValue)").opacity(0.78) }
                                Text(view.title.lowercased()).fontWeight(.medium)
                                Text("\(agenda.counts[view, default: 0])").opacity(0.82)
                            }
                            .font(.system(.footnote, design: .monospaced))
                            .foregroundStyle(selected ? Color.console : Color.dim)
                            .padding(.horizontal, 11).frame(minHeight: 33)
                            .background(selected ? Color.jade : Color.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 5))
                            .frame(minHeight: 44)
                        }.buttonStyle(.plain).accessibilityAddTraits(selected ? .isSelected : [])
                            .id(view).accessibilityIdentifier("terminal-view-\(view.rawValue)")
                    }
                }.padding(.horizontal, 12)
            }.scrollIndicators(.hidden).clipped()
            .onChange(of: desk.lens, initial: true) { _, selected in proxy.scrollTo(selected, anchor: .center) }
        }
    }

    private var terminalList: some View {
        VStack(spacing: 0) {
            if !short {
                HStack {
                    Text(agenda.rows.count == 1 ? "1 row" : "\(agenda.rows.count) rows")
                        .foregroundStyle(Color.dim).lineLimit(1)
                    Spacer()
                    Button { desk.cycleSort() } label: {
                        let sort = library.settings.order.label.lowercased()
                        if largeText { Image(systemName: "arrow.up.arrow.down").frame(width: 44, height: 44) }
                        else { Label(sort, systemImage: "arrow.up.arrow.down").frame(minHeight: 44) }
                    }.accessibilityLabel("Change sort")
                    .accessibilityValue(library.settings.order.label)
                }.font(.system(.caption, design: .monospaced))
                    .padding(.horizontal, 17)
            }
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(spacing: 2) {
                        if agenda.rows.isEmpty { EmptyAgenda(agenda: agenda) }
                        ForEach(agenda.rows) { item in
                            TerminalRow(item: item, wide: wide, today: agenda.today)
                                .id(item.id)
                                .transition(desk.reduceMotion ? .identity : .opacity.animation(.easeOut(duration: 0.12)))
                        }
                        if !agenda.rows.isEmpty {
                            Text("· end ·").font(.system(.caption2, design: .monospaced)).foregroundStyle(Color.dim)
                                .padding(.vertical, 16).accessibilityHidden(true)
                        }
                    }.padding(.horizontal, 9)
                }
                .refreshable { await library.sync() }
                .modifier(MoveSurface(board: false))
                .onChange(of: desk.jump) { _, target in
                    if let target { proxy.scrollTo(target, anchor: .center); desk.jump = nil }
                }
                .onChange(of: desk.lens) { _, _ in
                    if let first = agenda.rows.first { proxy.scrollTo(first.id, anchor: .top) }
                }
            }
        }
    }

    private var inspector: some View {
        ScrollView {
            if let id = desk.selection, let item = library.book.items[id] {
                VStack(alignment: .leading, spacing: 14) {
                    Text("INSPECT / \(String(id))").foregroundStyle(Color.lilac)
                    Text(item.title).font(.system(.headline, design: .monospaced))
                    Text(item.status.rawValue).foregroundStyle(Color.sky)
                    if let due = item.deadline() { Text("!\(due)") }
                    if let lead = item.alertLead { Label(lead.title, systemImage: "bell") }
                    Text("#\(item.project)").foregroundStyle(Color.jade)
                    ForEach(["description", "tags", "context", "assignees", "notes"], id: \.self) { key in
                        let value = item.text(key).nonempty ?? item.strings(key).joined(separator: ", ")
                        if !value.isEmpty {
                            Text("\(key)\n\(value)").foregroundStyle(Color.dim)
                        }
                    }
                    Button("[e] edit") { desk.openEditor(item) }.frame(minHeight: 44)
                        .accessibilityIdentifier("wide-edit-\(id)")
                    Button("[p] \(item.pinned ? "unpin" : "pin")") { desk.pin(item) }.frame(minHeight: 44)
                }.frame(maxWidth: .infinity, alignment: .leading).padding(18)
            }
        }
    }

    private var prompt: some View {
        Button { desk.show(.command) } label: {
            HStack(spacing: 7) {
                if !largeText { Text("zen").foregroundStyle(Color.jade).bold() }
                Text("❯").foregroundStyle(Color.lilac)
                Text(largeText ? "command" : "type a command").foregroundStyle(Color.dim)
                    .lineLimit(1).minimumScaleFactor(0.75)
                RoundedRectangle(cornerRadius: 1).fill(Color.jade).frame(width: 8, height: 15)
                Spacer()
                if !largeText { Image(systemName: "return").foregroundStyle(Color.dim) }
            }
            .padding(.horizontal, 15).frame(minHeight: 49).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityLabel("Enter a command").accessibilityIdentifier("prompt")
    }

    private var bottom: some View {
        HStack(spacing: 0) {
            function("a", "Add") { desk.show(.quick) }
            function("/", "Find") { desk.show(.search) }
            if short { function(":", "Run") { desk.show(.command) } }
            function("u", "Undo") { library.undo() }
            function("v", "Lists") { desk.portal = true }
            if !short { function("r", "Sync") { desk.show(.sync) } }
        }
        .padding(.vertical, 3)
        .zenGlass(RoundedRectangle(cornerRadius: 19), tint: .jade.opacity(0.055), interactive: false)
        .padding(.horizontal, 10).padding(.bottom, 5)
    }

    private func function(_ key: String, _ name: String, body: @escaping () -> Void) -> some View {
        Button(action: body) {
            VStack(spacing: 5) {
                Text(key).foregroundStyle(Color.jade).font(.system(size: 15, weight: .semibold, design: .monospaced))
                Text(name).font(.system(size: 11, design: .monospaced)).foregroundStyle(.white.opacity(0.85))
            }.frame(maxWidth: .infinity, minHeight: 49).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityLabel(name)
            .accessibilityShowsLargeContentViewer { Text(name) }
    }
}

private struct TerminalRow: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    var item: Item
    var wide: Bool
    var today: String
    @Environment(\.dynamicTypeSize) private var type
    private var selected: Bool { desk.selection == item.id }

    private var badges: some View {
        HStack(spacing: 6) {
            if item.pinned { Image(systemName: "pin.fill").font(.caption2).foregroundStyle(Color.sun) }
            Text("P\(item.priority.rank)").foregroundStyle(item.priority.tint)
        }
    }

    private var spokenDate: String {
        let deadline = item.deadline(now: desk.date) ?? "No due date"
        return deadline + (item.alertLead.map { ", reminder " + $0.title } ?? "")
    }

    private var metadata: some View {
        let deadline = item.deadline(now: desk.date) ?? ""
        let dueColor = item.open && (item.due ?? "~") < today ? Color.coral : Color.lilac
        return ViewThatFits(in: .horizontal) {
            if !type.isAccessibilitySize {
                HStack(spacing: 8) {
                    Text(String(item.id)).foregroundStyle(Color.dim)
                    Text("#\(item.project)").foregroundStyle(Color.sky)
                    if item.due != nil { Text(deadline).foregroundStyle(dueColor) }
                    if item.alertLead != nil { Image(systemName: "bell").foregroundStyle(Color.sun) }
                }.fixedSize(horizontal: true, vertical: false)
            }
            VStack(alignment: .leading, spacing: 3) {
                Text("\(String(item.id)) · #\(item.project)").foregroundStyle(Color.sky)
                if item.due != nil {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text(deadline).foregroundStyle(dueColor)
                        if item.alertLead != nil { Image(systemName: "bell").foregroundStyle(Color.sun) }
                    }
                }
            }.multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
        }.font(.system(.caption, design: .monospaced))
    }

    var body: some View {
        HStack(alignment: type.isAccessibilitySize ? .top : .center, spacing: 1) {
            RoundedRectangle(cornerRadius: 2).fill(selected ? Color.jade : .clear).frame(width: 3)
            CheckButton(item: item, terminal: true)
            if desk.library.settings.order == .manual { ReorderHandle(item: item) }
            Button {
                if selected || !wide { desk.openEditor(item) }
                desk.selection = item.id
            } label: {
                VStack(alignment: .leading, spacing: 5) {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(item.title).font(.system(.callout, design: .monospaced))
                            .foregroundStyle(.white).multilineTextAlignment(.leading).lineLimit(type.isAccessibilitySize ? nil : 3).strikethrough(item.done)
                        Spacer(minLength: 0)
                        if !type.isAccessibilitySize { badges }
                    }
                    if type.isAccessibilitySize { badges.font(.system(.caption, design: .monospaced)) }
                    if !library.settings.compact || item.clock != nil {
                        metadata
                    }
                }.padding(.vertical, 10).padding(.trailing, 10).frame(minHeight: 45).contentShape(Rectangle())
            }
            .buttonStyle(.plain).contextMenu { ItemMenu(item: item) }
            .accessibilityActions { ItemMenu(item: item) }
            .accessibilityLabel("Task \(String(item.id)), \(item.title), \(item.priority.label), \(item.status.label), \(item.project)\(item.pinned ? ", pinned" : "")")
            .accessibilityValue(spokenDate)
            .accessibilityAddTraits(selected ? .isSelected : [])
            .accessibilityHint(wide && !selected ? "Select this row" : "Edit task")
            .accessibilityIdentifier("task-\(item.id)")
        }
        .modifier(MoveDestination(item: item))
        .background(selected ? Color.jade.opacity(0.12) : Color.clear, in: RoundedRectangle(cornerRadius: 6))
    }
}
