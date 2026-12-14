import SwiftUI
import UniformTypeIdentifiers

struct SyncView: View {
    @EnvironmentObject private var library: Library
    @State private var choosing = false
    @State private var lists: [ReminderList]?
    @State private var listID = ""
    @State private var project = ""
    @State private var request = false
    @State private var confirm: Confirmation?

    private enum Confirmation: Identifiable {
        case drive, list(Route), overwrite, restore
        var id: String {
            switch self {
            case .drive: return "drive"
            case .list(let route): return "list-" + route.id
            case .overwrite: return "overwrite"
            case .restore: return "restore"
            }
        }
        var title: String {
            switch self {
            case .drive: return "Disconnect the Drive folder?"
            case .list(let route): return "Disconnect \(route.name)?"
            case .overwrite: return "Replace your saved local snapshot?"
            case .restore: return "Restore your snapshot and disconnect sync?"
            }
        }
    }

    private var available: [ReminderList] {
        (lists ?? []).filter { list in !library.vault.routes.contains { $0.id == list.id } }
    }

    var body: some View {
        Group {
            if library.isPreview {
                ContentUnavailableView("Preview workspace", systemImage: "lock.icloud",
                    description: Text("These sample tasks are temporary. Open a saved workspace on iPhone to connect iCloud Drive and Reminders."))
            } else if let review = library.review {
                ReviewChanges(review: review).id(review.id)
            } else {
                Form {
                    status
                    drive
                    reminders
                    localData
                }
                .navigationTitle("Sync & backup")
                .navigationBarTitleDisplayMode(.inline)
                .fileImporter(isPresented: $choosing, allowedContentTypes: [.folder]) { result in
                    switch result {
                    case let .success(url): Task { await library.connectFolder(url) }
                    case let .failure(error): library.error = error.localizedDescription
                    }
                }
                .alert(item: $confirm) { action in
                    Alert(title: Text(action.title), message: Text(message(action)),
                          primaryButton: .destructive(Text(button(action))) { perform(action) }, secondaryButton: .cancel())
                }
            }
        }
    }

    @ViewBuilder private var status: some View {
        if library.connected || library.syncProblem != nil || library.syncMessage != nil {
            Section {
                if let problem = library.syncProblem {
                    Label(problem, systemImage: "exclamationmark.triangle").foregroundStyle(Color.sun)
                }
                if library.connected {
                    Button { Task { await library.sync() } } label: {
                        HStack {
                            Label("Sync now", systemImage: "arrow.triangle.2.circlepath")
                            Spacer()
                            if library.working { ProgressView() }
                            else if library.syncProblem == nil {
                                Text(library.syncMessage ?? "Connected").font(.footnote).foregroundStyle(.secondary)
                            }
                        }
                    }.disabled(library.working)
                } else if let message = library.syncMessage { Text(message) }
            } footer: {
                if library.connected { Text("Checks for changes while Task Zen is active, after edits and when you come back.") }
            }
        }
    }

    private var drive: some View {
        Section {
            if let link = library.vault.drive {
                Label(link.folder, systemImage: "folder")
                if let last = link.lastSync {
                    LabeledContent("Last exchange") { Text(last, style: .relative) }
                }
                Button("Disconnect folder", role: .destructive) { confirm = .drive }
            } else {
                Button { choosing = true } label: {
                    Label("Choose a folder in Files", systemImage: "icloud")
                }.accessibilityIdentifier("choose-drive")
            }
        } header: { Text("iCloud Drive") } footer: {
            Text("Pick a private, empty folder in iCloud Drive or the folder just above the CLI’s projects directory. All projects sync as Markdown. In Files, use Keep Downloaded for offline work. Anyone with access to the folder can read the projects.")
        }.disabled(library.working)
    }

    @ViewBuilder private var reminders: some View {
        let projects = library.vault.unpairedProjects
        let selected = available.first { $0.id == listID }
        ForEach(library.vault.routes) { route in
            Section("Reminders · \(library.book.label(route.project))") {
                Label(route.name, systemImage: "checklist")
                LabeledContent("Linked tasks", value: String(route.links.count))
                if let last = route.lastSync { LabeledContent("Last exchange") { Text(last, style: .relative) } }
                Toggle("Sync both ways", isOn: Binding(get: { !route.paused }, set: { enabled in
                    library.change { state in
                        if let i = state.routes.firstIndex(where: { $0.id == route.id }) {
                            state.routes[i].paused = !enabled
                        }
                    }
                    if enabled { library.scheduleSync(delay: 0) }
                }))
                Button("Disconnect list", role: .destructive) { confirm = .list(route) }
            }.disabled(library.working)
        }
        Section {
            if lists == nil {
                Button { load() } label: {
                    HStack {
                        Label("Choose a Reminders list", systemImage: "list.bullet.circle")
                        if request { Spacer(); ProgressView() }
                    }
                }.accessibilityIdentifier("choose-reminders")
            } else if available.isEmpty || projects.isEmpty {
                Text(available.isEmpty ? "Create a writable list in Reminders first." : "Create another project from Portals first.")
                Button("Refresh lists", action: load)
            } else {
                Picker("Project", selection: $project) {
                    Text("Choose a project").tag("")
                    ForEach(projects, id: \.self) { key in Text(library.book.label(key)).tag(key) }
                }.accessibilityIdentifier("reminders-project")
                Picker("List", selection: $listID) {
                    Text("Choose a list").tag("")
                    ForEach(available) { list in Text("\(list.name) · \(list.account)").tag(list.id) }
                }.accessibilityIdentifier("reminders-list")
                Button("Preview two-way sync") {
                    guard let selected, projects.contains(project) else { return }
                    Task { [project] in
                        await library.connectList(selected, project: project)
                        listID = ""
                        lists = nil
                    }
                }.disabled(selected == nil || !projects.contains(project))
            }
        } header: { Text("Apple Reminders") } footer: {
            Text("iOS requires full access. Task Zen reads task details only from the lists you choose. Each list pairs with one project. Titles, notes, dates, times, supported alerts, priority and completion sync both ways. Use one phone as the bridge to a given list.")
        }.disabled(request || library.working)
    }

    private func load() {
        request = true
        Task {
            defer { request = false }
            do {
                // A Drive folder can contain many projects. Never volunteer the
                // first one (usually Inbox) for a two-way exchange.
                project = ""
                listID = ""
                lists = try await library.reminders.requestLists()
            } catch { library.error = error.localizedDescription }
        }
    }

    private var localData: some View {
        Section {
            NavigationLink { TaskFilesView() } label: {
                Label("Import & export", systemImage: "doc.badge.arrow.up")
            }
            Button {
                if library.canRestore { confirm = .overwrite }
                else { library.saveSnapshot() }
            } label: { Label("Save snapshot", systemImage: "externaldrive.badge.plus") }
            if library.canRestore {
                Button("Restore snapshot", role: .destructive) { confirm = .restore }
            }
            if let text = library.notice?.text { Text(text).font(.footnote).foregroundStyle(.secondary) }
        } header: { Text("On this device") } footer: {
            Text("Snapshots stay in the app. A restore keeps a safety copy and turns off sync. Use a Drive folder for a copy outside the app before uninstalling.")
        }.disabled(library.working)
    }

    private func message(_ action: Confirmation) -> String {
        switch action {
        case .restore: return "Your current workspace will be set aside on this device. Cloud files and Reminders stay unchanged."
        case .overwrite: return "Your current projects will replace the previous manual snapshot."
        default: return "Both copies stay where they are. Further changes will no longer sync."
        }
    }
    private func button(_ action: Confirmation) -> String {
        switch action {
        case .restore: return "Restore"
        case .overwrite: return "Replace"
        default: return "Disconnect"
        }
    }
    private func perform(_ action: Confirmation) {
        switch action {
        case .drive: library.disconnect(nil)
        case let .list(route): library.disconnect(route)
        case .restore: library.restore(previous: false)
        case .overwrite: library.saveSnapshot()
        }
    }
}

private struct ReviewChanges: View {
    @EnvironmentObject private var library: Library
    var review: SyncReview
    @State private var decisions: [Int: Keep] = [:]
    @State private var confirm = false

    private var deletionCount: Int {
        review.issues.filter {
            (decisions[$0.id] == .here && $0.here == nil) || (decisions[$0.id] == .there && $0.there == nil)
        }.count
    }
    private var complete: Bool { review.issues.allSatisfy { decisions[$0.id] != nil } }

    var body: some View {
        Form {
            Section {
                switch review.source {
                case .drive:
                    Text(review.title).font(.headline)
                    Text("All projects ↔ Drive folder")
                case .list(let route, _):
                    LabeledContent("Project", value: review.local.label(route.project))
                    LabeledContent("Reminders list", value: route.name)
                }
                LabeledContent("Incoming", value: String(review.received))
                LabeledContent("Outgoing", value: String(review.sent))
                if review.linked > 0 { LabeledContent("Identical pairs", value: String(review.linked)) }
                if !review.changes.isEmpty {
                    NavigationLink {
                        PlannedChanges(review: review)
                    } label: {
                        Label(review.changes.count == 1 ? "Review 1 task" : "Review \(review.changes.count) tasks",
                              systemImage: "list.bullet.rectangle")
                    }
                }
            } footer: {
                Text(review.isDrive ?
                     "This connects every project to the folder. New tasks, edits, completions and confirmed local deletions will be written to its Markdown files." :
                     "This connects one project to the entire list, including completed reminders. People sharing that list will see exported task details. New cancelled and archived tasks stay local.")
            }
            ForEach(review.issues) { conflict in
                Section("#\(String(conflict.id)) · \(conflict.fields.joined(separator: ", "))") {
                    if conflict.allowsRemote {
                        if conflict.here != nil && conflict.there != nil {
                            DisclosureGroup("Compare fields") {
                                Comparison(conflict: conflict, drive: review.isDrive)
                            }
                        }
                        option(conflict, .here, conflict.here, "This phone")
                        option(conflict, .there, conflict.there, review.isDrive ? "Drive" : "Reminders")
                    } else {
                        Text("The original reminder isn’t in this list. You can create a new copy here or cancel this review. The old list stays unchanged.")
                            .font(.footnote)
                        option(conflict, .here, conflict.here, "Keep task and create a new reminder")
                    }
                    if canKeepBoth(conflict) {
                        Button {
                            decisions[conflict.id] = .both
                        } label: {
                            Label("Keep both with separate IDs", systemImage: decisions[conflict.id] == .both ? "checkmark.circle.fill" : "circle")
                        }
                    }
                }
            }
            Section {
                Button {
                    if deletionCount > 0 || !review.issues.isEmpty { confirm = true }
                    else { Task { await library.confirm(decisions) } }
                } label: {
                    HStack {
                        Text(review.newConnection ? "Connect and sync" : "Apply choices")
                        if library.working { Spacer(); ProgressView() }
                    }
                }.disabled(!complete || library.working)
                Button("Cancel review", role: .cancel) { library.cancelReview() }.disabled(library.working)
            } footer: {
                if !review.issues.isEmpty {
                    Text("For each conflict, choose the complete task to keep. Other changed tasks sync independently of these choices.")
                }
            }
        }
        .navigationTitle("Review changes").navigationBarTitleDisplayMode(.inline)
        .confirmationDialog(confirmationTitle,
                            isPresented: $confirm, titleVisibility: .visible) {
            Button("Apply changes", role: .destructive) { Task { await library.confirm(decisions) } }
        } message: {
            Text("These changes affect both copies. You cannot undo a sync from task history.")
        }
    }

    private var confirmationTitle: String {
        switch deletionCount {
        case 0: return "Apply your sync choices?"
        case 1: return "Delete 1 linked item?"
        default: return "Delete \(deletionCount) linked items?"
        }
    }

    private func canKeepBoth(_ issue: Disagreement) -> Bool {
        guard case let .drive(_, files) = review.source else { return false }
        return issue.canDuplicate && review.local.children(of: issue.id).isEmpty && files.book.children(of: issue.id).isEmpty
    }

    private func option(_ conflict: Disagreement, _ choice: Keep, _ item: Item?, _ label: String) -> some View {
        Button {
            decisions[conflict.id] = choice
        } label: {
            HStack(alignment: .top, spacing: 14) {
                Image(systemName: decisions[conflict.id] == choice ? "checkmark.circle.fill" : "circle")
                VStack(alignment: .leading, spacing: 6) {
                    Text(label).font(.caption.weight(.semibold))
                    if let item {
                        Text(item.title).foregroundStyle(.primary)
                        Text("\(item.project) · \(item.priority.label) · \(item.status.label) · \(item.deadline() ?? "No date")")
                            .foregroundStyle(.secondary).font(.footnote)
                        if review.isDrive {
                            if !item.text("description").isEmpty { Text(item.text("description")).font(.footnote) }
                            if !item.notes.isEmpty { Text(item.notes.joined(separator: "\n")).font(.footnote) }
                        } else if let body = ReminderFields(item).body.nonempty {
                            Text(body).font(.footnote)
                        }
                    } else {
                        Text("Keep deletion and remove the other copy").foregroundStyle(Color.coral)
                    }
                }
            }
        }.buttonStyle(.plain).accessibilityAddTraits(decisions[conflict.id] == choice ? .isSelected : [])
    }
}

private struct Comparison: View {
    let conflict: Disagreement
    let drive: Bool

    var body: some View {
        let fields = conflict.differences(inDrive: drive)
        if fields.isEmpty {
            Text("Both versions show the same shared fields. Review their task identities before linking them.")
                .font(.footnote)
        }
        ForEach(fields) { field in
            VStack(alignment: .leading, spacing: 6) {
                Text(field.id).font(.headline)
                side("This phone", field.here)
                side(drive ? "Drive" : "Reminders", field.there)
            }
            .textSelection(.enabled)
        }
    }

    private func side(_ label: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label).font(.caption).foregroundStyle(.secondary)
            Text(value.nonempty ?? "Empty").font(.callout)
        }.accessibilityElement(children: .combine)
    }
}

private struct PlannedChanges: View {
    let review: SyncReview
    @State private var filter = ""

    var body: some View {
        let rows = review.changes.filter {
            filter.isEmpty || $0.task.searchable.localizedStandardContains(filter) ||
            $0.direction.localizedCaseInsensitiveContains(filter)
        }
        List {
            Section {
                ForEach(rows) { change in
                    let task = change.task
                    DisclosureGroup {
                        LabeledContent("Status", value: task.status.label)
                        LabeledContent("Priority", value: task.priority.label)
                        if let due = task.deadline() { LabeledContent("Due", value: due) }
                        if let lead = task.alertLead { LabeledContent("Reminder", value: lead.title) }
                        if review.isDrive {
                            if let markdown = try? Markdown.line(task) {
                                Text(markdown).font(.system(.footnote, design: .monospaced)).textSelection(.enabled)
                            }
                        } else if let note = ReminderFields(task).body.nonempty {
                            Text(note).textSelection(.enabled)
                        }
                    } label: {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(task.title).foregroundStyle(.primary)
                            Text("\(change.direction) · \(review.local.label(task.project)) · #\(String(task.id))")
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                }
            } header: {
                Text(review.title)
            } footer: {
                Text(review.isDrive
                     ? "Expand a task to see its Markdown. The folder also contains each project’s header and prose."
                     : "Expand a task to see the text and fields shared with this Reminders list. Linked pairs share future edits.")
            }
        }
        .navigationTitle("Planned changes")
        .navigationBarTitleDisplayMode(.inline)
        .searchable(text: $filter, prompt: "Task, project or action")
    }
}
