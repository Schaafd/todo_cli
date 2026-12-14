import SwiftUI

extension Library {
    func binding<T>(_ path: WritableKeyPath<Preferences, T>) -> Binding<T> {
        Binding(get: { self.settings[keyPath: path] }, set: { self.preference(path, $0) })
    }
}

struct KeepTodayToggle: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk

    var body: some View {
        Toggle("Keep completed in Today", isOn: Binding(
            get: { library.settings.keepCompletedToday == true },
            set: {
                library.preference(\.keepCompletedToday, $0)
                desk.clearFinishes()
                desk.reconcileSelection()
            }
        )).accessibilityIdentifier("keep-completed-today")
    }
}

struct SettingsView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceMotion) private var reduced

    var body: some View {
        Form {
            Section {
                Picker("Mode", selection: Binding(get: { library.settings.mode }, set: {
                    if $0 != library.settings.mode { desk.toggleMode() }
                })) {
                    ForEach(Mode.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                }.pickerStyle(.segmented)
                NavigationLink { SoundView() } label: { Label("Scene & sound", systemImage: "photo") }
                SoundscapeLink()
                PortalPicker()
                NavigationLink { SyncView() } label: {
                    HStack {
                        Label("Sync & backup", systemImage: "icloud")
                        Spacer()
                        if library.review != nil || library.syncProblem != nil {
                            Image(systemName: "exclamationmark.circle.fill").foregroundStyle(Color.sun)
                        }
                    }
                }.accessibilityIdentifier("sync-settings")
                NavigationLink { TaskFilesView() } label: {
                    Label("Import & export", systemImage: "arrow.up.arrow.down")
                }
                NavigationLink { Insights() } label: { Label("Activity", systemImage: "chart.bar") }
            }
            Section {
                AccountLink(account: desk.account)
                NavigationLink { SearchSettings(index: library.searchIndex) } label: {
                    Label("Siri & Search", systemImage: "magnifyingglass")
                }.accessibilityIdentifier("siri-settings")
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
                KeepTodayToggle()
                Text("Finished tasks stay crossed out for a moment. Turn this on to see everything you finish today until midnight. Completed keeps the full history.")
                    .font(.footnote).foregroundStyle(.secondary)
                Toggle("Completion chime", isOn: library.binding(\.chime))
                Toggle("Haptic feedback", isOn: library.binding(\.haptics))
                Toggle("Ripple", isOn: library.binding(\.ripples)).disabled(reduced)
                ChimeSettings()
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

struct ShortcutsView: View {
    var body: some View {
        List {
            Section("Start here") {
                Text("Tap a circle to complete or reopen a task. Tap its title to edit. In a split view, tap once to select and again to edit. Hold the row for details, pinning, focus and deletion.")
                Text("Tap the list title to open Portals. Pick a list, or choose Projects to travel to a different landscape. Swipe the landscape to change lists.")
                Text("In Terminal, tap the prompt to run a command. Connect a keyboard for single-key navigation.")
            }
            Section("Sound and shortcuts") {
                Text("Tap the music note to play or pause. Hold it and choose Soundscapes to blend music and nature. In Focus or Soundscapes, choose My songs to save songs from Music or links from Spotify and Apple Music.")
                Text("Open Settings → Siri & Search to try voice commands or let Spotlight find open tasks. You can use Siri even when indexing is off.")
                Text("For a personal Home list, choose Settings → Account and sign in with Apple. Sync and purchases work without a profile.")
            }
            Section("Keyboard") {
                shortcut("↑ ↓   j k", "Select a task")
                shortcut("← →   h l", "Change lists")
                shortcut("1 … 9", "Jump to a dashboard view")
                shortcut("g / G", "First / last row")
                shortcut("Page ↑ ↓", "Move seven rows")
                shortcut("a / n", "Quick add / full editor")
                shortcut("Shift+A", "Add multiple tasks")
                shortcut("b", "Switch list and board")
                shortcut("Shift+↑ ↓", "Reorder in Manual or Board")
                shortcut("Shift+← →", "Move card between columns")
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
                Text("Try “Pay all my bills tomorrow at 4 pm” for an alert at four. Add “30 minutes before” to get the alert at 3:30 instead.")
                Text("Choose Multiple for a pasted list or separate tasks with “then”. In Subtasks, try “Plan dinner: invite Sam, choose a menu, buy groceries”. Edit each suggestion before you save. One Undo reverses the batch.")
                Text("Use # for projects, @ for tags, + for people and ~ for priority. @home, @work, @phone, @computer, @office, @errands and @online are contexts. Use tag:home to force a tag.")
                Text("Add %daily, %weekdays, %weekly, %monthly or %yearly for a repeating task. Turn off field recognition to keep the entire title literal.")
            }
            Section("Moving tasks") {
                Text("Choose Sort by → Manual to drag the handle on any list. Drop above or below the center of a task, or tap the handle to move it up or down.")
                Text("With Plus, tap the board icon. Hold a card’s title until it lifts. Drag to a status at the top, or to the top or bottom half of a card. The line shows where it will go.")
                Text("Tap a card’s menu for the same moves. Completed cards stay on date and project boards. Status filters still apply.")
            }
            Section("Commands") {
                ForEach(["add Take a walk #health due today", "batch Buy bread then call Kai", "steps Weekend: pack, book a train", "quick Keep @work literal", "list -p studio --pinned",
                         "add Read --due Friday --dry-run", "show 12", "edit 12 --at 16:00 --remind 30m", "edit 12 Proof cover", "edit 12 --priority high --due none", "done 12", "reopen 12", "pin 12", "delete 12",
                         "search is:open (due:today OR is:overdue)", "today", "week", "completed", "board", "undo",
                         "sync", "import", "export", "focus", "scene", "sound", "siri", "spotlight", "account", "plus", "calm"], id: \.self) {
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
                Text("Tasks, settings, searches, focus history, sync links and snapshots live inside the app. Task Zen has no analytics or tracking SDK.")
                Text("Copy projects to a private Drive folder before uninstalling. Delete your optional profile first if you want to remove it from this device’s Keychain.")
            }
            Section("Sign in with Apple") {
                Text("Apple verifies your sign-in. Task Zen requests no name or email. This device’s Keychain holds an Apple identifier and your optional profile with a display name and favorite list.")
                Text("Sign out to forget the identifier and keep a one-way match for your profile. Delete the profile in Settings → Account to remove both. The workspace stays on this device for anyone who can open Task Zen.")
            }
            Section("Siri and Spotlight") {
                Text("Siri and Shortcuts can use the tasks you select. A shortcut can pass its results to other actions.")
                Text("Spotlight is optional. It indexes open titles, project names and matching identifiers on this device. Turn it off in Siri & Search to remove those results.")
            }
            Section("Soundscapes") {
                Text("Built-in recordings play offline. The Lock Screen can show the recording title and artist. Task titles stay private.")
                Text("My songs saves selected titles, artists and song identifiers on this device. Choosing or playing Music library songs requires permission. Cloud songs can stream through Apple. Links open in Apple Music, Spotify or your browser only when tapped.")
            }
            Section("Files") {
                Text("Only the folder you choose gets your project Markdown. It includes task metadata, project notes and opaque reminder match keys. Choose a private folder.")
                Text("Drive providers manage their own transfers and sharing. Disconnecting leaves existing files intact.")
                Text("Import reads one file at a time. Exports contain readable task data, including notes when the format supports them. Keep exports outside your synced projects folder.")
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
