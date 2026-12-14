import SwiftUI
import Combine
import EventKit
import AVFAudio
import AuthenticationServices
import CoreSpotlight

struct Workspace: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @Environment(\.scenePhase) private var phase
    @Environment(\.horizontalSizeClass) private var widthClass
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.dynamicTypeSize) private var type
    @FocusState private var keyboard: Bool
    private let tick = Timer.publish(every: 15, on: .main, in: .common).autoconnect()

    static func usesTwoPanes(_ size: CGSize, width: UserInterfaceSizeClass?, text: DynamicTypeSize) -> Bool {
        width == .regular && size.width >= 600 && size.height >= 456 && !text.isAccessibilitySize
    }

    private var stage: some View {
        GeometryReader { proxy in
            let size = proxy.size
            let wide = Self.usesTwoPanes(size, width: widthClass, text: type)
            ZStack(alignment: .bottom) {
                Scenery().ignoresSafeArea()

                if let reason = library.blocked {
                    recovery(reason)
                } else {
                    content(size: size, wide: wide)
                        .opacity(desk.previousScene != nil && desk.motion == .dissolve ? 0.36 + 0.64 * desk.reveal : 1)
                        .accessibilityHidden(desk.portal)
                        .allowsHitTesting(!desk.portal)
                    if let pulse = desk.pulse, !reduced {
                        CompletionWave(pulse: pulse, color: desk.terminal ? Color.jade : desk.scene.highlight)
                            .onAppear { desk.playPulse(pulse.id) }
                            .id(pulse.id)
                    }
                    if let message = library.notice, !desk.portal {
                        toast(message).padding(.bottom, desk.terminal ? 106 : 80)
                    }
                    if desk.portal {
                        Portals(size: size, projects: desk.showProjects || desk.project != nil)
                            .transition(desk.motion == .off ? .identity : .opacity.combined(with: .scale(scale: 0.98)))
                    }
                }
            }
            .background(PortalAnchor(surface: desk.surface))
            .coordinateSpace(name: "workspace")
            .modifier(PortalPass(style: desk.motion, active: desk.previousScene != nil,
                                 origin: desk.sceneOrigin, frame: desk.portalFrame, amount: desk.reveal,
                                 reveal: desk.revealStyle))
            .simultaneousGesture(DragGesture(minimumDistance: 0).onChanged { _ in
                if desk.previousScene != nil { desk.endTransition() }
            }, including: desk.previousScene == nil ? .subviews : .all)
            .onChange(of: size) { _, _ in
                if desk.previousScene != nil { desk.endTransition() }
            }
            .animation(desk.motion == .off || desk.previousScene != nil ? nil : .easeOut(duration: 0.15),
                       value: desk.portal)
            .animation(reduced ? nil : .easeOut(duration: 0.15), value: library.notice?.id)
            .background {
                if desk.previousScene != nil {
                    let passage = desk.passage
                    Color.clear.task(id: passage) {
                        await Task.yield()
                        if !Task.isCancelled { desk.playTransition(passage) }
                    }
                }
            }
        }
    }

    private var workspace: some View {
        // The keyboard belongs to a presented editor. Keep the workspace
        // behind it at its original size through the presentation.
        stage.ignoresSafeArea(.keyboard)
        .background(Color.ink.ignoresSafeArea())
        .foregroundStyle(.white)
        .tint(desk.terminal ? Color.jade : desk.scene.highlight)
        .preferredColorScheme(.dark)
        .focusable(!desk.portal)
        .focused($keyboard)
        .focusEffectDisabled()
        .onKeyPress(phases: [.down, .repeat]) { press in
            if press.phase == .repeat && ![KeyEquivalent.upArrow, .downArrow, "j", "k"].contains(press.key) { return .handled }
            return desk.key(press)
        }
        .sheet(item: $desk.panel, onDismiss: {
            desk.panelClosed()
            if desk.panel == nil { keyboard = true }
        }) { panel in
            PanelHost(panel: panel)
                .presentationDragIndicator(.visible)
                .zenSheet()
                .preferredColorScheme(.dark)
                .tint(desk.terminal ? Color.jade : desk.scene.highlight)
                .modifier(ErrorPresenter(library: library))
        }
        .confirmationDialog("Delete this task?", isPresented: confirmingDeletion, titleVisibility: .visible,
                            presenting: desk.deletion) { item in
            Button("Delete task", role: .destructive) { desk.remove(item) }
            Button("Cancel", role: .cancel) { desk.deletion = nil }
        } message: { item in Text(item.title) }
        .modifier(ErrorPresenter(library: library))
    }

    private var navigation: some View {
        workspace.onAppear {
            keyboard = true
            desk.reduceMotion = reduced
            library.setActive(phase == .active)
        }
        .onChange(of: desk.portal) { _, showing in
            if !showing { keyboard = true }
            else if desk.previousScene != nil { desk.endTransition() }
        }
        .onChange(of: desk.panel?.id) { _, new in
            if new != nil && desk.previousScene != nil { desk.endTransition() }
        }
        .onChange(of: reduced) { _, active in
            desk.reduceMotion = active
            if active { desk.pulse = nil; desk.transition(from: desk.scene) }
        }
        .onChange(of: library.settings.portalStyle) { _, _ in desk.transition(from: desk.scene) }
        .onChange(of: library.settings.portalPace) { _, _ in desk.endTransition() }
        .onChange(of: library.settings.portalReveal) { _, _ in desk.endTransition() }
        .onChange(of: library.settings.selectedSongs) { _, songs in sound.reconcileSongs(songs ?? []) }
        .onChange(of: library.hasPlus) { _, _ in
            desk.transition(from: desk.scene)
            desk.reconcileSelection()
        }
        .onChange(of: library.revision) { _, _ in
            if desk.previousScene != nil { desk.endTransition() }
            desk.reconcileSelection()
        }
    }

    private var lifecycle: some View {
        navigation.task(id: phase) {
            if phase == .active { await desk.account.refresh() }
        }
        .task(priority: .utility) {
            if !reduced && (desk.motion.warps || library.settings.ripples) {
                await PortalRefraction.prepare()
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: ASAuthorizationAppleIDProvider.credentialRevokedNotification)) { _ in
            Task { await desk.account.remove(revoked: true) }
        }
        .onChange(of: phase) { _, state in
            library.setActive(state == .active)
            if state == .active { desk.refreshDate(); library.pulse(); sound.foreground() }
            if state != .active { desk.endTransition(); desk.pulse = nil }
            if state == .background {
                sound.enterBackground()
                desk.saveView()
            }
        }
        .onReceive(tick) { _ in
            if phase == .active { desk.refreshDate(); library.pulse() }
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.significantTimeChangeNotification)) { _ in
            desk.refreshDate()
            if library.blocked == nil { library.alerts.refresh(library.vault) }
        }
    }

    var body: some View {
        lifecycle.modifier(OpenFromAlert(alerts: library.alerts))
        .onContinueUserActivity(CSSearchableItemActionType) { activity in
            guard library.settings.spotlight == true,
                  let identifier = activity.userInfo?[CSSearchableItemActivityIdentifier] as? String else { return }
            do { try ZenActions.open(identifier, in: desk, fromSpotlight: true) }
            catch { library.error = error.localizedDescription }
        }
        .onContinueUserActivity(CSQueryContinuationActionType) { activity in
            guard library.settings.spotlight == true,
                  let query = activity.userInfo?[CSSearchQueryString] as? String else { return }
            Task {
                do { try await ZenActions.search(query, in: desk, fromSpotlight: true) }
                catch is CancellationError { return }
                catch { library.error = error.localizedDescription }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: .EKEventStoreChanged)) { _ in
            if !library.vault.routes.isEmpty { library.scheduleSync() }
        }
        .modifier(AudioEvents(sound: sound, library: library))
    }

    private var confirmingDeletion: Binding<Bool> {
        Binding(get: { desk.deletion != nil && desk.panel == nil },
                set: { if !$0 { desk.deletion = nil } })
    }

    @ViewBuilder private func content(size: CGSize, wide: Bool) -> some View {
        if desk.board {
            BoardView(agenda: desk.agenda, size: size, wide: wide)
        } else if desk.terminal {
            Terminal(agenda: desk.agenda, size: size, wide: wide)
        } else {
            SanctuaryView(size: size, wide: wide, agenda: desk.agenda)
        }
    }

    private func toast(_ message: Notice) -> some View {
        HStack(spacing: 12) {
            Text(message.text).fixedSize(horizontal: false, vertical: true)
            if message.offersUndo {
                Button("Undo") { library.undo() }
                    .fontWeight(.semibold).frame(minHeight: 44).accessibilityIdentifier("undo")
            }
            Button { library.notice = nil } label: {
                Image(systemName: "xmark").font(.footnote).frame(minWidth: 44, minHeight: 44)
            }.accessibilityLabel("Dismiss message")
        }
        .font(.subheadline).padding(.leading, 20).padding(.trailing, 7)
        .zenGlass(RoundedRectangle(cornerRadius: 24), tint: .console.opacity(0.6), interactive: false)
        .shadow(color: .black.opacity(0.3), radius: 14).padding(.horizontal, 12)
        .id(message.id)
        .onAppear { UIAccessibility.post(notification: .announcement, argument: message.text) }
    }

    private func recovery(_ reason: String) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Mark(size: 54)
                Text("Your workspace is protected").font(.title)
                Text("Task Zen couldn’t read the saved workspace. Editing and sync are paused. \(reason)")
                if library.canRecover {
                    Button("Recover previous version") { library.restore(previous: true) }
                }
                if library.canRestore {
                    Button("Restore local snapshot") { library.restore(previous: false) }
                }
                Text("Recovery saves a copy of the current file and disconnects sync. If your phone is locked, unlock it and reopen Task Zen first.")
                    .font(.footnote)
            }.padding(26)
        }.background(Color.ink)
    }
}

private struct PanelHost: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    var panel: Panel
    var body: some View {
        NavigationStack {
            switch panel.kind {
            case .quick: QuickEntry()
            case .batch(let kind, let input): QuickEntry(kind: kind, text: input)
            case .editor(let original, let seed):
                Editor(existing: original, starting: seed ?? starting, project: desk.project ?? "inbox", book: library.book)
            case .command: CommandPrompt()
            case .search: FindPanel(expression: desk.query)
            case .project: NewProject()
            default:
                secondary.toolbar {
                    ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
                }
            }
        }
    }

    private var starting: Item {
        var task = Item("", id: library.book.next, project: desk.project ?? "inbox")
        if desk.lens == .today { task.due = Day.key() }
        if desk.lens == .pinned { task.pinned = true }
        return task
    }

    @ViewBuilder private var secondary: some View {
        switch panel.kind {
        case .plus(let feature): Membership(store: library.plus, feature: feature)
        case .siri: SearchSettings(index: library.searchIndex)
        case .account: AccountView(account: desk.account)
        case .details(let id): DetailView(id: id)
        case .settings: SettingsView()
        case .sync: SyncView()
        case .files(let page): TaskFilesView(page: page)
        case .focus: FocusView()
        case .help: ShortcutsView()
        case .insights: Insights()
        case .sound: SoundView()
        case .listening: SoundscapeView(initial: library.settings.mix)
        default: EmptyView()
        }
    }
}
