import SwiftUI

struct DayPicker: View {
    let label: String
    @Binding var day: String?
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack {
                if day != nil {
                    DatePicker(label, selection: Binding(get: { day.flatMap(Day.date) ?? .now },
                                                        set: { day = Day.key($0) }), displayedComponents: .date)
                    Button { day = nil } label: {
                        Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary).frame(width: 44, height: 44)
                    }.accessibilityLabel("Clear \(label.lowercased())").buttonStyle(.plain)
                } else {
                    Text(label)
                    Spacer()
                    Button("Set date") { day = Day.key() }.buttonStyle(.borderless).frame(minHeight: 44)
                        .accessibilityLabel("Set \(label.lowercased())")
                }
            }
            if label == "Due" {
                ViewThatFits(in: .horizontal) {
                    HStack { suggestions }
                    VStack(alignment: .leading) { suggestions }
                }
            }
        }
    }
    @ViewBuilder private var suggestions: some View {
        ForEach([0, 1, 7], id: \.self) { offset in
            Button(offset == 0 ? "Today" : offset == 1 ? "Tomorrow" : "In a week") {
                day = Day.shift(offset)
            }.font(.footnote).buttonStyle(.bordered).buttonBorderShape(.capsule).frame(minHeight: 42)
        }
    }
}

private struct Basics: View {
    @Binding var item: Item
    var body: some View {
        Picker("Status", selection: Binding(get: { item.status }, set: { item.setStatus($0) })) {
            ForEach(StateOfTask.allCases, id: \.self) { state in
                Label(state.label, systemImage: state.symbol).tag(state)
            }
        }
        Picker("Priority", selection: $item.priority) {
            ForEach(Priority.allCases, id: \.self) { level in Text(level.label).tag(level) }
        }
        Toggle(isOn: $item.pinned) { Label("Pinned", systemImage: "pin") }
        DayPicker(label: "Due", day: $item.due)
        ReminderControls(item: $item)
        DayPicker(label: "Start", day: Binding(get: { item.day("start_date") }, set: { item.setDay("start_date", $0) }))
    }
}

/// Draft text stays as typed until Save, including separators and unfinished
/// numbers. Merely visiting a field does not normalize existing Markdown.
private struct DetailsFields: View {
    @Binding var item: Item
    @Binding var estimate: String
    @Binding var notes: String
    @Binding var tags: String
    @Binding var contexts: String
    @Binding var assignees: String

    var body: some View {
        Section {
            TextField("Description", text: Binding(get: { item.text("description") },
                                                   set: { item.setText("description", $0) }), axis: .vertical)
                .lineLimit(2...12)
            TextField("Additional notes", text: $notes, axis: .vertical).lineLimit(2...14)
        } header: {
            Text("Notes")
        } footer: {
            if !item.text("description").isEmpty || item.custom("zenUseDescription") == .flag(true) {
                Text("A connected Reminders list receives the description. Additional notes stay in Task Zen and your project files.")
            } else {
                Text("With no description, a connected Reminders list receives the additional notes.")
            }
        }
        Section {
            LabeledContent("Tags") { TextField("print, art", text: $tags) }
            LabeledContent("Contexts") { TextField("home, phone", text: $contexts) }
            LabeledContent("Assignees") { TextField("Names", text: $assignees) }
            LabeledContent("Estimate") { TextField("Minutes", text: $estimate).keyboardType(.numberPad) }
        } footer: { Text("Separate names with commas. Estimate time in minutes.") }
        .multilineTextAlignment(.trailing)
        .autocorrectionDisabled()
    }
}

private struct FormValues: Equatable {
    var task: Item
    var estimate: String
    var notes: String
    var tags: String
    var contexts: String
    var assignees: String
    var spent: String

    init(_ item: Item) {
        task = item
        estimate = item.estimate.map(String.init) ?? ""
        notes = item.notes.joined(separator: "\n")
        tags = item.strings("tags").joined(separator: ", ")
        contexts = item.strings("context").joined(separator: ", ")
        assignees = item.strings("assignees").joined(separator: ", ")
        spent = String(item.spent)
    }

    func updated() throws -> Item {
        var value = task
        if estimate.trimmed.isEmpty { value.estimate = nil }
        else if let minutes = Int(estimate.trimmed), minutes >= 0 { value.estimate = minutes }
        else { throw ZenError("Enter a whole number of minutes for the estimate.") }
        guard let elapsed = Int(spent.trimmed.nonempty ?? "0"), elapsed >= 0 else {
            throw ZenError("Use a nonnegative whole number for time spent.")
        }
        value.spent = elapsed
        if notes != value.notes.joined(separator: "\n") {
            value.notes = notes.isEmpty ? [] : notes.components(separatedBy: "\n")
        }
        for (key, input) in [("tags", tags), ("context", contexts), ("assignees", assignees)] {
            if input != value.strings(key).joined(separator: ", ") {
                let names = input.components(separatedBy: ",").map { $0.trimmed }.filter { !$0.isEmpty }
                value.setStrings(key, names)
            }
        }
        return value
    }
}

private struct ChildDraft: Identifiable, Equatable {
    let id = UUID()
    let original: Item?
    var values: FormValues
    var removed = false
}

private struct ChildEditor: View {
    @Binding var values: FormValues
    var body: some View {
        Form {
            Section {
                TextField("Subtask title", text: $values.task.title)
                Basics(item: $values.task)
            }
            DetailsFields(item: $values.task, estimate: $values.estimate, notes: $values.notes,
                          tags: $values.tags, contexts: $values.contexts, assignees: $values.assignees)
        }
        .navigationTitle("Subtask").navigationBarTitleDisplayMode(.inline)
    }
}

struct Editor: View {
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk
    @Environment(\.dismiss) private var dismiss
    @State private var draft: FormValues
    @State private var children: [ChildDraft]
    @State private var freshTitle = ""
    @State private var paywall: PlusFeature?
    @State private var keyboardVisible = false
    @State private var askDelete = false
    @State private var askDiscard = false
    @State private var dependencies: String
    @FocusState private var field: Field?
    private let original: Item?
    // Re-evaluating a sheet as the library changes must not refresh the
    // baseline of a draft that the user has already started editing.
    @State private var initial: FormValues
    @State private var initialChildren: [ChildDraft]
    private enum Field { case name, child }

    init(existing: Item?, starting: Item?, project: String, book: Book) {
        let value = existing ?? starting ?? Item("", id: book.next, project: project)
        let direct = existing.map { book.children(of: $0.id) } ?? []
        original = existing
        let initial = FormValues(value)
        let initialChildren = direct.map { ChildDraft(original: $0, values: FormValues($0)) }
        _initial = State(initialValue: initial)
        _initialChildren = State(initialValue: initialChildren)
        _draft = State(initialValue: initial)
        _children = State(initialValue: initialChildren)
        _dependencies = State(initialValue: value.requirements.map(String.init).joined(separator: ", "))
    }

    private var dirty: Bool {
        draft != initial || initialChildren != children || !freshTitle.trimmed.isEmpty ||
        dependencies != initial.task.requirements.map(String.init).joined(separator: ", ")
    }

    var body: some View {
        ScrollViewReader { proxy in
            form
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    if field != nil || keyboardVisible {
                        HStack {
                            Button { focusSubtask(proxy) } label: {
                                Label("Subtask", systemImage: library.hasPlus ? "plus" : "lock").frame(minHeight: 44)
                            }
                            .keyboardShortcut("n", modifiers: .control).accessibilityIdentifier("focus-child")
                            Spacer()
                            Button("Done") {
                                field = nil
                                UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder),
                                                                to: nil, from: nil, for: nil)
                            }.frame(minHeight: 44).accessibilityLabel("Dismiss keyboard")
                        }
                        .padding(.horizontal, 20).background(.bar)
                    }
                }
                .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { _ in
                    keyboardVisible = true
                }
                .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in
                    keyboardVisible = false
                }
                .onKeyPress(phases: .down) { key in
                    guard key.modifiers.contains(.control) else { return .ignored }
                    switch key.key {
                    case "s": if !draft.task.title.trimmed.isEmpty { save() }
                    case "n": focusSubtask(proxy)
                    default: return .ignored
                    }
                    return .handled
                }
        }
    }

    private func focusSubtask(_ proxy: ScrollViewProxy) {
        guard library.hasPlus else { paywall = .subtasks; return }
        proxy.scrollTo("subtask-row", anchor: .center)
        // Let Form materialize a previously offscreen row before requesting focus.
        DispatchQueue.main.async { field = .child }
    }

    private var form: some View {
        Form {
            Section {
                TextField("What needs doing?", text: $draft.task.title)
                    .font(.title3.weight(.medium)).focused($field, equals: .name)
                    .submitLabel(.done).onSubmit { field = nil }
                    .accessibilityLabel("Task title").accessibilityIdentifier("edit-title")
                Picker("Project", selection: $draft.task.project) {
                    ForEach(projects, id: \.self) { name in Text(library.book.label(name)).tag(name) }
                }
                Basics(item: $draft.task)
            }
            childSection
            DetailsFields(item: $draft.task, estimate: $draft.estimate, notes: $draft.notes, tags: $draft.tags,
                          contexts: $draft.contexts, assignees: $draft.assignees)
            planning
            extra
            if original != nil {
                Section {
                    Button("Delete task", role: .destructive) { askDelete = true }.accessibilityIdentifier("delete-task")
                }
            }
        }
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle(original.map { "Edit task #\($0.id)" } ?? "New task")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button("Cancel") { if dirty { askDiscard = true } else { dismiss() } }
            }
            ToolbarItem(placement: .confirmationAction) {
                Button("Save", action: save).keyboardShortcut("s", modifiers: .command)
                    .disabled(draft.task.title.trimmed.isEmpty)
                    .accessibilityIdentifier("save-task")
            }
        }
        .sheet(item: $paywall) { PlusSheet(feature: $0) }
        .interactiveDismissDisabled(dirty)
        .onAppear { if original == nil && draft.task.title.isEmpty { field = .name } }
        .confirmationDialog("Discard your edits?", isPresented: $askDiscard, titleVisibility: .visible) {
            Button("Discard changes", role: .destructive) { dismiss() }
        }
        .confirmationDialog("Delete this task?", isPresented: $askDelete, titleVisibility: .visible) {
            Button("Delete task", role: .destructive) {
                if let original {
                    desk.remove(original)
                    if library.book.items[original.id] == nil { dismiss() }
                }
            }
        } message: { Text("You can undo from the task list.") }
    }

    private var projects: [String] {
        Set(library.book.projectNames + ["inbox", draft.task.project]).sorted()
    }

    private var childSection: some View {
        Section {
            ForEach($children) { $child in
                HStack {
                    if !child.removed {
                        Button {
                            child.values.task.setStatus(child.values.task.done ? .pending : .completed)
                        } label: {
                            Image(systemName: child.values.task.status.symbol).font(.title3).frame(width: 34, height: 44)
                        }.buttonStyle(.borderless).accessibilityLabel(child.values.task.done ? "Reopen subtask" : "Complete subtask")
                        NavigationLink { ChildEditor(values: $child.values) } label: {
                            Text(child.values.task.title).strikethrough(child.values.task.done)
                        }
                    } else {
                        Text(child.values.task.title).strikethrough().foregroundStyle(.secondary)
                        Spacer()
                    }
                    Button { child.removed.toggle() } label: {
                        Image(systemName: child.removed ? "arrow.uturn.backward" : "minus.circle")
                            .foregroundStyle(child.removed ? Color.jade : Color.coral).frame(width: 34, height: 44)
                    }.buttonStyle(.borderless).accessibilityLabel(child.removed ? "Keep subtask" : "Remove subtask on save")
                }
            }
            if library.hasPlus {
                HStack {
                    TextField("New subtask", text: $freshTitle).focused($field, equals: .child)
                        .onSubmit { _ = appendChild() }.accessibilityIdentifier("new-child")
                    Button { _ = appendChild() } label: {
                        Image(systemName: "plus.circle.fill").font(.title2).frame(width: 44, height: 44)
                    }.buttonStyle(.borderless).accessibilityLabel("Stage subtask")
                        .disabled(freshTitle.trimmed.isEmpty)
                }.id("subtask-row")
                NavigationLink {
                    QuickEntry(kind: .steps, project: draft.task.project) { items in
                        for task in items {
                            children.append(ChildDraft(original: nil, values: FormValues(task)))
                        }
                    }
                } label: {
                    Label("Generate steps from text", systemImage: "text.badge.plus")
                }.accessibilityIdentifier("generate-steps")
            } else {
                Button { paywall = .subtasks } label: {
                    HStack {
                        Label("Add subtasks", systemImage: "lock")
                        Spacer()
                        PlusBadge()
                    }
                }.accessibilityIdentifier("unlock-subtasks")
            }
        } header: { Text("Subtasks") } footer: {
            if !children.isEmpty { Text("Save the parent to apply all subtask changes together.") }
        }
    }

    private func appendChild() -> Bool {
        guard !freshTitle.trimmed.isEmpty else { return true }
        guard library.hasPlus else { paywall = .subtasks; return false }
        do {
            var task = try Capture.parse(freshTitle, id: 1, project: draft.task.project)
            guard task.project == draft.task.project else { throw ZenError("A subtask belongs in its parent’s project.") }
            task.applyDefaults(for: .open, now: .now)
            children.append(ChildDraft(original: nil, values: FormValues(task)))
            freshTitle = ""
            return true
        } catch {
            library.error = error.localizedDescription
            return false
        }
    }

    private func text(_ key: String) -> Binding<String> {
        Binding(get: { draft.task.text(key) }, set: { draft.task.setText(key, $0) })
    }

    private var planning: some View {
        Section("Planning") {
            DayPicker(label: "Scheduled", day: Binding(get: { draft.task.day("scheduled_date") },
                                                       set: { draft.task.setDay("scheduled_date", $0) }))
            DayPicker(label: "Defer until", day: Binding(get: { draft.task.day("defer_until") },
                                                         set: { draft.task.setDay("defer_until", $0) }))
            Picker("Repeat", selection: Binding(get: { draft.task.recurrence }, set: { rule in
                draft.task.recurrence = rule
                draft.task.setCustom("zenManagedRepeat", rule.isEmpty ? nil : .flag(true))
            })) {
                Text("Never").tag("")
                ForEach(RepeatRule.choices, id: \.self) { key in Text(key.capitalized).tag(key) }
                if !draft.task.recurrence.isEmpty && !RepeatRule.choices.contains(draft.task.recurrence) {
                    Text(draft.task.recurrence).tag(draft.task.recurrence)
                }
            }.disabled(draft.task.meta["parent_recurring_id"] != nil || draft.task.meta["recurring_template"] == .flag(true))
            if !draft.task.recurrence.isEmpty {
                Text(draft.task.custom("zenManagedRepeat") == .flag(true) ?
                     "Completing in Task Zen creates the next occurrence." : "This rule comes from the CLI.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            Picker("Energy", selection: Binding(get: { draft.task.text("energy_level").nonempty ?? "medium" },
                                                 set: { draft.task.setText("energy_level", $0) })) {
                ForEach(["low", "medium", "high"], id: \.self) { Text($0.capitalized).tag($0) }
            }
            TextField("Effort, e.g. 4h", text: text("effort"))
            LabeledContent("Minutes spent") {
                TextField("Minutes", text: $draft.spent).multilineTextAlignment(.trailing).keyboardType(.numberPad)
            }
            if !draft.task.done {
                LabeledContent("Progress", value: draft.task.progress, format: .percent)
                Slider(value: Binding(get: { draft.task.progress }, set: { draft.task.progress = $0 }), in: 0...0.95, step: 0.05)
                    .accessibilityLabel("Progress")
            }
        }
    }

    @ViewBuilder private var extra: some View {
        Section {
            TextField("Depends on IDs, e.g. 3, 8", text: $dependencies)
                .keyboardType(.numbersAndPunctuation).accessibilityLabel("Depends on task IDs")
            ForEach(draft.task.blocks, id: \.self) { id in
                Text("Blocks #\(String(id)) · \(library.book.items[id]?.title ?? "Unknown task")").font(.footnote)
            }
            if let parent = draft.task.parent {
                Button("Detach from #\(String(parent))") { draft.task.parent = nil }
            }
        } header: { Text("Dependencies") } footer: { Text("Find task numbers in Details or Terminal. Circular links are rejected.") }
        Section("More") {
            TextField("Location", text: text("location"))
            TextField("URL", text: text("url")).textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
            Toggle("Archived", isOn: $draft.task.archived)
        }
    }

    private func save() {
        guard appendChild() else { return }
        if !library.hasPlus && children.contains(where: { $0.original == nil && !$0.removed }) { paywall = .subtasks; return }
        var id = draft.task.id
        let visible = draft.task.done && original?.done == false ? desk.agenda.rows.filter { $0.id == id } : []
        let saved = library.edit(original == nil ? "Added task" : "Saved changes") { book in
            var task = try draft.updated()
            if let original {
                guard book.items[original.id] == original, book.children(of: original.id) == initialChildren.compactMap(\.original)
                else { throw ZenError("The task changed while you were editing. Copy your edits and reopen the latest version.") }
            } else { task.id = book.next }
            id = task.id
            task.requirements = try dependencies.split { $0 == "," || $0.isWhitespace }.map {
                guard let id = Int($0), id > 0 else { throw ZenError("Use just the task numbers separated by commas.") }
                return id
            }
            try book.save(task)
            for child in children {
                if child.removed {
                    if let old = child.original { try book.delete(old.id) }
                    continue
                }
                var row = try child.values.updated()
                if child.original == nil { row.id = book.next }
                row.parent = id
                row.project = task.project
                try book.save(row)
            }
        }
        if saved {
            if draft.task.done && original?.done != true { desk.complete(visible) }
            if original == nil { desk.revealItem(id) }
            else { desk.reconcileSelection() }
            dismiss()
        }
    }
}
