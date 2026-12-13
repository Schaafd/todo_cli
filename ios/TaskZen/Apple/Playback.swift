import AVFAudio
import Foundation

/// Prepare files and negotiate the hardware route off the UI thread. The
/// sequence number keeps a late load from restarting a paused soundscape.
actor Playback {
    private struct Channel {
        let name: String
        let player: AVAudioPlayer
    }
    enum Layer { case score, nature }
    private var channels: [Layer: Channel] = [:]
    private var fading: [UUID: AVAudioPlayer] = [:]
    private var bells: [UUID: AVAudioPlayer] = [:]
    private var sequence = 0
    private var active = false
    private var background = false

    private func player(_ name: String, _ ext: String) throws -> AVAudioPlayer {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext) else {
            throw ZenError("Missing \(name) audio. Please reinstall the latest build.")
        }
        let result = try AVAudioPlayer(contentsOf: url)
        guard result.prepareToPlay() else { throw ZenError("Couldn’t prepare \(name) for playback.") }
        return result
    }

    private func activate(audible: Bool, background playWhenLocked: Bool) throws {
        let session = AVAudioSession.sharedInstance()
        let category: AVAudioSession.Category = audible ? .playback : .ambient
        let options: AVAudioSession.CategoryOptions = audible && !playWhenLocked ? .mixWithOthers : []
        let change = session.category != category || (audible && session.categoryOptions.contains(.mixWithOthers) == playWhenLocked)
        if active && !change { return }
        if change {
            try session.setCategory(category, mode: .default, options: options)
        }
        try session.setActive(true)
        active = true
        background = playWhenLocked
    }

    private func releaseIfIdle() {
        guard active, !channels.values.contains(where: { $0.player.isPlaying }),
              bells.isEmpty, fading.isEmpty else { return }
        active = false
        background = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    func ring(_ style: Chime, audible: Bool) throws {
        let inMix = channels.values.contains { $0.player.isPlaying }
        try activate(audible: audible || inMix, background: inMix && background)
        defer { releaseIfIdle() }
        if bells.count >= 3, let id = bells.keys.first { bells.removeValue(forKey: id)?.stop() }
        let bell = try player(style.rawValue, "wav")
        bell.volume = 0.68
        guard bell.play() else { throw ZenError("Couldn’t play the chime. Check the output in Control Center.") }
        let id = UUID()
        bells[id] = bell
        let duration = bell.duration
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(duration + 0.12))
            await self?.finishBell(id)
        }
    }

    private func finishBell(_ id: UUID) {
        bells.removeValue(forKey: id)?.stop()
        releaseIfIdle()
    }

    @discardableResult
    func play(_ mix: Soundscape, scene: Sanctuary, request: Int) throws -> Bool {
        guard request >= sequence else { return false }
        sequence = request
        guard mix.audible else {
            pause(request: request)
            throw ZenError("Both layers are quiet. Raise a volume in Soundscapes.")
        }
        do {
            try activate(audible: true, background: mix.background)
            try play(mix.score.asset(in: scene), on: .score, level: mix.musicLevel)
            try play(mix.nature.asset, on: .nature, level: mix.natureLevel)
            return true
        } catch {
            pause(request: request, reset: true)
            throw error
        }
    }

    private func play(_ asset: String?, on layer: Layer, level: Double) throws {
        let previous = channels[layer]
        guard let asset, level > 0 else {
            if let old = channels.removeValue(forKey: layer) { fadeOut(old) }
            return
        }
        if let current = previous, current.name == asset, current.player.isPlaying {
            current.player.volume = Float(level)
            return
        }
        let same = previous?.name == asset
        let next: AVAudioPlayer
        if let previous, same { next = previous.player }
        else { next = try player(asset, "m4a") }
        let crossfade = !same && previous?.player.isPlaying == true
        next.numberOfLoops = -1
        // A new session starts at the requested gain even if iOS delays a
        // fade. The only ramp is between two already audible tracks.
        next.volume = Float(level) * (crossfade ? 0.35 : 1)
        guard next.play(), next.isPlaying else {
            throw ZenError("No audio output. Choose a speaker or headphones in Control Center and try again.")
        }
        channels[layer] = Channel(name: asset, player: next)
        if crossfade, let previous {
            next.setVolume(Float(level), fadeDuration: 0.32)
            fadeOut(previous)
        }
    }

    private func fadeOut(_ old: Channel) {
        guard old.player.isPlaying else { old.player.stop(); return }
        let id = UUID()
        // Bound work even when rapidly swiping between lists.
        if fading.count >= 2, let first = fading.keys.first { fading.removeValue(forKey: first)?.stop() }
        fading[id] = old.player
        old.player.setVolume(0, fadeDuration: 0.29)
        Task { [weak self] in
            try? await Task.sleep(for: .milliseconds(340))
            await self?.finishFade(id)
        }
    }

    private func finishFade(_ id: UUID) {
        fading.removeValue(forKey: id)?.stop()
        releaseIfIdle()
    }

    func pause(request: Int, reset: Bool = false) {
        guard request >= sequence else { return }
        sequence = request
        for channel in channels.values {
            if reset { channel.player.stop() } else { channel.player.pause() }
        }
        if reset { channels.removeAll() }
        for player in fading.values { player.stop() }
        fading.removeAll()
        for player in bells.values { player.stop() }
        bells.removeAll()
        releaseIfIdle()
    }

    func isPlaying(_ layer: Layer) -> Bool { channels[layer]?.player.isPlaying == true }
    func position(_ layer: Layer) -> TimeInterval { channels[layer]?.player.currentTime ?? 0 }
}
