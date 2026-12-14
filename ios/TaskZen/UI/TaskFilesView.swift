import SwiftUI
import UniformTypeIdentifiers

struct TaskFilesView: View {
    enum Page: String, CaseIterable { case save = "Export", load = "Import" }
    @State private var page: Page
    @State private var pending: ImportSource?

    init(page: Page = .save) { _page = State(initialValue: page) }

    var body: some View {
        Form {
            Section {
                Picker("Task files", selection: $page) {
                    ForEach(Page.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                }.pickerStyle(.segmented)
            }.listRowBackground(Color.clear).listRowInsets(EdgeInsets())
            switch page {
            case .save: ExportTasks()
            case .load: ImportTasks(pending: $pending)
            }
        }
        .navigationTitle("Import & export")
        .navigationBarTitleDisplayMode(.inline)
        .navigationDestination(item: $pending) { source in ImportReview(source: source) }
    }
}

private struct ExportTasks: View {
    private enum Scope: Hashable { case visible, project(String), all }
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @State private var scope = Scope.visible
    @State private var format = TaskFileFormat.csv
    @State private var document: TaskDocument?
    @State private var saving = false
    @State private var busy = false
    @State private var saved: String?

    private var tasks: [Item] {
        switch scope {
        case .visible: return desk.agenda.rows
        case .all: return Order.id.sorted(Array(library.book.items.values))
        case .project(let key): return Order.id.sorted(library.book.items.values.filter { $0.project == key })
        }
    }

    var body: some View {
        let rows = tasks
        Section {
            Picker("Tasks", selection: $scope) {
                Text("Current view · \(desk.lens.title)").tag(Scope.visible)
                Text("Entire workspace").tag(Scope.all)
                Section("Full project") {
                    ForEach(library.book.projectNames, id: \.self) { name in
                        Text(library.book.label(name)).tag(Scope.project(name))
                    }
                }
            }.accessibilityIdentifier("export-scope")
            Picker("Format", selection: $format) {
                ForEach(TaskFileFormat.allCases) { Text($0.title).tag($0) }
            }.accessibilityIdentifier("export-format")
            Text(format.detail).font(.footnote).foregroundStyle(.secondary)
        } footer: {
            Text(scope == .visible
                 ? "Includes the tasks that match your current list and filters."
                 : "Includes all statuses, even completed and archived tasks.")
        }
        .disabled(busy)
        Section {
            LabeledContent("Tasks to export", value: String(rows.count))
            if !library.isPreview {
                Button { prepare(rows) } label: {
                    Label("Save to Files", systemImage: "square.and.arrow.up")
                }.disabled(rows.isEmpty || busy).accessibilityIdentifier("export-tasks")
                if busy { ProgressView("Preparing file…") }
                if let saved {
                    Label("Saved \(saved)", systemImage: "checkmark.circle").foregroundStyle(Color.jade)
                }
            } else {
                Label("Sample data stays in this preview.", systemImage: "lock")
            }
        } footer: {
            Text("Anyone with the file can read these tasks. Keep exports outside your synced projects folder. Accounts, settings and sync links stay on this device.")
        }
        .fileExporter(isPresented: $saving, document: document, contentType: format.contentType,
                      defaultFilename: "Task Zen \(Day.key()).\(format.rawValue)") { result in
            document = nil
            switch result {
            case .success(let url): saved = url.lastPathComponent
            case .failure(let error): if !error.isFileCancellation { library.error = error.localizedDescription }
            }
        }
        .onChange(of: scope) { _, _ in saved = nil }
        .onChange(of: format) { _, _ in saved = nil }
    }

    private func prepare(_ rows: [Item]) {
        saved = nil
        busy = true
        let choice = format
        Task {
            defer { busy = false }
            do {
                let data = try await Task.detached(priority: .userInitiated) {
                    try TaskTransfer.encode(rows, as: choice)
                }.value
                document = TaskDocument(data)
                saving = true
            } catch { library.error = error.localizedDescription }
        }
    }
}

private extension Error {
    var isFileCancellation: Bool {
        let failure = self as NSError
        return failure.domain == NSCocoaErrorDomain && failure.code == NSUserCancelledError
    }
}

private struct ImportSource: Identifiable, Hashable {
    let id = UUID()
    let title: String
    let format: TaskFileFormat
    let tasks: [Item]

    static func == (lhs: Self, rhs: Self) -> Bool { lhs.id == rhs.id }
    func hash(into hasher: inout Hasher) { hasher.combine(id) }
}

private struct ImportTasks: View {
    @EnvironmentObject private var library: Library
    @State private var picking = false
    @State private var busy = false
    @State private var pasted = ""
    @Binding var pending: ImportSource?

    var body: some View {
        Section {
            if library.isPreview {
                Button {
                    load("Example.csv", text: "text,project,due_date\nWalk by the lake,weekend,\nBook a cabin,weekend,\(Day.key())")
                } label: { Label("Try a sample file", systemImage: "doc.text") }
                    .accessibilityIdentifier("import-example")
            } else {
                Button { picking = true } label: {
                    Label("Choose a file", systemImage: "folder")
                }.accessibilityIdentifier("import-file")
            }
            if busy { ProgressView("Reading tasks…") }
        } footer: {
            Text("Choose CSV, JSON, Markdown, plain text or iCalendar tasks (.ics). Review changes before saving. File imports add tasks and never replace existing ones.")
        }
        .disabled(busy)
        .fileImporter(isPresented: $picking, allowedContentTypes: TaskDocument.readableContentTypes) { result in
            switch result {
            case .success(let file): load(file.lastPathComponent, file: file)
            case .failure(let error): if !error.isFileCancellation { library.error = error.localizedDescription }
            }
        }
        Section {
            TextField("One task per line", text: $pasted, axis: .vertical)
                .lineLimit(3...9).accessibilityIdentifier("import-text")
            Button("Review list") { load("Pasted list.txt", text: pasted) }
                .disabled(pasted.trimmed.isEmpty || busy)
                .accessibilityIdentifier("review-paste")
        } header: { Text("Paste a list") } footer: {
            Text("Use [x] for completed tasks. Dates and tags stay in the text. For natural language, choose Add multiple tasks instead.")
        }
    }

    private func load(_ name: String, file: URL? = nil, text: String = "") {
        busy = true
        Task {
            defer { busy = false }
            do {
                let rows = try await Task.detached(priority: .userInitiated) {
                    let data = try file.map(TaskDocument.readFile) ?? Data(text.utf8)
                    return try TaskTransfer.read(data, filename: name)
                }.value
                pending = try ImportSource(title: name, format: TaskFileFormat(filename: name), tasks: rows)
            } catch { library.error = error.localizedDescription }
        }
    }
}

private struct ImportReview: View {
    private enum Target: Hashable { case file, existing(String), new }
    private struct Request: Equatable {
        let revision: Int
        let options: TaskImport.Options
    }
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk
    @State private var target = Target.file
    @State private var newName = ""
    @State private var skip = true
    @State private var flatten = false
    @State private var review: TaskImport?
    @State private var reviewed: Request?
    @State private var problem: String?
    @State private var confirm = false
    @State private var importing = false
    let source: ImportSource

    private var request: Request {
        let project: String?
        switch target {
        case .file: project = nil
        case .new: project = newName.trimmed
        case .existing(let name): project = name
        }
        return Request(revision: library.revision, options: TaskImport.Options(
            project: project, skipDuplicates: skip, flatten: flatten
        ))
    }

    var body: some View {
        let next = request
        Form {
            Section {
                LabeledContent("File", value: source.title)
                Picker("Destination", selection: $target) {
                    Text("Projects in file").tag(Target.file)
                    Text("New project…").tag(Target.new)
                    ForEach(library.book.projectNames, id: \.self) { name in
                        Text(library.book.label(name)).tag(Target.existing(name))
                    }
                }
                if target == .new {
                    TextField("Project name", text: $newName).textInputAutocapitalization(.never)
                }
                Toggle("Skip likely duplicates", isOn: $skip)
                if source.tasks.contains(where: { $0.parent != nil }) {
                    Toggle("Import subtasks as separate tasks", isOn: $flatten)
                }
            } footer: {
                Text("A matching title, project, due date, time and parent counts as a likely duplicate. Tasks without a project go to Inbox.")
            }
            if let problem {
                Section { Label(problem, systemImage: "exclamationmark.triangle").foregroundStyle(Color.sun) }
            } else if let review, reviewed == next {
                summary(review, next: next)
                Section("Tasks to add") {
                    ForEach(review.rows) { row in
                        VStack(alignment: .leading, spacing: 4) {
                            Label(row.title, systemImage: row.status.symbol)
                            Text([library.book.label(row.project), row.status.label, row.deadline(),
                                  row.alertLead?.title].compactMap { $0 }.joined(separator: " · "))
                                .font(.footnote).foregroundStyle(.secondary)
                        }.accessibilityElement(children: .combine)
                    }
                }
            } else {
                ProgressView("Checking the file…")
            }
        }
        .navigationTitle("Review import").navigationBarTitleDisplayMode(.inline)
        .disabled(importing)
        .interactiveDismissDisabled(importing)
        .navigationBarBackButtonHidden(importing)
        .overlay {
            if importing {
                ProgressView("Adding tasks…").padding(24)
                    .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 20))
            }
        }
        .task(id: next) {
            guard !importing else { return }
            confirm = false
            problem = nil
            review = nil
            let book = library.book
            do {
                if target == .new {
                    guard !newName.trimmed.isEmpty else { throw ZenError("Enter a new project name.") }
                    guard !book.pages.keys.contains(where: { $0.caseInsensitiveCompare(newName.trimmed) == .orderedSame })
                    else { throw ZenError("This project exists. Select it in Destination or choose another name.") }
                    try await Task.sleep(for: .milliseconds(160))
                }
                let rows = source.tasks
                let candidate = try await Task.detached(priority: .userInitiated) {
                    try TaskImport(rows, in: book, revision: next.revision, options: next.options)
                }.value
                try Task.checkCancellation()
                reviewed = next
                review = candidate
            } catch is CancellationError { return }
            catch { if !Task.isCancelled { problem = error.localizedDescription } }
        }
    }

    @ViewBuilder private func summary(_ plan: TaskImport, next: Request) -> some View {
        Section {
            LabeledContent("New tasks", value: String(plan.rows.count))
            if !plan.projects.isEmpty {
                LabeledContent("Projects", value: plan.projects.map(library.book.label).joined(separator: ", "))
            }
            if plan.duplicates > 0 {
                LabeledContent(skip ? "Duplicates skipped" : "Possible duplicates", value: String(plan.duplicates))
            }
            if plan.detached > 0 {
                Label("\(plan.detached) links refer to tasks outside the import and will be left out.",
                      systemImage: "link.badge.plus").foregroundStyle(Color.sun)
            }
            if plan.requiresPlus && !library.hasPlus {
                Text("Adding subtasks requires Plus. You can import these as separate tasks for free.")
            }
            if source.format == .calendar {
                Text("Each VTODO becomes one task. Calendar events, repeat rules and unsupported alarms stay in the file.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            if !plan.rows.isEmpty {
                Button("Import \(plan.rows.count) \(plan.rows.count == 1 ? "task" : "tasks")") { confirm = true }
                    .disabled(library.working || library.review != nil || (plan.requiresPlus && !library.hasPlus))
                    .accessibilityIdentifier("confirm-import")
                    .confirmationDialog("Add these tasks?", isPresented: $confirm, titleVisibility: .visible) {
                        Button("Add tasks") { apply(plan, next: next) }
                        Button("Cancel", role: .cancel) {}
                    } message: { Text(impact(plan)) }
                if library.review != nil { Text("Finish the sync review in Sync & backup first.") }
            } else { Text("No new tasks. Everything in this file looks familiar.") }
        } footer: { Text(impact(plan)) }
    }

    private func impact(_ plan: TaskImport) -> String {
        var notes = ["Existing tasks stay unchanged. You can undo this import in one step."]
        if library.vault.drive != nil { notes.append("These tasks will sync to iCloud Drive.") }
        let lists = library.vault.routes.filter { !$0.paused && plan.projects.contains($0.project) }.map(\.name)
        if !lists.isEmpty { notes.append("Reminders will also receive tasks in \(lists.joined(separator: ", ")).") }
        if plan.rows.contains(where: { $0.open && $0.alertLead != nil }) { notes.append("Imported alerts may notify you.") }
        return notes.joined(separator: " ")
    }

    private func apply(_ plan: TaskImport, next: Request) {
        guard request == next, reviewed == next, !library.working, library.review == nil else {
            library.error = "The workspace changed. Review the preview again."
            return
        }
        let panel = desk.panel?.id
        importing = true
        Task {
            defer { importing = false }
            guard await library.importTasks(plan), desk.panel?.id == panel else { return }
            if let first = plan.rows.first { desk.revealItem(first.id) }
            desk.panel = nil
        }
    }
}
