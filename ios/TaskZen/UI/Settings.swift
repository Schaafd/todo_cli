import SwiftUI

extension Library {
    func binding<T>(_ path: WritableKeyPath<Preferences, T>) -> Binding<T> {
        Binding(get: { self.settings[keyPath: path] }, set: { self.preference(path, $0) })
    }
}

struct SettingsView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceMotion) private var reduced

    var body: some View {
        Form {
            Section {
                Picker("Mode", selection: library.binding(\.mode)) {
                    ForEach(Mode.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                }.pickerStyle(.segmented)
                NavigationLink { SoundView() } label: { Label("Scene & sound", systemImage: "photo") }
                NavigationLink { SyncView() } label: {
                    HStack {
                        Label("Sync & backup", systemImage: "icloud")
                        Spacer()
                        if library.review != nil || library.syncProblem != nil {
                            Image(systemName: "exclamationmark.circle.fill").foregroundStyle(Color.sun)
                        }
                    }
                }.accessibilityIdentifier("sync-settings")
                NavigationLink { Insights() } label: { Label("Activity", systemImage: "chart.bar") }
            }
            Section {
                NavigationLink { Membership(store: library.plus) } label: {
                    HStack {
                        Label("Task Zen Plus", systemImage: "sparkles")
                        Spacer()
                        if library.hasPlus { Text("Active").foregroundStyle(Color.jade) }
                        else { PlusBadge() }
                    }
                }.accessibilityIdentifier("membership")
            }
            AlertSettings(alerts: library.alerts)
            Section("Workspace") {
                Toggle("Daily reflections", isOn: library.binding(\.quotes))
                Toggle("Compact rows", isOn: library.binding(\.compact))
                Toggle("Higher contrast", isOn: library.binding(\.contrast))
                Picker("Sort by", selection: library.binding(\.order)) {
                    ForEach(Order.allCases, id: \.self) { Text($0.label).tag($0) }
                }
                Stepper("Focus · \(library.settings.focusMinutes) min", value: library.binding(\.focusMinutes),
                        in: 5...120, step: 5)
            }
            Section {
                Toggle("Completion chime", isOn: library.binding(\.chime))
                Toggle("Haptic feedback", isOn: library.binding(\.haptics))
                Toggle("Ripple", isOn: library.binding(\.ripples)).disabled(reduced)
                Button { desk.sound.ring() } label: { Label("Preview chime", systemImage: "speaker.wave.2") }
            } header: { Text("When a task is done") } footer: {
                Text(reduced ? "Reduce Motion is on. The app will confirm with text instead of a ripple." :
                        "Reduce Motion, Reduce Transparency and your system text size apply automatically.")
            }
            Section {
                NavigationLink { ShortcutsView() } label: { Label("How to use Task Zen", systemImage: "keyboard") }
                NavigationLink { PrivacyView() } label: { Label("Your data", systemImage: "hand.raised") }
                HStack {
                    Mark(size: 22)
                    Text("Task Zen")
                    Spacer()
                    Text(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0")
                        .foregroundStyle(.secondary)
                }
            }
        }.navigationTitle("Settings").navigationBarTitleDisplayMode(.inline)
    }
}

struct SoundView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @State private var volume = 0.42
    @State private var applyProject = true

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                if let project = desk.project {
                    Toggle("For \(library.book.label(project)) only", isOn: $applyProject)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 141), spacing: 14)], spacing: 20) {
                    ForEach(Sanctuary.allCases) { scene in
                        let active = scene == library.settings.scene(for: applyProject ? desk.project : nil)
                        Button { set(scene) } label: {
                            VStack(spacing: 6) {
                                CircularPhoto(scene: scene, size: 119, active: active)
                                Text(scene.title).font(.system(.headline, design: .serif)).foregroundStyle(.white)
                                Text(scene.score).font(.footnote).foregroundStyle(.white.opacity(0.8))
                            }.frame(maxWidth: .infinity)
                        }.buttonStyle(.plain).accessibilityAddTraits(active ? .isSelected : [])
                            .accessibilityIdentifier("scene-" + scene.rawValue)
                    }
                }
                Divider()
                HStack(spacing: 18) {
                    SurfaceButton(symbol: sound.playing ? "pause.fill" : "play.fill",
                                  title: sound.playing ? "Pause" : "Play", tint: desk.scene.highlight, filled: true) {
                        sound.toggle(desk.scene, volume: library.settings.volume)
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(desk.scene.score).font(.headline)
                        Text(sound.playing ? "Playing on repeat" : "Ambient music").font(.footnote).foregroundStyle(.secondary)
                    }
                }
                HStack {
                    Image(systemName: "speaker.fill")
                    Slider(value: $volume, in: 0...1, onEditingChanged: { active in
                        if !active { library.preference(\.volume, volume) }
                    })
                    .accessibilityLabel("Music volume").onChange(of: volume) { _, value in sound.setVolume(value) }
                    Image(systemName: "speaker.wave.3.fill")
                }
                if let problem = sound.problem { Text(problem).font(.footnote).foregroundStyle(Color.sun) }
                Text("Each scene has its own original score. Music is optional and stops when you leave Task Zen.")
                    .font(.footnote).foregroundStyle(.secondary)
            }.padding(22)
        }
        .navigationTitle("Scene & sound").navigationBarTitleDisplayMode(.inline)
        .onAppear { volume = library.settings.volume }
        .onDisappear { if volume != library.settings.volume { library.preference(\.volume, volume) } }
    }
    private func set(_ scene: Sanctuary) {
        let old = desk.scene
        library.change {
            if applyProject, let project = desk.project {
                $0.preferences.projects[project] = scene
            } else {
                $0.preferences.landscape = scene
                if let project = desk.project { $0.preferences.projects[project] = nil }
            }
        }
        desk.transition(from: old)
    }
}

struct ShortcutsView: View {
    var body: some View {
        List {
            Section("Start here") {
                Text("Tap a circle to complete or reopen a task. Tap its title to edit. In a split view, tap once to select and again to edit. Hold the row for details, pinning, focus and deletion.")
                Text("Tap the list title to open Portals. Pick a list, or choose Projects to travel to a different landscape. Swipe the landscape to change lists.")
                Text("In Terminal, tap the prompt to run a command. Connect a keyboard for single-key navigation.")
            }
            Section("Keyboard") {
                shortcut("↑ ↓   j k", "Select a task")
                shortcut("← →   h l", "Change lists")
                shortcut("1 … 9", "Jump to a dashboard view")
                shortcut("g / G", "First / last row")
                shortcut("Page ↑ ↓", "Move seven rows")
                shortcut("a / n", "Quick add / full editor")
                shortcut("Enter / e", "Edit")
                shortcut("i", "Details")
                shortcut("Space / x", "Complete or reopen")
                shortcut("p / d", "Pin / delete with confirmation")
                shortcut("u   ⌘Z", "Undo")
                shortcut("/   ⌘F", "Search")
                shortcut("s / r", "Change order / sync")
                shortcut("v / m", "Portals / switch mode")
                shortcut(":   ⌘K", "Command prompt")
                shortcut("⌘S / Ctrl+S", "Save in the editor")
                shortcut("Ctrl+N", "Focus the subtask field")
                shortcut("Esc / ? or F1", "Back / help")
                shortcut("q", "Return to Calm")
            }
            Section("Quick add") {
                Text("Read proofs #studio @print +Kai ~high due Friday est:25m [pin]").font(.system(.callout, design: .monospaced))
                Text("Use # for projects, @ for tags, + for people and ~ for priority. @home, @work, @phone, @computer, @office, @errands and @online are contexts. Use tag:home to force a tag.")
                Text("Add %daily, %weekdays, %weekly, %monthly or %yearly for a repeating task. Turn off field recognition to keep the entire title literal.")
            }
            Section("Commands") {
                ForEach(["add Take a walk #health due today", "quick Keep @work literal", "list -p studio --pinned",
                         "add Read --due Friday --dry-run", "show 12", "edit 12 Proof cover", "edit 12 --priority high --due none", "done 12", "reopen 12", "pin 12", "delete 12",
                         "search is:open (due:today OR is:overdue)", "today", "week", "completed", "undo", "sync", "calm"], id: \.self) {
                    Text($0).font(.system(.callout, design: .monospaced)).textSelection(.enabled)
                }
            }
            Section("Search examples") {
                ForEach(["tag:art NOT project:work", "estimate:<=20 is:active", "due:today..tomorrow",
                         "priority:critical,high", "context:phone", "text:*proof*", "has:note"], id: \.self) {
                    Text($0).font(.system(.callout, design: .monospaced)).textSelection(.enabled)
                }
            }
        }.navigationTitle("Guide & shortcuts").navigationBarTitleDisplayMode(.inline)
    }

    private func shortcut(_ keys: String, _ label: String) -> some View {
        LabeledContent(label) { Text(keys).monospaced().foregroundStyle(Color.jade) }
    }
}

private struct PrivacyView: View {
    var body: some View {
        List {
            Section("On this device") {
                Text("Tasks, settings, saved searches, time history, sync links and snapshots live inside the app. Task Zen has no login, analytics service or tracking SDK.")
                Text("Removing the app removes its local data. Copy projects to a private Drive folder before uninstalling.")
            }
            Section("Files") {
                Text("Only the folder you choose gets your project Markdown. It includes task metadata, project notes and opaque reminder match keys. Choose a private folder.")
                Text("Drive providers manage their own transfers and sharing. Disconnecting leaves existing files intact.")
            }
            Section("Alerts and purchases") {
                Text("iOS schedules local alerts. A notification can include the task title and due time. You can hide previews in Settings.")
                Text("Apple processes Plus purchases. Task Zen checks Apple’s signed purchase records on your device. Task content stays separate from your purchases.")
            }
            Section("Apple Reminders") {
                Text("You choose a list for each project. Task Zen can’t use read-only system access for two-way sync. Turn access off at any time in iOS Settings.")
                Text("Link one device per list, then let iCloud Drive carry the tasks to the others. Deletions across a list and a project require review.")
            }
        }.navigationTitle("Your data").navigationBarTitleDisplayMode(.inline)
    }
}
