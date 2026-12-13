import SwiftUI

struct Wordmark: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    var narrow = false

    var body: some View {
        HStack(spacing: 9) {
            Button { desk.portal = true } label: {
                HStack(spacing: 11) {
                    Mark(size: 27)
                    if !narrow {
                        Text("TASK ZEN").font(.system(size: 12, weight: .semibold)).tracking(3.1)
                            .foregroundStyle(Color.cream).lineLimit(1)
                    }
                }.frame(minWidth: 44, minHeight: 44, alignment: .leading)
            }.buttonStyle(.plain).accessibilityLabel("Task Zen, open lists and projects")
            Spacer(minLength: 0)
            if library.review != nil || library.syncProblem != nil {
                Button { desk.show(.sync) } label: {
                    Image(systemName: "exclamationmark.icloud").foregroundStyle(Color.sun)
                        .frame(width: 44, height: 44)
                }.accessibilityLabel("Review sync")
            }
            SurfaceButton(symbol: sound.playing ? "waveform" : "music.note", title: sound.engaged ? "Pause soundscape" : "Play soundscape",
                          tint: sound.playing ? desk.scene.highlight : .white, filled: sound.playing) {
                sound.toggle(desk.scene, mix: library.settings.mix)
            }.contextMenu {
                Button("Soundscapes", systemImage: "waveform") { desk.show(.listening) }
                Button("Change scene", systemImage: "photo") { desk.show(.sound) }
            }.accessibilityIdentifier("music").accessibilityHint("Hold to mix music and nature sounds.")
                .accessibilityAction(named: "Open soundscapes") { desk.show(.listening) }
            Menu {
                ProfileShortcut(account: desk.account)
                Button { desk.show(.sound) } label: { Label("Scene & sound", systemImage: "photo") }
                Button { desk.show(.listening) } label: { Label("Soundscapes", systemImage: "waveform") }
                Button { desk.show(.insights) } label: { Label("Activity", systemImage: "chart.bar") }
                Button { desk.show(.sync) } label: { Label("Sync & backup", systemImage: "icloud") }
                Button { desk.show(.settings) } label: { Label("Settings", systemImage: "gearshape") }
                Divider()
                Button { desk.show(.batch(.tasks, "")) } label: { Label("Add multiple tasks", systemImage: "text.badge.plus") }
                Button { desk.openEditor() } label: { Label("Full editor", systemImage: "square.and.pencil") }
                Button { library.undo() } label: { Label("Undo", systemImage: "arrow.uturn.backward") }
                    .disabled(library.vault.history.isEmpty)
                Button { desk.show(.help) } label: { Label("Shortcuts", systemImage: "keyboard") }
            } label: {
                Image(systemName: "ellipsis").font(.system(size: 18, weight: .semibold))
                    .frame(width: 44, height: 44)
                    .background(.white.opacity(0.055), in: Circle())
                    .overlay(Circle().strokeBorder(.white.opacity(0.18), lineWidth: 0.7))
            }.accessibilityLabel("More options").accessibilityIdentifier("more")
        }
        .padding(.horizontal, narrow ? 14 : 22).padding(.vertical, 6)
    }
}

struct CalmHero: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    @ScaledMetric(relativeTo: .largeTitle) private var large = 49
    var height: CGFloat
    var wide: Bool

    var body: some View {
        VStack(spacing: 0) {
            if height > 112 {
                Text(desk.date.formatted(.dateTime.weekday(.wide).month(.abbreviated).day()).uppercased())
                    .font(.caption.weight(.semibold)).tracking(2.2)
                    .foregroundStyle(.white.opacity(0.83)).multilineTextAlignment(.center)
                    .padding(.bottom, 8).accessibilityAddTraits(.isHeader)
            }
            Button {
                desk.portal = true
            } label: {
                HStack(spacing: 11) {
                    Text(desk.currentName).font(.system(size: min(height > 112 ? 61 : 32, large), weight: .regular, design: .serif))
                        .multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.64)
                        .kerning(-1.2)
                    Image(systemName: "chevron.down").font(.system(size: 15, weight: .medium)).opacity(0.88)
                }.frame(minHeight: 44).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityHint("Choose a list or project").accessibilityIdentifier("current-list")
            if desk.project != nil && desk.lens != .open {
                Text(desk.lens.title).font(.headline).foregroundStyle(Color.cream)
            }
            if height >= (wide ? 145 : 198) && library.settings.quotes && !type.isAccessibilitySize { QuoteLine() }
            if !wide && !type.isAccessibilitySize {
                Spacer(minLength: 0)
            }
        }
        .padding(.top, height > 155 ? min(20, height * 0.068) : 0)
        .shadow(color: .black.opacity(0.48), radius: 9, y: 1)
        .frame(maxWidth: .infinity)
        .frame(minHeight: height, alignment: .top)
        .contentShape(Rectangle())
        .simultaneousGesture(DragGesture(minimumDistance: 38).onEnded { value in
            let dx = value.translation.width
            if abs(dx) > abs(value.translation.height) * 1.8 { desk.rotate(dx < 0 ? 1 : -1) }
        })
        .accessibilityAction(named: "Next list") { desk.rotate(1) }
        .accessibilityAction(named: "Previous list") { desk.rotate(-1) }
    }
}

struct Dock: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @Environment(\.dynamicTypeSize) private var type
    var compact = false

    var body: some View {
        HStack(spacing: compact ? 8 : 16) {
            HStack(spacing: 0) {
                key("circle.circle", "Portals", "portals") { desk.portal = true }
                key("magnifyingglass", "Search", "find") { desk.show(.search) }
                if let session = library.vault.session {
                    key(session.end == nil ? "pause.circle" : "timer", "Focus", "focus", busy: true) { desk.show(.focus) }
                        .accessibilityValue(session.end == nil ? "Paused" : "Running")
                } else {
                    key("timer", "Focus", "focus") { desk.show(.focus) }
                }
                key(desk.terminal ? "sun.horizon" : "terminal", desk.terminal ? "Calm" : "Terminal", "mode") { desk.toggleMode() }
            }
            .padding(.horizontal, compact ? 2 : 6)
            .padding(.vertical, 3)
            .background {
                if opaque { Capsule().fill(Color.ink) }
                else { Capsule().fill(.ultraThinMaterial) }
            }
            .overlay(Capsule().strokeBorder(.white.opacity(0.18), lineWidth: 0.8))
            Button { desk.show(.quick) } label: {
                Image(systemName: "plus").font(.system(size: 25, weight: .medium)).foregroundStyle(Color.ink)
                    .frame(width: compact ? 51 : 59, height: compact ? 51 : 59)
                    .background(desk.scene.highlight, in: Circle())
                    .overlay(Circle().strokeBorder(.white.opacity(0.5), lineWidth: 0.8))
                    .shadow(color: desk.scene.highlight.opacity(0.22), radius: 14, y: 4)
            }
            .buttonStyle(.plain).accessibilityLabel("Add task").accessibilityIdentifier("quick")
            .contextMenu {
                Button("Add multiple tasks") { desk.show(.batch(.tasks, "")) }
                Button("Full editor") { desk.openEditor() }
            }
        }
        .frame(maxWidth: 465)
        .padding(.horizontal, compact ? 12 : 20).padding(.top, 9).padding(.bottom, 10)
    }

    private func key(_ symbol: String, _ title: String, _ name: String, busy: Bool = false,
                     action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 4) {
                Image(systemName: symbol).font(.system(size: 19, weight: .regular))
                    .overlay(alignment: .topTrailing) {
                        if busy {
                            Circle().fill(Color.sun).frame(width: 5, height: 5).offset(x: 6)
                        }
                    }
                    .foregroundStyle(busy ? Color.sun : .white)
                if !compact && !type.isAccessibilitySize {
                    Text(title).font(.system(size: 10, weight: .medium))
                        .foregroundStyle(.white.opacity(0.92)).lineLimit(1).minimumScaleFactor(0.88)
                }
            }.frame(maxWidth: .infinity, minHeight: compact ? 46 : 53).contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityLabel(title).accessibilityIdentifier(name)
        .accessibilityShowsLargeContentViewer { Label(title, systemImage: symbol) }
    }
}

struct BulkActions: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    var body: some View {
        HStack {
            Button("Complete") {
                if library.edit("Completed selection", { book in
                    for id in desk.picked.sorted() where book.items[id]?.open == true { try book.toggle(id) }
                }) { finish(); desk.complete() }
            }
            Menu("Move") {
                ForEach(library.book.projectNames, id: \.self) { key in
                    Button(library.book.label(key)) {
                        bulk("Moved selection") { $0.project = key }
                    }
                }
            }
            Menu("More") {
                Button("Pin") { bulk("Pinned selection") { $0.pinned = true } }
                Button("Unpin") { bulk("Unpinned selection") { $0.pinned = false } }
                Button("Due today") { bulk("Rescheduled") { $0.due = Day.key() } }
                Button("Due tomorrow") { bulk("Rescheduled") { $0.due = Day.shift(1) } }
                Button("Archive") { bulk("Archived selection") { $0.archived = true } }
            }
        }
        .disabled(desk.picked.isEmpty)
        .buttonStyle(.bordered).tint(desk.scene.highlight).padding(.vertical)
    }
    private func bulk(_ label: String, change: (inout Item) -> Void) {
        if library.edit(label, { book in
            for id in desk.picked.sorted() {
                var item = try book.item(id)
                change(&item)
                try book.save(item)
            }
        }) { finish() }
    }
    private func finish() {
        desk.picking = false
        desk.picked = []
        desk.reconcileSelection()
    }
}

struct SanctuaryView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    var size: CGSize
    var wide: Bool
    var agenda: Agenda

    var body: some View {
        if wide {
            HStack(spacing: 0) {
                VStack(spacing: 0) {
                    Wordmark(narrow: size.width < 640 || (size.width < 758 && (library.syncProblem != nil || library.review != nil)))
                    ScrollView {
                        CalmHero(height: min(212, size.height * 0.30), wide: true)
                            .padding(.horizontal, 21)
                    }.scrollBounceBehavior(.basedOnSize)
                    Spacer(minLength: 0)
                    if let item = desk.selection.flatMap({ library.book.items[$0] }) {
                        VStack(spacing: 9) {
                            Text("IN VIEW").tracking(2.5).font(.caption2.weight(.medium))
                                .foregroundStyle(desk.scene.highlight)
                            Text(item.title).font(.system(.title3, design: .serif))
                                .multilineTextAlignment(.center).lineLimit(2)
                            Button("View details") { desk.show(.details(item.id)) }
                                .accessibilityIdentifier("wide-details-\(item.id)")
                                .font(.subheadline).tint(desk.scene.highlight).frame(minHeight: 44)
                        }.padding(.horizontal).padding(.bottom, 16)
                    }
                    if desk.picking { BulkActions() } else { Dock(compact: size.width < 686) }
                }.frame(width: floor(size.width * 0.45))
                VStack(spacing: 0) {
                    HStack {
                        Text(desk.project == nil ? "Tasks" : desk.lens.title)
                            .font(.system(.title, design: .serif)).lineLimit(1)
                        Spacer()
                        SurfaceButton(symbol: "arrow.uturn.backward", title: "Undo", action: library.undo)
                            .disabled(library.vault.history.isEmpty).opacity(library.vault.history.isEmpty ? 0.4 : 1)
                    }.padding(.horizontal, 28).padding(.top, 18)
                    CalmList(agenda: agenda, height: 0, wide: true).id(scopeID)
                }
                .background(desk.scene.shade.opacity(library.settings.contrast ? 1 : 0.90))
                .clipShape(RoundedRectangle(cornerRadius: 29, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 29, style: .continuous).strokeBorder(.white.opacity(0.12)))
                .padding(.trailing, 10).padding(.vertical, 10)
            }
        } else {
            VStack(spacing: 0) {
                Wordmark(narrow: size.width < 350 || type.isAccessibilitySize)
                CalmList(agenda: agenda, height: heroHeight, wide: false).id(scopeID)
                if desk.picking { BulkActions() }
                else { Dock(compact: size.width < 345 || size.height < 490) }
            }
        }
    }
    private var heroHeight: CGFloat {
        if size.height < 460 { return 64 }
        return min(size.height * 0.383, 420)
    }
    private var scopeID: String { "\(desk.project ?? "")|\(desk.lens.rawValue)" }
}
