import AVFoundation
import UIKit

/// Nothing starts on launch. Ambient category honours Silent Mode and mixes
/// with other audio. The soundscape fades between projects instead of stacking.
@MainActor
final class Sound: ObservableObject {
    @Published private(set) var playing = false
    @Published private(set) var problem: String?
    private var score: AVAudioPlayer?
    private var bells: [AVAudioPlayer] = []
    private var landscape: Sanctuary?

    private func player(_ name: String, _ ext: String) throws -> AVAudioPlayer {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext) else {
            throw ZenError("Missing \(name) audio.")
        }
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.ambient, mode: .default)
        try session.setActive(true)
        return try AVAudioPlayer(contentsOf: url)
    }

    func complete(_ preferences: Preferences) {
        if preferences.haptics { UINotificationFeedbackGenerator().notificationOccurred(.success) }
        if preferences.chime { ring() }
    }

    func ring() {
        do {
            bells.removeAll { !$0.isPlaying }
            if bells.count >= 3 { bells.removeFirst().stop() }
            let bell = try player("Bloom", "wav")
            bell.volume = 0.65
            if bell.play() { bells.append(bell) }
        } catch { problem = error.localizedDescription }
    }

    func setVolume(_ volume: Double) { score?.volume = Float(volume) }

    func toggle(_ scene: Sanctuary, volume: Double) {
        if playing { stop() }
        else { play(scene, volume: volume) }
    }

    func follow(_ scene: Sanctuary, volume: Double) {
        if playing && landscape != scene { play(scene, volume: volume) }
    }

    private func play(_ scene: Sanctuary, volume: Double) {
        do {
            let next = try player(scene.rawValue, "m4a")
            next.numberOfLoops = -1
            next.volume = 0
            next.prepareToPlay()
            guard next.play() else { throw ZenError("Couldn’t play the soundscape. Check the audio output.") }
            fadeOut()
            next.setVolume(Float(volume), fadeDuration: 1.4)
            score = next
            landscape = scene
            playing = true
            problem = nil
        } catch { problem = error.localizedDescription }
    }

    func stop() {
        fadeOut()
        score = nil
        playing = false
    }

    private func fadeOut() {
        guard let old = score else { return }
        old.setVolume(0, fadeDuration: 0.85)
        Task {
            try? await Task.sleep(for: .seconds(0.9))
            old.stop()
        }
    }
}
