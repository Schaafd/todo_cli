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
        #if DEBUG && targetEnvironment(simulator)
        let fixture = ProcessInfo.processInfo.arguments.contains("--zen-blank")
        workspace.alerts.start(sample: workspace.isPreview || fixture)
        if fixture { workspace.plus.useSample(unlocked: false) }
        #else
        workspace.alerts.start(sample: workspace.isPreview)
        #endif
        workspace.plus.start()
        let state = Desk(workspace)
        #if DEBUG && targetEnvironment(simulator)
        let flags = ProcessInfo.processInfo.arguments
        if flags.contains("--zen-sample") && flags.contains("--zen-projects") {
            state.showProjects = true
            state.portal = true
        }
        #endif
        _library = StateObject(wrappedValue: workspace)
        _desk = StateObject(wrappedValue: state)
    }

    var body: some Scene {
        WindowGroup {
            Workspace()
                .environmentObject(library)
                .environmentObject(desk)
                .environmentObject(desk.sound)
                #if DEBUG && targetEnvironment(simulator)
                .task {
                    let flags = ProcessInfo.processInfo.arguments
                    guard flags.contains("--zen-sample"), flags.contains("--zen-transition") else { return }
                    do { try await Task.sleep(for: .seconds(1)) } catch { return }
                    desk.previewPortal()
                }
                #endif
        }
    }
}
