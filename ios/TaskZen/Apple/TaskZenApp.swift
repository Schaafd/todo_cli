import SwiftUI
import AppIntents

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
        if fixture { workspace.plus.useSample(unlocked: false) }
        #else
        let fixture = false
        #endif
        let sample = workspace.isPreview || fixture
        workspace.alerts.start(sample: sample)
        workspace.plus.start()
        let state = Desk(workspace)
        if !sample {
            ZenActions.active = state
            ZenShortcuts.updateAppShortcutParameters()
            workspace.searchIndex.start(workspace.vault)
        }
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
                #if ZEN_PREVIEW && targetEnvironment(macCatalyst)
                .onAppear {
                    // Allow both phone and expanded layouts in the standalone sample.
                    for case let scene as UIWindowScene in UIApplication.shared.connectedScenes {
                        scene.sizeRestrictions?.minimumSize = CGSize(width: 320, height: 540)
                    }
                }
                #endif
                #if DEBUG && targetEnvironment(simulator)
                .task {
                    let flags = ProcessInfo.processInfo.arguments
                    guard flags.contains("--zen-sample"), flags.contains("--zen-transition") else { return }
                    do { try await Task.sleep(for: .seconds(1)) } catch { return }
                    if flags.contains("--zen-switch") {
                        let duration = desk.motion.duration(at: desk.pace, reveal: desk.revealStyle)
                        let sameCrest = desk.motion.duration(at: desk.pace) * 0.72 / max(0.01, duration)
                        desk.previewPortal(at: flags.contains("--zen-arrived") ? 0.998 : sameCrest, switchLists: true)
                    } else {
                        let point = flags.contains("--zen-fall") ? 0.12 : flags.contains("--zen-impact") ? 0.185 : 0.37
                        desk.previewPortal(at: point)
                    }
                }
                #endif
        }
    }
}
