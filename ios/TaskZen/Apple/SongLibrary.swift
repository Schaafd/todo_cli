import Combine
import MediaPlayer

enum SongLibrary {
    static let denied = ZenError("To choose or play library songs, allow Media & Apple Music for Task Zen in Settings. You can still add song links.")

    static func authorize() async throws {
        let initial = MPMediaLibrary.authorizationStatus()
        let state = initial == .notDetermined ? await MPMediaLibrary.requestAuthorization() : initial
        guard state == .authorized else { throw denied }
    }

    /// A single filtered lookup per selected song. No library enumeration or
    /// background indexing. The first song must still exist before playback.
    static func items(_ ids: [UInt64]) throws -> [MPMediaItem] {
        var matches = [MPMediaItem]()
        for id in ids {
            try Task.checkCancellation()
            let query = MPMediaQuery.songs()
            query.addFilterPredicate(MPMediaPropertyPredicate(value: NSNumber(value: id),
                                                             forProperty: MPMediaItemPropertyPersistentID))
            if let item = query.items?.first, item.persistentID == id { matches.append(item) }
            else if matches.isEmpty { throw ZenError("This song is no longer in your Music library. Add it again or choose another song.") }
        }
        return matches
    }
}

enum SongPlayback: Equatable {
    case stopped, paused(UInt64), playing(UInt64)
}

@MainActor protocol SongPlayer: AnyObject {
    var changed: ((SongPlayback) -> Void)? { get set }
    var state: SongPlayback { get }
    var authorized: Bool { get }
    func prepare(_ ids: [UInt64]) async throws
    func play()
    func pause()
    func stop()
}

/// The application queue is isolated from the user's queue in Music. Create
/// it only after a user-initiated play request has obtained permission.
@MainActor
final class MusicOutput: SongPlayer {
    var changed: ((SongPlayback) -> Void)?
    private var controller: MPMusicPlayerController?
    private var observer: AnyCancellable?
    var authorized: Bool { MPMediaLibrary.authorizationStatus() == .authorized }

    var state: SongPlayback {
        guard let controller, let id = controller.nowPlayingItem?.persistentID else { return .stopped }
        switch controller.playbackState {
        case .playing, .seekingBackward, .seekingForward: return .playing(id)
        case .paused, .interrupted: return .paused(id)
        default: return .stopped
        }
    }

    func prepare(_ ids: [UInt64]) async throws {
        try await SongLibrary.authorize()
        try Task.checkCancellation()
        let query = Task.detached(priority: .userInitiated) { try SongLibrary.items(ids) }
        let items = try await withTaskCancellationHandler(operation: { try await query.value },
                                                         onCancel: { query.cancel() })
        try Task.checkCancellation()
        guard !items.isEmpty, authorized else { throw SongLibrary.denied }
        let player = MPMusicPlayerController.applicationQueuePlayer
        controller = player
        player.setQueue(with: MPMediaItemCollection(items: items))
        player.shuffleMode = .off
        player.repeatMode = .none
        do { try await player.prepareToPlay() }
        catch { throw ZenError("Music couldn’t load this song. Check that it plays in Music, then try again.") }
        try Task.checkCancellation()
        let center = NotificationCenter.default
        observer = center.publisher(for: .MPMusicPlayerControllerPlaybackStateDidChange, object: player)
            .merge(with: center.publisher(for: .MPMusicPlayerControllerNowPlayingItemDidChange, object: player))
            .receive(on: RunLoop.main).sink { [weak self] _ in
                guard let self else { return }
                changed?(state)
            }
        player.beginGeneratingPlaybackNotifications()
    }

    func play() { controller?.play() }
    func pause() { controller?.pause() }

    func stop() {
        guard let player = controller else { return }
        if observer != nil { player.endGeneratingPlaybackNotifications() }
        observer = nil
        controller = nil
        player.stop()
    }
}
