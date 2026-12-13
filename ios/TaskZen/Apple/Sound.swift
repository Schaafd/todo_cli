import AVFoundation
import UIKit

/// Nothing starts on launch. Only the published control state and haptics
/// run on the UI thread. Session activation and decoding can block for a while.
@MainActor
final class Sound: ObservableObject {
    @Published private(set) var playing = false
    @Published private(set) var problem: String?
    private let playback = Playback()
    private var landscape: Sanctuary?
    private var revision = 0

    func complete(_ preferences: Preferences) {
        if preferences.haptics { UINotificationFeedbackGenerator().notificationOccurred(.success) }
        if preferences.chime { ring() }
    }

    func ring() {
        Task {
            do { try await playback.ring() }
            catch { problem = error.localizedDescription }
        }
    }

    func setVolume(_ volume: Double) { Task { await playback.volume(volume) } }

    func toggle(_ scene: Sanctuary, volume: Double) {
        if playing { stop() }
        else { play(scene, volume: volume) }
    }

    func follow(_ scene: Sanctuary, volume: Double) {
        if playing && landscape?.music != scene.music { play(scene, volume: volume) }
    }

    private func play(_ scene: Sanctuary, volume: Double) {
        revision += 1
        let requested = revision
        landscape = scene
        playing = true
        problem = nil
        Task {
            guard requested == revision else { return }
            do { try await playback.play(scene.music.rawValue, volume: volume) }
            catch {
                if requested == revision {
                    problem = error.localizedDescription
                    stop()
                }
            }
        }
    }

    func stop() {
        revision += 1
        playing = false
        landscape = nil
        Task { await playback.stop() }
    }
}

/// The ambient category honours Silent Mode and mixes with other audio.
/// Keep the old player alive during the crossfade between two projects.
private actor Playback {
    private var score: AVAudioPlayer?
    private var bells: [AVAudioPlayer] = []

    private func player(_ name: String, _ ext: String) throws -> AVAudioPlayer {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext) else {
            throw ZenError("Missing \(name) audio.")
        }
        let session = AVAudioSession.sharedInstance()
        if session.category != .ambient { try session.setCategory(.ambient, mode: .default) }
        try session.setActive(true)
        return try AVAudioPlayer(contentsOf: url)
    }

    func ring() throws {
        bells.removeAll { !$0.isPlaying }
        if bells.count >= 3 { bells.removeFirst().stop() }
        let bell = try player("Bloom", "wav")
        bell.volume = 0.65
        guard bell.play() else { throw ZenError("Couldn’t play the completion chime.") }
        bells.append(bell)
    }

    func volume(_ value: Double) { score?.volume = Float(value) }

    func play(_ name: String, volume: Double) throws {
        let next = try player(name, "m4a")
        next.numberOfLoops = -1
        next.volume = 0
        next.prepareToPlay()
        guard next.play() else { throw ZenError("Couldn’t play the soundscape. Check the audio output.") }
        stop()
        next.setVolume(Float(volume), fadeDuration: 1.4)
        score = next
    }

    func stop() {
        guard let old = score else { return }
        score = nil
        old.setVolume(0, fadeDuration: 0.85)
        Task {
            try? await Task.sleep(for: .seconds(0.9))
            old.stop()
        }
    }
}
