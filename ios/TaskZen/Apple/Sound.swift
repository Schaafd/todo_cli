import AVFAudio
import MediaPlayer
import UIKit

/// Only an explicit play, preview or completion can start audio. Neither
/// restoring preferences nor entering a different list starts a new session.
@MainActor
final class Sound: ObservableObject {
    @Published private(set) var playing = false
    @Published private(set) var starting = false
    @Published private(set) var problem: String?
    @Published private(set) var stopAt: Date?
    @Published private(set) var song: SavedSong?
    @Published private(set) var songPlaying = false
    @Published private(set) var songLoading = false
    private let player: SongPlayer
    private var playlist: [SavedSong] = []
    private var loading: Task<Void, Never>?
    private var loadTimeout: Task<Void, Never>?
    private let playback = Playback()
    private var landscape = Sanctuary.tarn
    private var mix = Soundscape()
    private var revision = 0
    private var resumeAfterCall = false
    private var timer: Task<Void, Never>?
    private var remote: ListeningControls?

    var engaged: Bool { playing || starting }
    var listening: Bool { engaged || songPlaying || songLoading }
    var listeningTitle: String {
        if let song {
            return (songLoading ? "Cancel " : songPlaying ? "Pause " : "Resume ") + song.title
        }
        return engaged ? "Pause soundscape" : "Play soundscape"
    }

    init(player: SongPlayer? = nil) {
        self.player = player ?? MusicOutput()
        self.player.changed = { [weak self] state in self?.receive(state) }
    }

    func toggleListening(_ scene: Sanctuary, mix: Soundscape) {
        if let song { listen(to: song, among: playlist, mix: mix) }
        else { toggle(scene, mix: mix) }
    }

    /// Only explicitly selected library tracks are sent to Music. Web links
    /// require their own tap and never enter an automatic playback queue.
    func listen(to choice: SavedSong, among songs: [SavedSong], mix: Soundscape) {
        let tracks = songs.filter { $0.libraryID != nil }
        guard let start = tracks.firstIndex(where: { $0.id == choice.id }) else { return }
        if choice.id == song?.id {
            if songLoading { endSongs() }
            else if songPlaying { pauseSong() }
            else if player.authorized {
                problem = nil
                startSong()
            } else {
                endSongs()
                problem = SongLibrary.denied.localizedDescription
            }
            return
        }
        endSongs()
        let paused = pauseMix(interrupted: false, reset: false)
        remote = nil
        self.mix = mix
        problem = nil
        song = choice
        songLoading = true
        playlist = tracks
        let queue = Array(tracks[start...]) + Array(tracks[..<start])
        let ids = queue.compactMap(\.libraryID)
        expectPlayback(within: 30)
        loading = Task {
            // Finish relinquishing any exclusive audio session first.
            await paused.value
            guard !Task.isCancelled else { return }
            do {
                try await player.prepare(ids)
                try Task.checkCancellation()
                startSong()
            } catch {
                guard !Task.isCancelled else { return }
                endSongs()
                problem = error.localizedDescription
            }
        }
    }

    private func startSong() {
        songLoading = true
        expectPlayback(within: 10)
        player.play()
        receive(player.state)
    }

    private func expectPlayback(within seconds: Int) {
        loadTimeout?.cancel()
        loadTimeout = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(seconds)) } catch { return }
            guard let self, songLoading else { return }
            receive(player.state)
            if songLoading {
                endSongs()
                problem = "Playback didn’t start. Check this song in Music and try again."
            }
        }
    }

    private func receive(_ state: SongPlayback) {
        guard song != nil else { return }
        let id: UInt64
        switch state {
        case .stopped:
            if !songLoading { endSongs() }
            return
        case .paused(let paused):
            guard !songLoading else { return }
            id = paused
            songPlaying = false
        case .playing(let playing):
            id = playing
            loadTimeout?.cancel()
            songLoading = false
            songPlaying = true
            checkOutput()
        }
        guard let current = playlist.first(where: { $0.libraryID == id }) else { endSongs(); return }
        song = current
    }

    private func pauseSong() {
        if songLoading { endSongs(); return }
        guard songPlaying else { return }
        songPlaying = false
        player.pause()
    }

    func endSongs() {
        guard song != nil else { return }
        loadTimeout?.cancel()
        loadTimeout = nil
        loading?.cancel()
        loading = nil
        song = nil
        songPlaying = false
        songLoading = false
        playlist = []
        player.stop()
    }

    func reconcileSongs(_ songs: [SavedSong]) {
        let allowed = Set(songs.map(\.id))
        if playlist.contains(where: { !allowed.contains($0.id) }) { endSongs() }
    }

    func complete(_ preferences: Preferences) {
        if preferences.haptics { UINotificationFeedbackGenerator().notificationOccurred(.success) }
        if preferences.chime {
            ring(preferences.completionSound, audible: preferences.chimeInSilentMode == true)
        }
    }

    func ring(_ style: Chime, audible: Bool = true) {
        problem = nil
        Task {
            do {
                try await playback.ring(style, audible: audible)
                if audible { checkOutput() }
            } catch { problem = error.localizedDescription }
        }
    }

    private func checkOutput() {
        #if !targetEnvironment(macCatalyst)
        let session = AVAudioSession.sharedInstance()
        if session.outputVolume == 0 {
            problem = "Media volume is at zero. Press Volume Up to hear Task Zen."
        } else if session.currentRoute.outputs.isEmpty {
            problem = "Choose an audio output in Control Center."
        }
        #endif
    }

    func toggle(_ scene: Sanctuary, mix: Soundscape) {
        if engaged { pause() } else { play(scene, mix: mix) }
    }

    func follow(_ scene: Sanctuary, mix next: Soundscape) {
        let changed = mix.score.asset(in: landscape) != next.score.asset(in: scene) || mix != next
        landscape = scene
        mix = next
        if !next.background { remote = nil }
        if engaged && changed { play(scene, mix: next) }
    }

    func play(_ scene: Sanctuary, mix next: Soundscape) {
        let selected = next.valid
        guard selected.audible else {
            pause()
            problem = "The mix is muted. Raise a volume in Soundscapes."
            return
        }
        endSongs()
        resumeAfterCall = false
        revision &+= 1
        let requested = revision
        landscape = scene
        mix = selected
        starting = !playing
        problem = nil
        Task {
            guard revision == requested else { return }
            do {
                guard try await playback.play(selected, scene: scene, request: requested),
                      revision == requested else { return }
                playing = true
                starting = false
                checkOutput()
                if selected.background {
                    if remote == nil { remote = ListeningControls(sound: self) }
                    remote?.update(title: selected.title(in: scene), playing: true)
                } else {
                    remote = nil
                }
            } catch {
                guard revision == requested else { return }
                problem = error.localizedDescription
                stop()
            }
        }
    }

    func pause(interrupted: Bool = false, reset: Bool = false) {
        _ = pauseMix(interrupted: interrupted, reset: reset)
    }

    private func pauseMix(interrupted: Bool, reset: Bool) -> Task<Void, Never> {
        resumeAfterCall = interrupted && engaged
        revision &+= 1
        let requested = revision
        playing = false
        starting = false
        remote?.update(title: mix.title(in: landscape), playing: false)
        return Task { await playback.pause(request: requested, reset: reset) }
    }

    func resume() { play(landscape, mix: mix) }

    func stop() {
        endSongs()
        pause(reset: true)
        limit(minutes: nil)
        remote = nil
    }

    func limit(minutes: Int?) {
        timer?.cancel()
        timer = nil
        stopAt = nil
        guard let minutes, minutes > 0 else { return }
        let seconds = min(180, minutes) * 60
        stopAt = Date.now.addingTimeInterval(Double(seconds))
        timer = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(seconds)) } catch { return }
            self?.stop()
        }
    }

    func enterBackground() {
        if !mix.background { pause(); pauseSong() }
    }

    func foreground() {
        if let stopAt, stopAt <= .now { stop() }
        if song != nil {
            if player.authorized { receive(player.state) }
            else { endSongs() }
        }
    }

    func interruption(_ notification: Notification) {
        let info = notification.userInfo
        guard let raw = info?[AVAudioSessionInterruptionTypeKey] as? UInt,
              let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
        if type == .began {
            if engaged { pause(interrupted: true) }
            pauseSong()
        } else if resumeAfterCall {
            resumeAfterCall = false
            let flags = AVAudioSession.InterruptionOptions(rawValue: info?[AVAudioSessionInterruptionOptionKey] as? UInt ?? 0)
            if flags.contains(.shouldResume), mix.background || UIApplication.shared.applicationState != .background {
                resume()
            }
        }
    }

    func routeChanged(_ notification: Notification) {
        guard let code = notification.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt,
              AVAudioSession.RouteChangeReason(rawValue: code) == .oldDeviceUnavailable else { return }
        pause()
        pauseSong()
    }
}

/// Attach Lock Screen controls only to a user-started background session.
/// Never put a task title or a project name in Now Playing.
private final class ListeningControls {
    private var targets: [(MPRemoteCommand, Any)] = []
    private let center = MPNowPlayingInfoCenter.default()

    @MainActor init(sound: Sound) {
        let remote = MPRemoteCommandCenter.shared()
        func bind(_ command: MPRemoteCommand, _ action: @escaping @MainActor (Sound) -> Void) {
            let token = command.addTarget { [weak sound] _ in
                guard let sound else { return .noSuchContent }
                Task { @MainActor in action(sound) }
                return .success
            }
            targets.append((command, token))
        }
        bind(remote.pauseCommand) { $0.pause() }
        bind(remote.playCommand) { $0.resume() }
        bind(remote.stopCommand) { $0.stop() }
        bind(remote.togglePlayPauseCommand) { sound in
            if sound.engaged { sound.pause() } else { sound.resume() }
        }
    }

    func update(title: String, playing: Bool) {
        center.nowPlayingInfo = [
            MPMediaItemPropertyTitle: title,
            MPMediaItemPropertyArtist: "Task Zen",
            MPNowPlayingInfoPropertyIsLiveStream: true,
            MPNowPlayingInfoPropertyPlaybackRate: playing ? 1.0 : 0.0,
        ]
    }

    deinit {
        for (command, token) in targets { command.removeTarget(token) }
        center.nowPlayingInfo = nil
    }
}
