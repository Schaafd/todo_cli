import SwiftUI

@main
@MainActor
struct TaskZenApp: App {
    @StateObject private var library: Library
    @StateObject private var desk: Desk

    init() {
        let workspace: Library
        #if ZEN_PREVIEW && targetEnvironment(macCatalyst)
        workspace = SimulatorFixture.sample()
        #elseif DEBUG && targetEnvironment(simulator)
        workspace = SimulatorFixture.library() ?? Library()
        #else
        workspace = Library()
        #endif
        _library = StateObject(wrappedValue: workspace)
        _desk = StateObject(wrappedValue: Desk(workspace))
    }

    var body: some Scene {
        WindowGroup {
            Workspace()
                .environmentObject(library)
                .environmentObject(desk)
                .environmentObject(desk.sound)
        }
    }
}
