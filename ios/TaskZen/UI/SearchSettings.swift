import AppIntents
import SwiftUI

struct SearchSettings: View {
    @ObservedObject var index: TaskIndex
    @EnvironmentObject private var library: Library

    var body: some View {
        Form {
            Section {
                Toggle("Show open tasks in Spotlight", isOn: Binding(
                    get: { library.settings.spotlight == true },
                    set: { library.preference(\.spotlight, $0) }
                )).disabled(!index.available).accessibilityIdentifier("spotlight-tasks")
                if !index.available {
                    Text("Preview tasks stay out of device search.")
                } else if index.working {
                    ProgressView("Updating Spotlight…")
                } else if let problem = index.problem {
                    Text(problem).foregroundStyle(Color.sun)
                    Button("Retry") { index.refresh(library.vault, rebuild: true) }
                } else if library.settings.spotlight == true {
                    LabeledContent("Open tasks sent to Spotlight", value: String(index.count))
                    Button("Rebuild search index") { index.refresh(library.vault, rebuild: true) }
                }
            } header: { Text("Spotlight") } footer: {
                Text("Allow search by title or project on this device. Notes stay private. Completing, cancelling or archiving a task removes it from search. Turning this off removes Task Zen’s task results.")
            }
            Section("Try saying") {
                Label("Add a task in Task Zen", systemImage: "plus.circle")
                Label("Show today in Task Zen", systemImage: "sun.max")
                Label("Open a project in Task Zen", systemImage: "folder")
                Label("Find tasks in Task Zen", systemImage: "magnifyingglass")
                Label("Open a task in Task Zen", systemImage: "doc.text")
                Label("Complete a task in Task Zen", systemImage: "checkmark.circle")
                Label("Start focus in Task Zen", systemImage: "timer")
            }
            Section {
                Text("After asking Siri to add a task, try “Pay bills tomorrow at 4 pm”. Use #studio in typed shortcuts or choose a project in Shortcuts. New tasks go to Inbox by default.")
                Text("Actions open Task Zen and require an unlocked device. You can use them with task indexing off.")
                ShortcutsLink()
            } header: { Text("Siri & Shortcuts") }
        }.navigationTitle("Siri & Search").navigationBarTitleDisplayMode(.inline)
    }
}
