#if (DEBUG && targetEnvironment(simulator)) || (ZEN_PREVIEW && targetEnvironment(macCatalyst))
import Foundation

/// XCUITest and screenshot fixtures are confined to a debug simulator.
/// A normal launch always opens the user's own workspace.
@MainActor
enum SimulatorFixture {
    #if targetEnvironment(simulator)
    static func library() -> Library? {
        let args = ProcessInfo.processInfo.arguments
        if args.contains("--zen-blank") {
            let folder = FileManager.default.temporaryDirectory.appendingPathComponent("ZenUITest", isDirectory: true)
            let disk = VaultDisk(directory: folder)
            if args.contains("--zen-reset") { try? disk.persist(Vault()) }
            return Library(disk: disk)
        }
        // The host of a unit test must not start a live StoreKit listener
        // before SKTestSession has installed its local catalog.
        if ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil { return sample() }
        guard args.contains("--zen-sample") else { return nil }
        return sample()
    }
    #endif

    static func sample() -> Library {
        let args = ProcessInfo.processInfo.arguments
        var sample = Vault()
        let now = Date.now
        let lines = [
            "Send the cover proofs #studio due today ~high [pin]",
            "Book a cabin #weekend due today",
            "Take the long way home #personal due today",
            "Press wildflowers #weekend due today",
            "Pack the sketchbook #weekend due today",
            "Make tea #personal due today",
            "Pick up film #studio due tomorrow",
            "Call Rowan #personal @phone due yesterday",
            "Read the trail notes #weekend",
        ]
        do {
            for line in lines {
                let task = try Capture.parse(line, id: sample.book.next, project: "inbox", now: now)
                try sample.book.save(task, now: now)
            }
            try sample.book.toggle(5, now: now)
            try sample.book.toggle(6, now: now)
            let slug = args.first(where: { $0.hasPrefix("--zen-scene=") })?.dropFirst("--zen-scene=".count)
            // Today opens on Stillwater. A named scene is an exact fixture.
            sample.preferences.landscape = slug.flatMap { Sanctuary(rawValue: String($0)) } ?? .dune
            sample.preferences.varyScenes = slug == nil
            if args.contains("--zen-after") { sample.preferences.portalReveal = .after }
            sample.preferences.lastLens = args.contains("--zen-open") ? .open : .today
            if args.contains("--zen-manual") { sample.preferences.order = .manual }
            if args.contains("--zen-vortex") { sample.preferences.portalStyle = .vortex }
            if args.contains("--zen-ripple") { sample.preferences.portalStyle = .ripple }
            if args.contains("--zen-board") {
                sample.preferences.board = true
                sample.book.items[2]?.setStatus(.inProgress, now: now)
                sample.book.items[4]?.setStatus(.blocked, now: now)
            }
            sample.preferences.projects = ["studio": .grove, "weekend": .tide, "personal": .dune]
            sample.preferences.mode = args.contains("--zen-terminal") ? .terminal : .calm
            #if targetEnvironment(simulator)
            sample.preferences.chime = false
            #else
            if args.contains("--zen-muted") { sample.preferences.chime = false }
            #endif
            sample.preferences.haptics = false
            return Library(preview: sample)
        } catch { preconditionFailure(error.localizedDescription) }
    }
}
#endif
