import AVFAudio
import SwiftUI

struct AudioEvents: ViewModifier {
    @ObservedObject var sound: Sound
    let library: Library

    func body(content: Content) -> some View {
        content
            .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) {
                sound.interruption($0)
            }
            .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.routeChangeNotification)) {
                sound.routeChanged($0)
            }
            .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.mediaServicesWereResetNotification)) { _ in
                sound.stop()
            }
            .onChange(of: sound.problem) { _, message in
                if let message { library.inform(message) }
            }
    }
}

struct SoundscapeLink: View {
    @EnvironmentObject private var library: Library

    var body: some View {
        NavigationLink { SoundscapeView(initial: library.settings.mix) } label: {
            Label("Soundscapes", systemImage: "waveform").frame(minHeight: 44)
        }.accessibilityIdentifier("soundscape-link")
    }
}

struct ChimeSettings: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound

    var body: some View {
        Picker("Chime", selection: Binding(get: { library.settings.completionSound }, set: { choice in
            library.preference(\.chimeStyle, choice)
            sound.ring(choice)
        })) {
            ForEach(Chime.allCases) { Text($0.rawValue).tag($0) }
        }
        Toggle("Chime in Silent Mode", isOn: Binding(
            get: { library.settings.chimeInSilentMode == true },
            set: { library.preference(\.chimeInSilentMode, $0) }
        )).disabled(!library.settings.chime)
        Button { sound.ring(library.settings.completionSound) } label: {
            Label("Preview chime", systemImage: "speaker.wave.2")
        }.accessibilityIdentifier("preview-chime")
        Text("Previews and playing soundscapes use media volume, even in Silent Mode. While a mix plays, completion chimes use the same output.")
            .font(.footnote).foregroundStyle(.secondary)
    }
}

struct SoundscapeView: View {
    private enum Shelf: String, Identifiable, CaseIterable {
        case nature = "Nature", classical = "Classical", scores = "Originals"
        var id: Self { self }
    }

    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @Environment(\.dynamicTypeSize) private var textSize
    @State private var mix: Soundscape
    @State private var shelf: Shelf = .nature
    @State private var route = ""
    @State private var muted = false

    init(initial: Soundscape) {
        _mix = State(initialValue: initial)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                header
                if sound.song == nil { mixer }
                else {
                    Button("Return to mix", systemImage: "slider.horizontal.3") { sound.endSongs() }
                        .frame(minHeight: 44)
                }
                Picker("Sound library", selection: $shelf) {
                    ForEach(Shelf.allCases) { Text($0.rawValue).tag($0) }
                }
                .pickerStyle(.segmented)
                .accessibilityIdentifier("sound-library")
                VStack(spacing: 0) {
                    switch shelf {
                    case .nature:
                        ForEach(Nature.allCases.filter { $0 != .off }) { field in
                            track(field.title, icon: field.icon, selected: mix.nature == field, id: field.rawValue) {
                                mix.nature = field
                                play()
                            }
                        }
                    case .classical, .scores:
                        if shelf == .scores { song(.scene) }
                        ForEach(Score.allCases.filter {
                            $0 != .off && $0 != .scene && (Sanctuary(rawValue: $0.rawValue) == nil) == (shelf == .classical)
                        }) { score in song(score) }
                    }
                }
                Divider()
                Toggle("Keep playing when locked", isOn: $mix.background)
                    .onChange(of: mix.background) { _, _ in save() }
                Text(mix.background
                     ? "Listen in other apps and use the Lock Screen controls. Starting a mix can pause audio from other apps."
                     : "Audio mixes with other apps and pauses when Task Zen leaves the screen.")
                    .font(.footnote).foregroundStyle(.secondary)
                NavigationLink { SoundCredits() } label: {
                    Label("Recordings & credits", systemImage: "info.circle").frame(minHeight: 44)
                }
            }
            .padding(20).frame(maxWidth: 650).frame(maxWidth: .infinity)
        }
        .background(Color.ink.ignoresSafeArea())
        .navigationTitle("Soundscapes").navigationBarTitleDisplayMode(.inline)
        .onAppear { mix = library.settings.mix; updateOutput() }
        .onChange(of: library.settings.mix.background) { _, on in mix.background = on }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.routeChangeNotification)) { _ in updateOutput() }
        #if !targetEnvironment(macCatalyst)
        .onReceive(AVAudioSession.sharedInstance().publisher(for: \.outputVolume).receive(on: RunLoop.main)) {
            muted = $0 <= 0
        }
        #endif
        .onDisappear { save() }
    }

    private func updateOutput() {
        #if !targetEnvironment(macCatalyst)
        let session = AVAudioSession.sharedInstance()
        route = session.currentRoute.outputs.map(\.portName).joined(separator: ", ")
        muted = session.outputVolume <= 0
        #endif
    }

    private var header: some View {
        let active = sound.song != nil
        let action = active ? sound.listeningTitle : sound.engaged ? "Pause mix" : "Play mix"
        return VStack(alignment: .leading, spacing: 10) {
            HStack {
                MySongsLink().font(.subheadline.weight(.medium))
                Spacer()
                timer
            }
            Text(sound.song?.title ?? mix.title(in: desk.scene))
                .font(.system(.title, design: .serif)).fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 14) {
                SurfaceButton(symbol: sound.songLoading ? "stop.fill" : sound.listening ? "pause.fill" : "play.fill",
                              title: action, tint: .cream, filled: true) {
                    sound.toggleListening(desk.scene, mix: mix)
                }.accessibilityIdentifier("play-mix")
                VStack(alignment: .leading, spacing: 2) {
                    if let song = sound.song {
                        Text(song.artist.isEmpty ? "Music library" : song.artist).font(.subheadline)
                    } else {
                        Text(mix.score == .off ? "Nature only" : mix.score.artist).font(.subheadline)
                    }
                    if !route.isEmpty {
                        Label(route, systemImage: "speaker.wave.2").font(.footnote).foregroundStyle(.white.opacity(0.86))
                    }
                }
            }
        }
        .padding(18)
        .foregroundStyle(.white)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            SceneArt(scene: desk.scene, panorama: true)
                .overlay(LinearGradient(colors: [.black.opacity(0.4), .black.opacity(0.82)],
                                        startPoint: .top, endPoint: .bottom))
        }
        .clipShape(RoundedRectangle(cornerRadius: 24))
        .overlay(RoundedRectangle(cornerRadius: 24).strokeBorder(.white.opacity(0.2), lineWidth: 0.8))
    }

    private var timer: some View {
        Menu {
            ForEach([15, 30, 45, 60, 90], id: \.self) { minutes in
                Button("\(minutes) minutes") { sound.limit(minutes: minutes) }
            }
            if sound.stopAt != nil { Button("Cancel timer") { sound.limit(minutes: nil) } }
        } label: {
            HStack(spacing: 5) {
                Image(systemName: "moon.zzz")
                if let end = sound.stopAt { Text(end, style: .timer).monospacedDigit().fixedSize() }
                else if !textSize.isAccessibilitySize { Text("Timer") }
            }.font(.subheadline).frame(minWidth: 44, minHeight: 44)
        }.accessibilityLabel("Sleep timer")
            .accessibilityValue(sound.stopAt?.formatted(date: .omitted, time: .shortened) ?? "Off")
    }

    private var mixer: some View {
        VStack(alignment: .leading, spacing: 14) {
            if muted {
                Label("Media volume is zero. Press Volume Up to listen.", systemImage: "speaker.slash")
                    .font(.callout).foregroundStyle(Color.sun)
            } else if let problem = sound.problem, !problem.hasPrefix("Media volume") {
                Text(problem).font(.callout).foregroundStyle(Color.sun)
            }
            if mix.score != .off {
                volume(title: mix.score == .scene ? desk.scene.score : mix.score.title,
                       layer: "Music", level: $mix.musicLevel, mayRemove: mix.nature != .off) {
                    mix.score = .off
                    save()
                }
            }
            if mix.nature != .off {
                volume(title: mix.nature.title, layer: "Nature", level: $mix.natureLevel, mayRemove: mix.score != .off) {
                    mix.nature = .off
                    save()
                }
            }
            Text("Tap a track to listen. Blend one music track with one nature sound, or remove either layer to listen solo.")
                .font(.footnote).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        }
    }

    private func volume(title: String, layer: String, level: Binding<Double>, mayRemove: Bool,
                        remove: @escaping () -> Void) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Text(title).font(.subheadline.weight(.medium))
                Spacer()
                Text(level.wrappedValue, format: .percent.precision(.fractionLength(0)))
                    .font(.footnote.monospacedDigit()).foregroundStyle(.secondary)
                if mayRemove {
                    Button(action: remove) {
                        Image(systemName: "minus.circle").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel("Remove \(layer.lowercased())")
                    .accessibilityIdentifier("remove-" + layer.lowercased())
                }
            }
            Slider(value: level, in: 0...1) { editing in if !editing { save() } }
                .accessibilityLabel("\(layer) volume")
                .onChange(of: level.wrappedValue) { _, _ in
                    if mix.audible { sound.follow(desk.scene, mix: mix) }
                    else if sound.engaged { sound.pause() }
                }
        }
    }

    private func track(_ title: String, credit: String? = nil, icon: String,
                       selected: Bool, id: String, select: @escaping () -> Void) -> some View {
        Button(action: select) {
            HStack(spacing: 14) {
                Image(systemName: icon).font(.title3).foregroundStyle(selected ? desk.scene.highlight : .cream)
                    .frame(width: 42, height: 42).background(.white.opacity(0.08), in: Circle())
                VStack(alignment: .leading, spacing: 4) {
                    Text(title).font(.body.weight(.medium))
                    if let credit { Text(credit).font(.footnote).foregroundStyle(.secondary) }
                }.multilineTextAlignment(.leading)
                Spacer()
                Image(systemName: selected ? "checkmark.circle.fill" : "play.circle")
                    .foregroundStyle(selected ? desk.scene.highlight : Color.dim)
            }.padding(.vertical, 9).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityAddTraits(selected ? .isSelected : [])
            .accessibilityHint("Play in your mix").accessibilityIdentifier("track-" + id)
    }

    private func song(_ score: Score) -> some View {
        track(score.title, credit: score == .scene ? desk.scene.score : score.artist,
              icon: score == .scene ? "photo" : "music.note", selected: score == mix.score, id: score.rawValue) {
            mix.score = score
            play()
        }
    }

    private func play() {
        if save(follow: false) { sound.play(desk.scene, mix: mix) }
    }

    @discardableResult
    private func save(follow: Bool = true) -> Bool {
        if library.settings.mix != mix && !library.change({ $0.preferences.mix = mix }) {
            mix = library.settings.mix
            sound.follow(desk.scene, mix: mix)
            return false
        }
        if follow { sound.follow(desk.scene, mix: mix) }
        return true
    }
}

private struct SoundCredits: View {
    var body: some View {
        List {
            Section("Classical · public domain & CC0") {
                ForEach([Score.satie, .prelude, .cello, .nocturne, .waltz, .goldberg]) { score in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(score.title)
                        Text(score.artist).font(.footnote).foregroundStyle(.secondary)
                    }
                }
            }
            Section("Nature · public domain & CC0") {
                Text("Rain · kvgarlic\nDawn · Joseph Sardin, LaSonothèque\nStream · Ksd5\nFire · ezwa, PDSounds")
                Text("Ocean and crickets · US National Park Service, Olympic National Park and Mojave National Preserve. Mixed with original stereo sound beds.")
            }
            Section("Task Zen") {
                Text("Four original scores and four synthesized chimes. All bundled sounds play offline.")
                Link("Recording sources and licenses", destination: URL(string: "https://github.com/Schaafd/todo_cli/blob/codex/task-zen/ios/TaskZenGuide/Sound.md")!)
            }
        }.navigationTitle("Recordings & credits").navigationBarTitleDisplayMode(.inline)
    }
}
