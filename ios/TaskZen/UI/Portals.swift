import SwiftUI

struct Portals: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @State private var tab: Int
    @State private var filter = ""
    let size: CGSize

    init(size: CGSize, projects: Bool) {
        self.size = size
        _tab = State(initialValue: projects ? 1 : 0)
    }

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                Text("Portals").font(.system(.largeTitle, design: .serif))
                Spacer()
                SurfaceButton(symbol: "plus", title: "New project") { desk.show(.project) }
                SurfaceButton(symbol: "xmark", title: "Close portals") { desk.portal = false }
                    .keyboardShortcut(.cancelAction)
            }.zenGlassGroup().padding(.top, 10)
            Picker("Portals", selection: $tab) {
                Text("Lists").tag(0)
                Text("Projects").tag(1)
            }
            .pickerStyle(.segmented).padding(.vertical, 8)
            if tab == 0 { lists }
            else { projects }
        }
        .padding(.horizontal, 22)
        .frame(maxWidth: 850)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background {
            if !opaque { Rectangle().fill(.ultraThinMaterial).ignoresSafeArea() }
            (desk.terminal ? Color.console : desk.scene.shade).opacity(opaque ? 1 : 0.78).ignoresSafeArea()
        }
        .accessibilityAddTraits(.isModal)
        .accessibilityAction(.escape) { desk.portal = false }
    }

    private var lists: some View {
        let all = desk.project == nil ? desk.agenda : Agenda(library.book, lens: .open, project: nil, order: .id, query: "")
        return ScrollView {
            LazyVStack(alignment: .leading, spacing: 2) {
                if let key = desk.project {
                    groupTitle("Within \(library.book.label(key))")
                    lensGrid(desk.agenda, for: key)
                    groupTitle("Across projects")
                }
                lensGrid(all, for: nil)
                if !library.vault.queries.isEmpty {
                    groupTitle("Saved searches")
                    ForEach(library.vault.queries.keys.sorted(), id: \.self) { name in
                        HStack {
                            Button {
                                desk.choose(.everything, filter: library.vault.queries[name] ?? "")
                            } label: {
                                Label(name, systemImage: "magnifyingglass")
                                    .frame(maxWidth: .infinity, minHeight: 48, alignment: .leading)
                            }
                            Button(role: .destructive) {
                                library.change { $0.queries[name] = nil }
                            } label: {
                                Image(systemName: "minus.circle").frame(width: 44, height: 44)
                            }.accessibilityLabel("Remove saved search \(name)")
                        }
                    }
                }
            }.padding(.bottom, 28)
        }.scrollIndicators(.hidden)
    }

    private func groupTitle(_ text: String) -> some View {
        Text(text.uppercased()).font(.caption.weight(.semibold)).tracking(1.6)
            .foregroundStyle(desk.scene.highlight).padding(.top, 18).padding(.bottom, 8)
    }

    private func lensGrid(_ agenda: Agenda, for key: String?) -> some View {
        let cols = Array(repeating: GridItem(.flexible(), spacing: 20), count: size.width > 632 && !type.isAccessibilitySize ? 2 : 1)
        return LazyVGrid(columns: cols, spacing: 2) {
            ForEach(Lens.allCases) { lens in
                let chosen = key == desk.project && lens == desk.lens
                Button { desk.choose(lens, project: key) } label: {
                    HStack(spacing: 11) {
                        if desk.terminal {
                            Text(lens.rawValue < 10 ? "[\(lens.rawValue)]" : "[·]").foregroundStyle(Color.jade)
                                .font(.system(.body, design: .monospaced))
                        } else {
                            CircularPhoto(scene: desk.background(lens, project: key), size: 36, active: chosen)
                                .overlay {
                                    Image(systemName: lens.icon).font(.system(size: 16, weight: .medium))
                                        .foregroundStyle(.white).frame(width: 32, height: 32)
                                        .background(.black.opacity(0.46), in: Circle())
                                }
                        }
                        Text(lens.title).font(desk.terminal ? .system(.body, design: .monospaced) : .body)
                        Spacer(minLength: 0)
                        Text("\(agenda.counts[lens, default: 0])").monospacedDigit()
                            .foregroundStyle(chosen ? desk.scene.highlight : .white.opacity(0.80))
                    }
                    .padding(.horizontal, 8).frame(minHeight: 52).contentShape(Rectangle())
                    .overlay(alignment: .bottom) {
                        Rectangle().fill(.white.opacity(0.12)).frame(height: 0.7).padding(.leading, 63)
                    }
                }
                .buttonStyle(.plain).accessibilityAddTraits(chosen ? .isSelected : [])
                .accessibilityIdentifier("view-\(key ?? "all")-\(lens.rawValue)")
            }
        }
    }

    private var projects: some View {
        let names = library.book.projectNames.filter { filter.isEmpty || library.book.label($0).localizedStandardContains(filter) }
        let wide = size.width >= 630 && size.height >= 456
        let minimum: CGFloat = type.isAccessibilitySize ? 235 : (wide ? 176 : 135)
        let diameter: CGFloat = wide ? 166 : (size.width < 360 ? 101 : 124)
        return VStack(spacing: 14) {
            if library.book.pages.count > 6 {
                TextField("Find a project", text: $filter).textFieldStyle(.roundedBorder)
                    .autocorrectionDisabled()
            }
            ScrollView {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: minimum), spacing: 12)], spacing: 25) {
                    ForEach(names, id: \.self) { name in
                        ProjectTile(name: name, size: size, diameter: diameter, scene: desk.background(.open, project: name),
                                    count: desk.agenda.projectCounts[name, default: 0])
                    }
                    Button { desk.show(.project) } label: {
                        VStack(spacing: 6) {
                            Image(systemName: "plus").font(.system(size: 27, weight: .light))
                                .frame(width: diameter, height: diameter)
                                .overlay(Circle().strokeBorder(.white.opacity(0.48), style: StrokeStyle(lineWidth: 1, dash: [4, 5])))
                            Text("New project").font(.system(.title3, design: .serif))
                            Text("Choose a scene").font(.footnote).foregroundStyle(.white.opacity(0.72))
                        }
                    }.buttonStyle(.plain)
                }.padding(.top, wide ? 30 : 16).padding(.bottom, 32)
            }.scrollDismissesKeyboard(.immediately)
        }
    }
}

private struct ProjectTile: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @State private var origin = UnitPoint.center
    let name: String
    let size: CGSize
    let diameter: CGFloat
    let scene: Sanctuary
    let count: Int

    var body: some View {
        let selected = name == desk.project
        Button {
            desk.choose(.open, project: name, origin: origin)
        } label: {
            VStack(spacing: 6) {
                CircularPhoto(scene: scene, size: diameter - 8, active: selected)
                    .shadow(color: scene.highlight.opacity(selected ? 0.35 : 0.1), radius: 18)
                    .onGeometryChange(for: CGPoint.self) { proxy in
                        let frame = proxy.frame(in: .named("workspace"))
                        return CGPoint(x: frame.midX, y: frame.midY)
                    } action: { point in
                        origin = UnitPoint(x: min(1, max(0, point.x / max(1, size.width))),
                                           y: min(1, max(0, point.y / max(1, size.height))))
                    }
                Text(library.book.label(name)).font(.system(.title3, design: .serif))
                    .multilineTextAlignment(.center).lineLimit(3)
                Text("\(count) open").font(.footnote).foregroundStyle(.white.opacity(0.74))
            }.frame(maxWidth: .infinity).contentShape(Rectangle())
        }.buttonStyle(.plain)
        .accessibilityIdentifier("project-\(name)")
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

struct NewProject: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var scene = Sanctuary.grove
    @FocusState private var naming: Bool

    var body: some View {
        Form {
            TextField("Project name", text: $name)
                .focused($naming).autocorrectionDisabled().submitLabel(.done)
                .onSubmit(create)
            Section("Background") {
                NavigationLink {
                    ScrollView {
                        SceneGallery(selected: scene, initial: scene.pack) { scene = $0 }.padding(18)
                    }
                    .background(Color.ink.ignoresSafeArea())
                    .navigationTitle("Choose a scene")
                } label: {
                    HStack(spacing: 16) {
                        CircularPhoto(scene: scene, size: 52)
                        Text(scene.title)
                    }
                }
            }
        }
        .navigationTitle("New project").navigationBarTitleDisplayMode(.inline)
        .onAppear { naming = name.trimmed.isEmpty }
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Create", action: create).disabled(name.trimmed.isEmpty)
            }
        }
    }

    private func create() {
        let key = name.trimmed
        if library.change({ vault in
            guard vault.book.pages[key] == nil else { throw ZenError("A project with this name already exists.") }
            try vault.edit("Created project") { try $0.addProject(key) }
            vault.preferences.projects[key] = scene.premium && !library.hasPlus ? .grove : scene
        }) {
            desk.choose(.open, project: key)
            dismiss()
        }
    }
}
