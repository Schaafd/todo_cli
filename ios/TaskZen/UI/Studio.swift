import SwiftUI

struct PortalPicker: View {
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceMotion) private var reduced

    var body: some View {
        Picker("Portal animation", selection: Binding(
            get: { reduced ? .off : library.settings.portalStyle ?? .prism },
            set: { library.preference(\.portalStyle, $0) }
        )) {
            ForEach(PortalStyle.allCases) { style in
                Label(style.rawValue, systemImage: style.icon).tag(style)
            }
        }.disabled(reduced).accessibilityIdentifier("portal-animation")
        if reduced {
            Text("Reduce Motion is on. Portals open instantly.").font(.footnote).foregroundStyle(.secondary)
        }
    }
}

struct SoundView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @State private var volume = 0.42
    @State private var scope = SceneScope.list

    private var choice: Sanctuary? {
        library.settings.assigned(scope, project: desk.project, lens: desk.lens)
    }
    private var scopeName: String {
        let project = desk.project.map(library.book.label)
        switch scope {
        case .list: return desk.lens.title + (project.map { " in " + $0 } ?? " across projects")
        case .project: return project ?? "Project"
        case .general: return "Default for lists and projects"
        }
    }
    private var preview: Sanctuary {
        var settings = library.settings
        if scope != .list { settings.assign(nil, to: .list, project: desk.project, lens: desk.lens) }
        return settings.scene(for: scope == .general ? nil : desk.project, lens: desk.lens, plus: library.hasPlus)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Picker("Change background for", selection: $scope) {
                    ForEach(SceneScope.allCases.filter { $0 != .project || desk.project != nil }) { target in
                        Text(target.rawValue).tag(target)
                    }
                }.pickerStyle(.segmented)
                previewCard
                if scope != .general && choice != nil {
                    Button { set(nil) } label: {
                        Label("Use inherited background", systemImage: "arrow.uturn.backward")
                            .font(.subheadline).frame(minHeight: 44)
                    }.accessibilityIdentifier("inherit-scene")
                }
                SceneGallery(selected: choice, initial: preview.pack) { set($0) }.id(scope)
                if preview != desk.scene {
                    Text("This list has its own background. It will keep using \(desk.scene.title).")
                        .font(.footnote).foregroundStyle(Color.dim)
                }
                Divider()
                LabeledContent("Portal animation") { PortalPicker().labelsHidden() }.pickerStyle(.menu)
                Divider()
                music
            }.padding(.horizontal, 20).padding(.vertical, 16)
                .frame(maxWidth: 790).frame(maxWidth: .infinity)
        }
        .background(Color.ink.ignoresSafeArea())
        .navigationTitle("Scene & sound").navigationBarTitleDisplayMode(.inline)
        .onAppear { volume = library.settings.volume }
        .onDisappear { if volume != library.settings.volume { library.preference(\.volume, volume) } }
    }

    private var previewCard: some View {
        VStack(alignment: .leading, spacing: 5) {
            Spacer(minLength: 84)
            Text(scopeName).font(.subheadline.weight(.medium))
            HStack {
                Text(preview.title).font(.system(.title, design: .serif))
                if choice == nil { Text("Inherited").font(.caption.italic()) }
            }
            if choice?.premium == true && !library.hasPlus {
                Text("Your Plus selection is saved.").font(.footnote)
            }
        }.foregroundStyle(.white).padding(18)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background {
                SceneArt(scene: preview, panorama: true)
                    .overlay(LinearGradient(colors: [.clear, .black.opacity(0.08), .black.opacity(0.84)],
                                            startPoint: .top, endPoint: .bottom))
            }
            .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(.white.opacity(0.18), lineWidth: 0.8))
            .accessibilityElement(children: .combine)
    }

    private var music: some View {
        Group {
            HStack(spacing: 18) {
                SurfaceButton(symbol: sound.playing ? "pause.fill" : "play.fill",
                              title: sound.playing ? "Pause" : "Play", tint: desk.scene.highlight, filled: true) {
                    sound.toggle(desk.scene, volume: library.settings.volume)
                }
                VStack(alignment: .leading, spacing: 4) {
                    Text(desk.scene.score).font(.headline)
                    Text(sound.playing ? "Playing on repeat" : "Ambient music").font(.footnote).foregroundStyle(.secondary)
                }
            }
            HStack {
                Image(systemName: "speaker.fill")
                Slider(value: $volume, in: 0...1, onEditingChanged: { active in
                    if !active { library.preference(\.volume, volume) }
                })
                .accessibilityLabel("Music volume").onChange(of: volume) { _, value in sound.setVolume(value) }
                Image(systemName: "speaker.wave.3.fill")
            }
            if let problem = sound.problem { Text(problem).font(.footnote).foregroundStyle(Color.sun) }
            Text("Four original scores follow your active scene. Music stops when you leave Task Zen.")
                .font(.footnote).foregroundStyle(.secondary)
        }
    }

    private func set(_ scene: Sanctuary?) {
        guard scene?.premium != true || library.hasPlus else { return }
        let old = desk.scene
        if library.change({
            $0.preferences.assign(scene, to: scope, project: desk.project, lens: desk.lens)
        }), old != desk.scene {
            desk.transition(from: old)
        }
    }
}

struct SceneGallery: View {
    let selected: Sanctuary?
    let choose: (Sanctuary) -> Void
    @State private var pack: ScenePack
    @State private var paywall: PlusFeature?
    @EnvironmentObject private var library: Library
    @Environment(\.dynamicTypeSize) private var textSize

    init(selected: Sanctuary?, initial: ScenePack, choose: @escaping (Sanctuary) -> Void) {
        self.selected = selected
        self.choose = choose
        _pack = State(initialValue: initial)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ScrollViewReader { proxy in
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 7) {
                        ForEach(ScenePack.allCases) { group in
                            Button { pack = group; proxy.scrollTo(group, anchor: .center) } label: {
                                Text(group.rawValue).font(.subheadline.weight(.medium))
                                    .padding(.horizontal, 15).frame(minHeight: 44)
                                    .foregroundStyle(pack == group ? Color.ink : Color.white)
                                    .background(pack == group ? Color.jade : .white.opacity(0.095), in: Capsule())
                            }.buttonStyle(.plain).id(group)
                                .accessibilityAddTraits(group == pack ? .isSelected : [])
                                .accessibilityIdentifier("pack-" + group.rawValue)
                        }
                    }
                }.onAppear { proxy.scrollTo(pack, anchor: .center) }
            }
            if pack != .essentials && !library.hasPlus {
                HStack {
                    PlusBadge()
                    Text("Choose a scene to explore Plus.").font(.footnote)
                }
            }
            let spacing: CGFloat = 12
            let column = GridItem(.adaptive(minimum: textSize.isAccessibilitySize ? 224 : 128), spacing: spacing)
            LazyVGrid(columns: [column], alignment: .leading, spacing: 14) {
                ForEach(pack.scenes) { scene in tile(scene) }
            }
        }.sheet(item: $paywall) { PlusSheet(feature: $0) }
    }

    private func tile(_ scene: Sanctuary) -> some View {
        let active = scene == selected
        let locked = scene.premium && !library.hasPlus
        return Button {
            if locked { paywall = .packs } else { choose(scene) }
        } label: {
            VStack(alignment: .leading, spacing: 7) {
                SceneArt(scene: scene, thumbnail: true)
                    .aspectRatio(1.34, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: 17, style: .continuous))
                    .overlay(alignment: .topTrailing) {
                        if locked || active {
                            Image(systemName: locked ? "lock.fill" : "checkmark")
                                .font(.caption.weight(.bold))
                                .frame(width: 27, height: 27)
                                .foregroundStyle(locked ? Color.white : .ink)
                                .background(locked ? Color.black.opacity(0.72) : .jade, in: Circle())
                                .padding(10).accessibilityHidden(true)
                        }
                    }
                    .overlay(RoundedRectangle(cornerRadius: 17)
                        .strokeBorder(active ? Color.jade : .white.opacity(0.22), lineWidth: active ? 2.5 : 0.7))
                Text(scene.title).font(.subheadline.weight(.medium)).foregroundStyle(.white)
                    .multilineTextAlignment(.leading).padding(.horizontal, 2)
            }.contentShape(Rectangle())
        }.buttonStyle(.plain)
            .accessibilityLabel(scene.title + (locked ? ", requires Task Zen Plus" : ""))
            .accessibilityAddTraits(active ? .isSelected : [])
            .accessibilityIdentifier("scene-" + scene.rawValue)
    }
}
