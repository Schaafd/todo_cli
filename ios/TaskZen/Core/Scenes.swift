import Foundation

enum ScenePack: String, Identifiable, CaseIterable {
    case essentials = "Essentials", landscape = "Landscapes", wildlife = "Animals", art = "Art"
    case prints = "Prints", design = "Graphic design", gradients = "Gradients", colors = "Colors"

    var id: Self { self }
    var scenes: [Sanctuary] {
        switch self {
        case .essentials: return [.tarn, .grove, .tide, .dune]
        case .landscape: return [.aurora, .terraces]
        case .wildlife: return [.egret, .fox]
        case .art: return [.crane, .waterlily]
        case .prints: return [.wave, .linen, .contour]
        case .design: return [.orbit, .studio, .solstice]
        case .gradients: return [.nebula, .lagoon, .peach, .rain, .glacier]
        case .colors: return [.black, .denim, .plum, .cedar, .ochre, .peacock]
        }
    }
}

enum Sanctuary: String, CaseIterable, Codable, Identifiable, Sendable {
    case tarn = "Tarn", grove = "Grove", tide = "Tide", dune = "Dune"
    case aurora = "Aurora", terraces = "Terraces", egret = "Egret", fox = "Fox"
    case crane = "Crane", waterlily = "Waterlily"
    case wave, linen, contour, orbit, studio, solstice, nebula, lagoon, peach, rain, glacier
    case black, denim, plum, cedar, ochre, peacock

    var id: String { rawValue }
    static let originals = ScenePack.essentials.scenes
    private static let packs = Dictionary(uniqueKeysWithValues: ScenePack.allCases.flatMap { pack in
        pack.scenes.map { ($0, pack) }
    })
    var pack: ScenePack { Self.packs[self] ?? .essentials }
    var premium: Bool { pack != .essentials }
    var photo: Bool { [.essentials, .landscape, .wildlife, .art].contains(pack) }
    var title: String {
        switch self {
        case .tarn: return "Stillwater"
        case .grove: return "Cedar light"
        case .tide: return "Moon tide"
        case .dune: return "Amber dunes"
        case .aurora: return "Polar sky"
        case .terraces: return "Rice terraces"
        case .egret: return "White egret"
        case .fox: return "Snow fox"
        case .crane: return "Vermilion sun"
        case .waterlily: return "Water lilies"
        case .wave: return "Indigo waves"
        case .linen: return "Rose linen"
        case .contour: return "Contours"
        case .orbit: return "Orbit"
        case .studio: return "Atelier"
        case .solstice: return "Solstice"
        case .nebula: return "Afterglow"
        case .lagoon: return "Lagoon"
        case .peach: return "Apricot sky"
        case .rain: return "Raincloud"
        case .glacier: return "Glacier"
        case .black: return "Black"
        case .denim: return "Denim"
        case .plum: return "Plum"
        case .cedar: return "Cedar"
        case .ochre: return "Terracotta"
        case .peacock: return "Petrol"
        }
    }
    /// All scenes share the four original scores. New art never needs to
    /// download sound or interrupt a track shared with the previous scene.
    var music: Sanctuary {
        switch self {
        case .tarn, .egret, .contour, .rain, .glacier, .black, .denim: return .tarn
        case .grove, .terraces, .studio, .cedar, .lagoon, .peacock: return .grove
        case .tide, .aurora, .fox, .waterlily, .wave, .nebula, .plum, .orbit: return .tide
        case .dune, .crane, .linen, .solstice, .peach, .ochre: return .dune
        }
    }
    var score: String {
        switch music {
        case .grove: return "Under the canopy"
        case .tide: return "Blue hour"
        case .dune: return "Slow horizons"
        default: return "First light"
        }
    }
}

enum PortalStyle: String, CaseIterable, Identifiable, Codable {
    case prism = "Prism warp", vortex = "Vortex", ripple = "Tidal ripple", dissolve = "Soft fade", off = "Off"
    var id: Self { self }
    var icon: String {
        switch self {
        case .prism: return "rainbow"
        case .vortex: return "hurricane"
        case .ripple: return "water.waves"
        case .dissolve: return "circle.lefthalf.filled"
        case .off: return "circle.slash"
        }
    }
    var duration: Double {
        switch self {
        case .prism: return 1.65
        case .vortex: return 1.90
        case .ripple: return 3.15
        case .dissolve: return 0.70
        case .off: return 0
        }
    }
    var warps: Bool { self != .off && self != .dissolve }
    func duration(at pace: PortalPace, reveal: PortalReveal = .flow) -> TimeInterval {
        (duration + (warps && reveal == .after ? PortalReveal.fade : 0)) * pace.scale
    }
}

/// Flow uses the moving aperture in the shader. After keeps the old
/// surface intact through the last crest, then dissolves it in place.
enum PortalReveal: String, CaseIterable, Codable, Sendable {
    case flow = "With motion", after = "After motion"
    static let fade = 0.62

    func phases(at progress: Double, style: PortalStyle) -> (motion: Double, opacity: Double) {
        let t = min(1, max(0, progress))
        guard style.warps && self == .after else { return (t, 1 - t) }
        let elapsed = t * (style.duration + Self.fade)
        let fade = min(1, max(0, (elapsed - style.duration) / Self.fade))
        return (min(1, elapsed / style.duration), 1 - fade * fade * (3 - 2 * fade))
    }
}

enum PortalPace: String, CaseIterable, Codable {
    case brisk = "Brisk", natural = "Natural", unhurried = "Unhurried"

    var scale: Double {
        switch self {
        case .brisk: return 0.60
        case .natural: return 1
        case .unhurried: return 1.30
        }
    }
}

enum SceneScope: String, CaseIterable, Identifiable {
    case list = "This list", project = "Project", general = "Default"
    var id: Self { self }
}

extension Preferences {
    // Preserve an existing custom default on upgrade. A user can opt
    // into variation with any background, including a Plus selection.
    var variesByList: Bool { varyScenes ?? (landscape == .tarn) }

    /// A list inside a project can be styled independently from that same
    /// list across all projects. Project names may contain punctuation.
    private static func listKey(_ lens: Lens, in project: String?) -> String {
        "\(lens.rawValue):\(project ?? "")"
    }

    func assigned(_ scope: SceneScope, project: String?, lens: Lens) -> Sanctuary? {
        switch scope {
        case .list: return lists?[Self.listKey(lens, in: project)]
        case .project: return project.flatMap { projects[$0] }
        case .general: return landscape
        }
    }

    mutating func assign(_ scene: Sanctuary?, to scope: SceneScope, project: String?, lens: Lens) {
        switch scope {
        case .list:
            if lists == nil { lists = [:] }
            lists?[Self.listKey(lens, in: project)] = scene
        case .project:
            if let project { projects[project] = scene }
        case .general:
            landscape = scene ?? .tarn
            if varyScenes == nil { varyScenes = false }
        }
    }

    func scene(for project: String?, lens: Lens, plus: Bool, avoiding previous: Sanctuary? = nil) -> Sanctuary {
        func available(_ scope: SceneScope) -> Sanctuary? {
            guard let choice = assigned(scope, project: project, lens: lens), plus || !choice.premium else { return nil }
            return choice
        }
        if let fixed = available(.list) { return fixed }
        let base = available(.project) ?? available(.general) ?? .tarn
        guard variesByList, lens != .open else { return base }

        // Rotate within the chosen family. Two-scene packs get a wider
        // palette from Essentials. Never select a locked scene.
        var options = base.pack.scenes
        if options.count < 4 { options += Sanctuary.originals }
        let start = options.firstIndex(of: base) ?? 0
        let offset = 1 + (lens.rawValue - 2) % (options.count - 1)
        let preferred = options[(start + offset) % options.count]
        if preferred != previous { return preferred }
        return options[(start + 1 + offset % (options.count - 1)) % options.count]
    }
}
