import MediaPlayer
import SwiftUI

struct MySongsLink: View {
    var body: some View {
        NavigationLink { MySongsView() } label: {
            Label("My songs", systemImage: "music.note.list").frame(minHeight: 44)
        }.accessibilityIdentifier("my-songs")
    }
}

private struct MySongsView: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @EnvironmentObject private var desk: Desk
    @Environment(\.openURL) private var openURL
    @State private var picking = false
    @State private var requesting = false
    @State private var message: String?

    var body: some View {
        let tracks = library.settings.songs
        List {
            Section {
                Button(action: choose) {
                    Label(library.isPreview ? "Choose sample songs" : "Choose from Apple Music",
                          systemImage: "music.note")
                }.disabled(requesting).accessibilityIdentifier("choose-songs")
                NavigationLink { AddSongLink() } label: {
                    Label("Add a song link", systemImage: "link")
                }.accessibilityIdentifier("add-song-link")
            } footer: {
                Text("Pick songs once for Focus and Soundscapes. You can also save a link copied from Spotify or Apple Music.")
            }
            if let message = message ?? sound.problem {
                Section { Label(message, systemImage: "info.circle").foregroundStyle(Color.sun) }
            }
            if !tracks.isEmpty {
                Section {
                    ForEach(tracks) { song in row(song, among: tracks) }
                } header: {
                    Text("Your picks")
                } footer: {
                    Text(library.isPreview ? "The sample stays in this preview. Playback and external links are off here."
                         : "Tap a library song to play your picks in order, starting there. Links open in their music app or browser. Removing a pick leaves your library unchanged.")
                }
            }
            if !library.isPreview {
                Section {
                    if sound.song != nil {
                        Button("Stop music", systemImage: "stop.fill") { sound.endSongs() }
                    }
                    Toggle("Keep playing when locked", isOn: Binding(get: { library.settings.mix.background }, set: { on in
                        if library.change({ $0.preferences.mix.background = on }) {
                            sound.follow(desk.scene, mix: library.settings.mix)
                        }
                    }))
                } footer: {
                    Text("This setting applies to soundscapes and songs played here. Other apps use their own controls.")
                }
            }
        }
        .navigationTitle("My songs").navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $picking) {
            LibrarySongPicker { songs in
                picking = false
                if let songs { save(songs) }
            }
        }
    }

    private func choose() {
        message = nil
        #if (DEBUG && targetEnvironment(simulator)) || (ZEN_PREVIEW && targetEnvironment(macCatalyst))
        if library.isPreview {
            save([SavedSong(libraryID: 11, title: "Mist on the bay", artist: "Harbor Quartet"),
                  SavedSong(libraryID: 12, title: "After the rain", artist: "The Junipers")].compactMap { $0 })
            return
        }
        #endif
        guard !library.isPreview else { return }
        requesting = true
        Task {
            defer { requesting = false }
            do {
                try await SongLibrary.authorize()
                picking = true
            } catch { message = error.localizedDescription }
        }
    }

    private func save(_ songs: [SavedSong]) {
        guard !songs.isEmpty else {
            message = "Choose songs saved to your Music library."
            return
        }
        library.change { $0.preferences.addSongs(songs) }
    }

    private func row(_ song: SavedSong, among tracks: [SavedSong]) -> some View {
        let external = song.libraryID == nil
        let current = sound.song?.id == song.id
        let active = current && sound.listening
        let title = external ? "Open in \(song.service)" : current ? sound.listeningTitle : "Play \(song.title)"
        let detail = external ? title : song.artist.isEmpty ? "Music library" : song.artist
        return HStack(spacing: 8) {
            Button {
                message = nil
                guard !library.isPreview else { message = "Try playback on your iPhone with your own songs."; return }
                if let destination = song.destination {
                    sound.stop()
                    openURL(destination) { opened in
                        if !opened { message = "Couldn’t open this song. Check the link in \(song.service)." }
                    }
                } else if !external {
                    sound.listen(to: song, among: tracks, mix: library.settings.mix)
                } else {
                    message = "This link is unavailable. Remove it and copy a new one."
                }
            } label: {
                HStack(spacing: 12) {
                    Image(systemName: external ? "arrow.up.right" : active ? (sound.songLoading ? "stop.fill" : "pause.fill") : "play.fill")
                        .font(.subheadline.weight(.medium)).frame(width: 42, height: 42)
                        .foregroundStyle(active ? Color.ink : desk.scene.highlight)
                        .background(active ? desk.scene.highlight : Color.white.opacity(0.08), in: Circle())
                    VStack(alignment: .leading, spacing: 4) {
                        Text(song.title).font(.body.weight(.medium))
                        Text(detail).font(.footnote).foregroundStyle(.secondary)
                    }.multilineTextAlignment(.leading)
                    Spacer(minLength: 0)
                }.padding(.vertical, 4).contentShape(Rectangle())
            }.buttonStyle(.plain)
                .accessibilityLabel(external ? "\(title), \(song.title)" : title)
                .accessibilityValue(external ? "" : detail)
                .accessibilityIdentifier("pick-" + song.id)
            Menu {
                Button("Remove from My songs", systemImage: "minus.circle", role: .destructive) {
                    remove(song)
                }
            } label: {
                Image(systemName: "ellipsis").frame(width: 44, height: 44)
            }.accessibilityLabel("Options for \(song.title)").accessibilityIdentifier("options-" + song.id)
        }
        .swipeActions { Button("Remove", role: .destructive) { remove(song) } }
    }

    private func remove(_ song: SavedSong) {
        message = nil
        if library.change({ $0.preferences.forget(song) }) { sound.reconcileSongs(library.settings.songs) }
    }
}

private struct AddSongLink: View {
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var title = ""
    @State private var link = ""
    @State private var problem: String?

    var body: some View {
        Form {
            Section {
                TextField("Song name", text: $title)
                    .accessibilityIdentifier("song-name")
                TextField("Song link", text: $link)
                    .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    .accessibilityIdentifier("song-link")
            } footer: {
                Text("In Spotify or Apple Music, choose Share → Copy Link on a song. Paste it here and give it a name. Links open in the music app or browser when you tap them.")
            }
            if let problem { Text(problem).foregroundStyle(Color.sun) }
            Button("Save song") {
                do {
                    let song = try SavedSong(link: link, title: title)
                    if library.change({ $0.preferences.addSongs([song]) }) { dismiss() }
                } catch { problem = error.localizedDescription }
            }.disabled(link.trimmed.isEmpty || title.trimmed.isEmpty).accessibilityIdentifier("save-song")
        }
        .navigationTitle("Add a song link").navigationBarTitleDisplayMode(.inline)
    }
}

private struct LibrarySongPicker: UIViewControllerRepresentable {
    let finish: ([SavedSong]?) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(finish: finish) }
    func makeUIViewController(context: Context) -> MPMediaPickerController {
        let picker = MPMediaPickerController(mediaTypes: .music)
        picker.allowsPickingMultipleItems = true
        picker.showsCloudItems = true
        picker.prompt = "Choose songs for Focus and Soundscapes"
        picker.delegate = context.coordinator
        return picker
    }
    func updateUIViewController(_ controller: MPMediaPickerController, context: Context) {}

    final class Coordinator: NSObject, MPMediaPickerControllerDelegate {
        let finish: ([SavedSong]?) -> Void
        init(finish: @escaping ([SavedSong]?) -> Void) { self.finish = finish }
        func mediaPicker(_ mediaPicker: MPMediaPickerController, didPickMediaItems items: MPMediaItemCollection) {
            finish(items.items.compactMap {
                SavedSong(libraryID: $0.persistentID, title: $0.title, artist: $0.artist)
            })
        }
        func mediaPickerDidCancel(_ mediaPicker: MPMediaPickerController) { finish(nil) }
    }
}
