#if DEBUG && targetEnvironment(simulator)
import Foundation

/// XCUITest and screenshot fixtures are confined to a debug simulator.
/// A normal launch always opens the user's own workspace.
@MainActor
enum SimulatorFixture {
    static func library() -> Library? {
        let args = ProcessInfo.processInfo.arguments
        if args.contains("--zen-blank") {
            let folder = FileManager.default.temporaryDirectory.appendingPathComponent("ZenUITest", isDirectory: true)
            let disk = VaultDisk(directory: folder)
            if args.contains("--zen-reset") { try? disk.persist(Vault()) }
            return Library(disk: disk)
        }
        guard args.contains("--zen-sample") else { return nil }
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
            sample.preferences.landscape = slug.flatMap { Sanctuary(rawValue: String($0)) } ?? .tarn
            sample.preferences.lastLens = .today
            sample.preferences.projects = ["studio": .grove, "weekend": .tide, "personal": .dune]
            sample.preferences.mode = args.contains("--zen-terminal") ? .terminal : .calm
            sample.preferences.chime = false
            sample.preferences.haptics = false
            return Library(preview: sample)
        } catch { preconditionFailure(error.localizedDescription) }
    }
}
#endif
