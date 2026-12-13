import SwiftUI

struct QuickEntry: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var input = ""
    @Environment(\.dynamicTypeSize) private var type
    @State private var literal = false
    @State private var submitted = false
    @FocusState private var focused: Bool

    private var preview: Result<Item, Error> { Result { try desk.draft(input, literal: literal) } }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                TextField("What’s on your mind?", text: $input)
                    .font(desk.terminal ? .system(.title3, design: .monospaced) : .title3)
                    .focused($focused).submitLabel(.done).onSubmit { submit() }
                    .autocorrectionDisabled().accessibilityIdentifier("capture")
                    .padding(.horizontal, 16).frame(minHeight: 57)
                    .background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 18))
                if !literal {
                    ScrollView(.horizontal) {
                        HStack {
                            token("Today", "due today")
                            token("Tomorrow", "due tomorrow")
                            token("Pin", "[pin]")
                            token("High", "~high")
                            token("15 min", "est:15m")
                            ForEach(library.book.projectNames.filter { !$0.contains(" ") }.prefix(10), id: \.self) {
                                token("#" + $0, "#" + $0)
                            }
                        }
                    }.scrollIndicators(.hidden)
                }
                if input.trimmed.isEmpty {
                    Text(literal ? "Keep the words exactly as typed." : "Try “Buy seeds #garden due Friday ~high @errands”")
                        .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                } else {
                    switch preview {
                    case let .success(task):
                        VStack(alignment: .leading, spacing: 8) {
                            Text(task.title).font(.headline)
                            Text(details(task)).font(.subheadline).foregroundStyle(desk.scene.highlight)
                        }.frame(maxWidth: .infinity, alignment: .leading).accessibilityElement(children: .combine)
                    case let .failure(error):
                        Text(error.localizedDescription).foregroundStyle(Color.sun).font(.callout)
                    }
                }
                Divider()
                let layout = type.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
                layout {
                    Button("Full editor") {
                        if input.trimmed.isEmpty { desk.replacePanel(with: .editor(nil, nil)) }
                        else if let task = try? preview.get() { desk.replacePanel(with: .editor(nil, task)) }
                        else { library.error = "Check the preview, or switch off recognition to use the literal title." }
                    }.frame(minHeight: 44)
                    if !type.isAccessibilitySize { Spacer() }
                    Toggle("Recognize fields", isOn: Binding(get: { !literal }, set: { literal = !$0 }))
                        .font(.footnote).fixedSize(horizontal: !type.isAccessibilitySize, vertical: true)
                }
            }.padding(20)
        }
        .scrollDismissesKeyboard(.interactively)
        .interactiveDismissDisabled(!input.trimmed.isEmpty)
        .navigationTitle("Add task").navigationBarTitleDisplayMode(.inline)
        .onAppear { focused = true }
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Add", action: submit).disabled((try? preview.get()) == nil)
                    .keyboardShortcut(.defaultAction).accessibilityIdentifier("save-quick")
            }
        }
    }

    private func token(_ title: String, _ value: String) -> some View {
        Button(title) {
            if value.hasPrefix("due ") {
                input = input.replacingOccurrences(of: #"(?i)\bdue (today|tomorrow)\b"#, with: "", options: .regularExpression)
            } else if value.hasPrefix("#") {
                input = input.replacingOccurrences(of: #"(?<!\S)#[^\s]+"#, with: "", options: .regularExpression)
            }
            input = (input.trimmed + " " + value).trimmed + " "
            focused = true
        }
        .font(.subheadline).buttonStyle(.bordered).buttonBorderShape(.capsule).frame(minHeight: 44)
    }

    private func details(_ item: Item) -> String {
        var parts = [library.book.label(item.project)]
        if let due = item.deadline() { parts.append(due) }
        if let lead = item.alertLead { parts.append("Reminder · " + lead.title) }
        if item.pinned { parts.append("Pinned") }
        if item.priority != .medium { parts.append(item.priority.label) }
        if let minutes = item.estimate { parts.append("\(minutes) min") }
        if !item.recurrence.isEmpty { parts.append(item.recurrence) }
        parts += (item.strings("tags") + item.strings("context")).map { "@\($0)" }
        parts += item.strings("assignees").map { "+\($0)" }
        return parts.joined(separator: " · ")
    }
    private func submit() {
        guard !submitted, let value = try? preview.get() else { return }
        if desk.add(value) { submitted = true; dismiss() }
    }
}

struct FindPanel: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var expression: String
    @State private var global = false
    @State private var saveName = ""
    @State private var saving = false
    @State private var search = AgendaSearch()
    @State private var preview: AgendaResult?
    @State private var submitted: AgendaRequest?
    @FocusState private var focused: Bool

    init(expression: String) { _expression = State(initialValue: expression) }

    private var request: AgendaRequest { desk.searchRequest(expression, global: global) }

    private func ready(for request: AgendaRequest) -> AgendaResult? {
        preview?.request == request ? preview : desk.cached(request)
    }

    var body: some View {
        let target = request
        let matches = ready(for: target)?.agenda
        VStack(spacing: 8) {
            HStack {
                Image(systemName: "magnifyingglass").foregroundStyle(.secondary)
                TextField("Title, note, @tag, is:open…", text: $expression)
                    .textInputAutocapitalization(.never).autocorrectionDisabled().focused($focused)
                    .onSubmit { submit() }
                    .accessibilityIdentifier("search-input")
                if !expression.isEmpty { Button { expression = "" } label: { Image(systemName: "xmark.circle.fill") }
                        .accessibilityLabel("Clear search").frame(width: 44, height: 44) }
            }.frame(minHeight: 48).padding(.horizontal, 13)
                .background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 16)).padding(.horizontal)
            Picker("Search in", selection: $global) {
                Text("This view").tag(false)
                Text("All projects").tag(true)
            }.pickerStyle(.segmented).padding(.horizontal)
            List {
                if let problem = matches?.problem {
                    Text(problem).foregroundStyle(Color.sun)
                }
                if !library.vault.queries.isEmpty && expression.isEmpty {
                    Section("Saved searches") {
                        ForEach(library.vault.queries.keys.sorted(), id: \.self) { key in
                            Button(key) {
                                expression = library.vault.queries[key] ?? ""
                                global = true
                            }
                        }
                    }
                }
                Section {
                    if let matches, matches.rows.isEmpty && matches.problem == nil {
                        Text("No matches").foregroundStyle(.secondary)
                    }
                    ForEach(matches?.rows ?? []) { item in
                        Button { submit(selection: item.id) } label: {
                            VStack(alignment: .leading, spacing: 6) {
                                Text(item.title).foregroundStyle(.primary)
                                Text("#\(String(item.id)) · \(library.book.label(item.project)) · \(item.status.label)")
                                    .font(.footnote).foregroundStyle(.secondary)
                            }
                        }
                    }
                } header: {
                    HStack {
                        if let matches {
                            Text(matches.rows.count == 1 ? "1 match" : "\(matches.rows.count) matches")
                            Spacer()
                            if !expression.trimmed.isEmpty && matches.problem == nil {
                                Button("Save search") { saving = true }
                            }
                        } else {
                            ProgressView("Searching…").controlSize(.small)
                        }
                    }
                }
            }.listStyle(.plain).scrollDismissesKeyboard(.interactively)
        }
        .onAppear { focused = true }
        .task(id: target) {
            if submitted != target { submitted = nil }
            guard ready(for: target) == nil,
                  let result = try? await search.results(for: target, in: library.book),
                  !Task.isCancelled, request == target else { return }
            preview = result
            if submitted == target {
                submitted = nil
                submit()
            }
        }
        .navigationTitle("Search").navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { submitted = nil; dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Apply") { submit() }.disabled(matches?.problem != nil)
                    .accessibilityIdentifier("apply-search")
            }
        }
        .alert("Save across all projects", isPresented: $saving) {
            TextField("Search name", text: $saveName)
            Button("Save") { library.change { $0.queries[saveName.trimmed] = expression } }
                .disabled(saveName.trimmed.isEmpty || library.vault.queries[saveName.trimmed] != nil)
            Button("Cancel", role: .cancel) {}
        } message: { Text("Choose a new name. Find it again under Portals → Lists.") }
    }

    private func submit(selection: Int? = nil) {
        // Return may arrive on the same keystroke as the last character.
        // Only finish that submission if those exact results are still current.
        let target = request
        guard let result = ready(for: target) else {
            if selection == nil { submitted = target }
            return
        }
        guard desk.applySearch(result, text: expression, global: global) else { return }
        if let selection { desk.revealItem(selection) }
        dismiss()
    }
}

struct CommandPrompt: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var text = ""
    @State private var problem: String?
    @FocusState private var focus: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack(spacing: 9) {
                    Text("zen ❯").foregroundStyle(Color.jade).bold()
                    TextField("command", text: $text)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().focused($focus)
                        .submitLabel(.go).onSubmit(execute).accessibilityIdentifier("command-input")
                        .onChange(of: text) { _, _ in problem = nil }
                }.padding(.horizontal).frame(minHeight: 53).background(Color.console, in: RoundedRectangle(cornerRadius: 12))
                if let problem { Text(problem).foregroundStyle(Color.coral) }
                Text("Tap to edit, then run.").foregroundStyle(Color.dim).font(.footnote)
                ForEach(examples, id: \.self) { command in
                    Button { text = command; focus = true; problem = nil } label: {
                        HStack {
                            Text(command).multilineTextAlignment(.leading)
                            Spacer()
                            Image(systemName: "arrow.up.left")
                        }.frame(minHeight: 39).contentShape(Rectangle())
                    }.tint(Color.sky)
                }
            }.padding()
        }
        .font(.system(.callout, design: .monospaced))
        .navigationTitle("Command").navigationBarTitleDisplayMode(.inline)
        .onAppear { focus = true }
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Run", action: execute).disabled(text.trimmed.isEmpty).accessibilityIdentifier("run-command")
            }
        }
    }

    private var examples: [String] {
        var options = ["add Plan a walk #weekend due Friday", "today", "search is:open (is:overdue OR due:today)"]
        if let id = desk.selection { options.insert(contentsOf: ["done \(id)", "edit \(id)", "pin \(id)"], at: 1) }
        return options + ["list --pinned", "quick Take five --due tomorrow --dry-run", "projects", "undo", "sync", "help"]
    }

    private func execute() {
        do {
            let command = try ConsoleCommand.parse(text)
            switch command {
            case .create(let title, let literal, let fields):
                let item = try desk.draft(title, literal: literal, fields: fields)
                if fields.preview { desk.replacePanel(with: .editor(nil, item)); return }
                if desk.add(item) { dismiss() }
            case .lens(let lens, let project, let filter, let order):
                if let project, library.book.pages[project] == nil {
                    throw ZenError("Unknown project. Use projects to create one.")
                }
                _ = try Query.compile(filter)
                if let order { library.preference(\.order, order) }
                desk.choose(lens, project: project, filter: filter)
                dismiss()
            case .search(let query):
                if query.isEmpty { desk.replacePanel(with: .search); return }
                let name = String(query.dropFirst())
                let filter = query.hasPrefix("@") ? library.vault.queries[name] ?? query : query
                _ = try Query.compile(filter)
                desk.choose(.everything, filter: filter)
                dismiss()
            case .update(let id, let fields):
                let item = try fields.applying(to: library.book.item(id), editing: true)
                if library.edit("Edited #\(id)", { try $0.save(item) }) {
                    desk.revealItem(id)
                    dismiss()
                }
            case .action(let name, let value, let scope):
                guard let id = value ?? desk.selection else { throw ZenError("Select a task or give its number.") }
                let task = try library.book.item(id)
                if let scope, task.project != scope { throw ZenError("No task #\(id) in \(scope).") }
                switch name {
                case "show": desk.replacePanel(with: .details(id)); return
                case "edit": desk.replacePanel(with: .editor(task, nil)); return
                case "delete": desk.deletion = task
                case "pin": desk.pin(task)
                case "archive":
                    library.edit("Archived") { book in
                        var row = task
                        row.archived = true
                        try book.save(row)
                    }
                case "done", "reopen":
                    if task.done == (name == "done") { throw ZenError("Task #\(id) is already \(task.status.label.lowercased()).") }
                    desk.toggle(task)
                default: throw ZenError("Unknown action.")
                }
                dismiss()
            case .global(let name):
                switch name {
                case "undo": library.undo()
                case "calm": library.preference(\.mode, .calm)
                case "sort": desk.cycleSort()
                case "projects": desk.showProjects = true; desk.portal = true
                case "focus": desk.replacePanel(with: .focus); return
                case "sound": desk.replacePanel(with: .sound); return
                case "settings": desk.replacePanel(with: .settings); return
                case "info": desk.replacePanel(with: .insights); return
                case "sync": desk.replacePanel(with: .sync); return
                default: desk.replacePanel(with: .help); return
                }
                dismiss()
            }
        } catch {
            problem = error.localizedDescription
            focus = true
            UIAccessibility.post(notification: .announcement, argument: error.localizedDescription)
        }
    }
}
