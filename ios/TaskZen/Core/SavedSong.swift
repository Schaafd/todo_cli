import Foundation

/// A reference chosen by the listener, never audio, account data or a share token.
struct SavedSong: Identifiable, Codable, Equatable, Sendable {
    enum Source: Hashable, Codable, Sendable {
        case library(UInt64)
        case spotify(String)
        case apple(storefront: String, track: UInt64, album: UInt64?)
    }

    let source: Source
    let title: String
    let artist: String

    var id: String {
        switch source {
        case .library(let id): return "library-\(id)"
        case .spotify(let id): return "spotify-\(id)"
        case .apple(_, let id, _): return "apple-\(id)"
        }
    }

    var service: String {
        if case .spotify = source { return "Spotify" }
        return "Apple Music"
    }

    var libraryID: UInt64? {
        if case .library(let id) = source, id > 0 { return id }
        return nil
    }

    init?(libraryID: UInt64, title: String?, artist: String?) {
        guard libraryID > 0 else { return nil }
        source = .library(libraryID)
        self.title = Self.label(title).isEmpty ? "Untitled song" : Self.label(title)
        self.artist = Self.label(artist)
    }

    init(link: String, title: String) throws {
        let name = Self.label(title)
        guard !name.isEmpty else { throw ZenError("Give the song a name so you can find it again.") }
        guard let choice = Self.parse(link.trimmed) else {
            throw ZenError("Paste a song link from Spotify or Apple Music. Choose Share, then Copy Link on a single song.")
        }
        self.source = choice
        self.title = name
        artist = ""
    }

    // Rebuild from known hosts and identifiers, including after restoring a
    // snapshot. Never open a pasted URL or carry its tracking parameters.
    var destination: URL? {
        switch source {
        case .library: return nil
        case .spotify(let id):
            guard Self.validSpotifyID(id) else { return nil }
            return URL(string: "https://open.spotify.com/track/\(id)")
        case let .apple(country, track, album):
            guard Self.validStore(country), track > 0 else { return nil }
            let base = "https://music.apple.com/\(country)"
            if let album, album > 0 { return URL(string: "\(base)/album/\(album)?i=\(track)") }
            return URL(string: "\(base)/song/\(track)")
        }
    }

    private static func parse(_ raw: String) -> Source? {
        guard raw.utf8.count <= 4096 else { return nil }
        if raw.hasPrefix("spotify:track:") {
            let id = String(raw.dropFirst("spotify:track:".count))
            return validSpotifyID(id) ? .spotify(id) : nil
        }
        guard let url = URLComponents(string: raw), url.scheme?.lowercased() == "https",
              url.user == nil, url.password == nil, url.port == nil else { return nil }
        var path = url.path.split(separator: "/").map(String.init)
        switch url.host?.lowercased() {
        case "open.spotify.com":
            if path.first?.hasPrefix("intl-") == true { path.removeFirst() }
            guard path.count == 2, path[0] == "track", validSpotifyID(path[1]) else { return nil }
            return .spotify(path[1])
        case "music.apple.com":
            guard (3...4).contains(path.count), validStore(path[0]), let last = path.last,
                  let number = UInt64(last), number > 0 else { return nil }
            let country = path[0].lowercased()
            if path[1] == "song" { return .apple(storefront: country, track: number, album: nil) }
            let ids = (url.queryItems ?? []).filter { $0.name == "i" }
            guard path[1] == "album", ids.count == 1, let rawID = ids.first?.value,
                  let track = UInt64(rawID), track > 0 else { return nil }
            return .apple(storefront: country, track: track, album: number)
        default: return nil
        }
    }

    private static func validSpotifyID(_ id: String) -> Bool {
        id.utf8.count == 22 && id.allSatisfy { $0.isASCII && ($0.isLetter || $0.isNumber) }
    }

    private static func validStore(_ name: String) -> Bool {
        name.utf8.count == 2 && name.allSatisfy { $0.isASCII && $0.isLetter }
    }

    private static func label(_ text: String?) -> String {
        String((text ?? "").split(whereSeparator: \.isWhitespace).joined(separator: " ").prefix(240))
    }
}

extension Preferences {
    var songs: [SavedSong] { selectedSongs ?? [] }

    mutating func addSongs(_ incoming: [SavedSong]) {
        var slots = [String: Int]()
        var result = [SavedSong]()
        for song in songs + incoming {
            if let slot = slots[song.id] { result[slot] = song }
            else {
                slots[song.id] = result.count
                result.append(song)
            }
        }
        selectedSongs = result
    }

    mutating func forget(_ song: SavedSong) {
        selectedSongs?.removeAll { $0.id == song.id }
        if selectedSongs?.isEmpty == true { selectedSongs = nil }
    }
}
