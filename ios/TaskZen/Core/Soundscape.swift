import Foundation

enum Score: String, CaseIterable, Codable, Sendable, Identifiable {
    case scene, off
    case satie = "Satie", prelude = "Prelude", cello = "Cello", nocturne = "Nocturne"
    case waltz = "Waltz", goldberg = "Goldberg"
    case tarn = "Tarn", grove = "Grove", tide = "Tide", dune = "Dune"

    var id: Self { self }

    func asset(in scene: Sanctuary) -> String? {
        switch self {
        case .scene: return scene.music.rawValue
        case .off: return nil
        default: return rawValue
        }
    }

    var title: String {
        switch self {
        case .scene: return "Follow the scene"
        case .off: return "No music"
        case .satie: return "Gymnopédie No. 1"
        case .prelude: return "Prelude in C major"
        case .cello: return "Cello Suite No. 1 · Prelude"
        case .nocturne: return "Nocturne in E-flat"
        case .waltz: return "Gran Vals"
        case .goldberg: return "Goldberg Variations · Aria"
        default: return Sanctuary(rawValue: rawValue)?.score ?? rawValue
        }
    }

    var artist: String {
        switch self {
        case .satie: return "Satie · Robin Alciatore, Musopen"
        case .prelude, .goldberg: return "Bach · Kimiko Ishizaka"
        case .cello: return "Bach · Chris (Fopseh)"
        case .nocturne: return "Chopin · Membeth"
        case .waltz: return "Tárrega · Joni Ikäläinen"
        case .off: return "Just nature"
        default: return "Task Zen"
        }
    }
}

enum Nature: String, CaseIterable, Codable, Sendable, Identifiable {
    case off, rain = "Rain", coast = "Coast", dawn = "Dawn", brook = "Brook"
    case cricket = "Cricket", hearth = "Hearth"
    var id: Self { self }
    var asset: String? { self == .off ? nil : rawValue }
    var title: String {
        switch self {
        case .off: return "No nature sounds"
        case .rain: return "Rain & distant thunder"
        case .coast: return "Pacific swells"
        case .dawn: return "Dawn chorus"
        case .brook: return "Forest stream"
        case .cricket: return "Desert night"
        case .hearth: return "Open fire"
        }
    }
    var icon: String {
        switch self {
        case .off: return "speaker.slash"
        case .rain: return "cloud.rain"
        case .coast: return "water.waves"
        case .dawn: return "bird"
        case .brook: return "drop"
        case .cricket: return "moon.stars"
        case .hearth: return "flame"
        }
    }
}

enum Chime: String, CaseIterable, Codable, Sendable, Identifiable {
    case check = "Check", bloom = "Bloom", drop = "Drop", bowl = "Bowl"
    var id: Self { self }
}

extension Preferences {
    var completionSound: Chime { chimeStyle ?? .check }
}

struct Soundscape: Equatable, Codable, Sendable {
    var score: Score = .scene
    var nature: Nature = .off
    var musicLevel = 0.66
    var natureLevel = 0.55
    var background = false

    var audible: Bool {
        (score != .off && musicLevel > 0) || (nature != .off && natureLevel > 0)
    }

    func title(in scene: Sanctuary) -> String {
        let music = score == .scene ? scene.score : score.title
        if score == .off { return nature.title }
        return nature == .off ? music : music + " + " + nature.title
    }

    /// Clamp the levels even when restoring settings from an old backup.
    var valid: Self {
        var result = self
        if score == .off && nature == .off { result.score = .scene }
        result.musicLevel = musicLevel.isFinite ? min(1, max(0, musicLevel)) : 0
        result.natureLevel = natureLevel.isFinite ? min(1, max(0, natureLevel)) : 0
        return result
    }
}
