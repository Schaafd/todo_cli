import SwiftUI

struct PortalPicker: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var preview = false

    private var style: PortalStyle { reduced ? .off : library.settings.portalStyle ?? .prism }
    private var pace: Binding<PortalPace> {
        Binding(get: { library.settings.portalPace ?? .natural },
                set: { library.preference(\.portalPace, $0) })
    }

    var body: some View {
        LabeledContent("Portal animation") {
            Picker("", selection: Binding(
                get: { style }, set: { library.preference(\.portalStyle, $0) }
            )) {
                ForEach(PortalStyle.allCases) { option in
                    Label(option.rawValue, systemImage: option.icon).tag(option)
                }
            }.labelsHidden().pickerStyle(.menu).disabled(reduced)
                .accessibilityValue(style.rawValue).accessibilityIdentifier("portal-animation")
        }
        if reduced {
            Text("Reduce Motion is on. Portals open instantly.").font(.footnote).foregroundStyle(.secondary)
        } else if style != .off {
            LabeledContent("Speed") {
                Picker("", selection: pace) {
                    ForEach(PortalPace.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                }.labelsHidden().pickerStyle(.menu).accessibilityIdentifier("portal-speed")
            }
            Button { preview = true } label: {
                HStack {
                    Label("Preview transition", systemImage: "play.circle")
                    Spacer()
                    Text("\(style.duration(at: pace.wrappedValue), format: .number.precision(.fractionLength(1...2))) s")
                        .font(.footnote.monospacedDigit()).foregroundStyle(.secondary)
                }.frame(minHeight: 44)
            }.accessibilityIdentifier("preview-portal")
            .fullScreenCover(isPresented: $preview) {
                PortalPreview(scene: desk.scene, style: style, pace: pace)
            }
        }
    }
}

/// Replay the real transition over two photos without reading tasks or
/// changing the current list, its background, or the playing soundscape.
private struct PortalPreview: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.dynamicTypeSize) private var type
    let scene: Sanctuary
    let style: PortalStyle
    @Binding var pace: PortalPace
    @State private var replay = UUID()
    @State private var ready = false

    var body: some View {
        let controls = type.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 10))
                                                : AnyLayout(HStackLayout(spacing: 14))
        ZStack {
            PortalSample(scene: scene, style: style, pace: pace, ready: ready && !reduced)
                .ignoresSafeArea().id(replay)
            VStack {
                HStack {
                    Text(style.rawValue).font(.headline)
                    Spacer()
                    SurfaceButton(symbol: "xmark", title: "Close preview") { dismiss() }
                        .keyboardShortcut(.cancelAction).accessibilityIdentifier("close-portal-preview")
                }
                Spacer()
                controls {
                    Menu {
                        Picker("Animation speed", selection: $pace) {
                            ForEach(PortalPace.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                        }
                    } label: {
                        Label(pace.rawValue, systemImage: "speedometer")
                            .frame(minWidth: 44, minHeight: 44).padding(.horizontal, 12)
                            .zenGlass(Capsule())
                    }.accessibilityLabel("Animation speed").accessibilityValue(pace.rawValue)
                    Button { replay = UUID() } label: {
                        Label("Replay", systemImage: "arrow.counterclockwise")
                            .frame(minWidth: 44, minHeight: 44).padding(.horizontal, 12)
                            .zenGlass(Capsule())
                    }.keyboardShortcut(.defaultAction).accessibilityIdentifier("replay-portal")
                }
                .font(.subheadline.weight(.medium)).zenGlassGroup()
                .disabled(reduced)
            }
            .padding(20)
        }
        .background(Color.ink.ignoresSafeArea()).foregroundStyle(.white).tint(.white)
        .background(PreviewArrival { ready = true }.allowsHitTesting(false).accessibilityHidden(true))
        .preferredColorScheme(.dark)
        .accessibilityAction(.escape) { dismiss() }
        .onChange(of: pace) { _, _ in replay = UUID() }
        .onChange(of: reduced) { _, active in if active { dismiss() } }
    }
}

/// SwiftUI starts a task as the cover is presented. Wait for the presentation
/// to finish so the whole fall is visible at every speed.
private struct PreviewArrival: UIViewControllerRepresentable {
    let arrived: () -> Void

    final class Observer: UIViewController {
        var arrived: (() -> Void)?
        override func viewDidAppear(_ animated: Bool) {
            super.viewDidAppear(animated)
            arrived?()
            arrived = nil
        }
    }

    func makeUIViewController(context: Context) -> Observer {
        let observer = Observer()
        observer.arrived = arrived
        observer.view.isUserInteractionEnabled = false
        return observer
    }
    func updateUIViewController(_ uiViewController: Observer, context: Context) {}
}

private struct PortalSample: View {
    let scene: Sanctuary
    let style: PortalStyle
    let pace: PortalPace
    let ready: Bool
    @State private var progress = 0.0

    var body: some View {
        GeometryReader { geo in
            let wide = geo.size.width > geo.size.height * 0.74
            ZStack {
                SceneArt(scene: scene == .tide ? .tarn : .tide, panorama: wide)
                SceneArt(scene: scene, panorama: wide)
                    .modifier(PortalRefraction(style: style, origin: style.focalPoint(.center),
                                               size: geo.size, outgoing: true, completion: false, amount: progress))
            }
        }
        .overlay {
            LinearGradient(colors: [.black.opacity(0.65), .clear, .clear, .black.opacity(0.45)],
                           startPoint: .top, endPoint: .bottom)
        }
        .accessibilityHidden(true).allowsHitTesting(false)
        .task(id: ready) {
            guard ready else { return }
            await Task.yield()
            guard !Task.isCancelled else { return }
            withAnimation(style.animation(at: pace)) { progress = 1 }
        }
    }
}

struct SoundView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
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
                PortalPicker()
                Divider()
                SoundscapeLink()
            }.padding(.horizontal, 20).padding(.vertical, 16)
                .frame(maxWidth: 790).frame(maxWidth: .infinity)
        }
        .background(Color.ink.ignoresSafeArea())
        .navigationTitle("Scene & sound").navigationBarTitleDisplayMode(.inline)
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
