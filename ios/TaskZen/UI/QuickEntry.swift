import SwiftUI

private struct CaptureLine: Identifiable {
    let id = UUID()
    var text: String
}

struct QuickEntry: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @Environment(\.dynamicTypeSize) private var type
    @State private var input: String
    @State private var kind: CaptureKind
    @State private var lines = [CaptureLine]()
    @State private var reviewing = false
    @State private var literal = false
    @State private var submitted = false
    @State private var paywall: PlusFeature?
    @State private var reminder: CommandFields.Alert?
    @FocusState private var focused: Bool
    private let parentProject: String?
    private let stage: (([Item]) -> Void)?

    init(kind: CaptureKind = .one, text: String = "", project: String? = nil,
         stage: (([Item]) -> Void)? = nil) {
        _kind = State(initialValue: kind)
        _input = State(initialValue: text)
        parentProject = project
        self.stage = stage
    }

    private var locked: Bool { kind == .steps && !library.hasPlus }
    private var reviewLabel: String { kind == .steps ? "Review steps" : "Review tasks" }
    private var addLabel: String {
        if locked { return "See Plus" }
        if kind == .one { return "Add" }
        if !reviewing { return "Review" }
        return stage == nil ? "Add \(lines.count)" : "Stage \(lines.count)"
    }

    private func draft() throws -> Item {
        var task = try desk.draft(input, literal: literal)
        if task.clock != nil, let reminder {
            task = try CommandFields(reminder: reminder).applying(to: task, editing: false)
        }
        return task
    }

    private func preview() -> Result<[Item], Error> {
        Result {
            if kind == .one { return [try draft()] }
            guard reviewing else { return [] }
            if let parentProject {
                return try BatchCapture.children(lines.map(\.text), project: parentProject, literal: literal)
            }
            return try BatchCapture.prepare(lines.map(\.text), kind: kind,
                                            project: desk.project ?? "inbox", lens: desk.lens, literal: literal)
        }
    }

    var body: some View {
        let result = preview()
        let items = try? result.get()
        let valid = reviewing || kind == .one ? items?.isEmpty == false : !input.trimmed.isEmpty
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if reviewing {
                    review(items)
                } else {
                    if stage == nil { choices }
                    if kind == .one { single(items?.first) } else { multiple }
                }
                if (reviewing || kind == .one) && !input.trimmed.isEmpty, case .failure(let error) = result {
                    Text(error.localizedDescription).foregroundStyle(Color.sun).font(.callout)
                        .accessibilityIdentifier("capture-error")
                }
                Divider()
                tools
            }.padding(20).frame(maxWidth: 660).frame(maxWidth: .infinity)
        }
        .scrollDismissesKeyboard(.interactively)
        .interactiveDismissDisabled(!input.trimmed.isEmpty || reviewing)
        .navigationTitle(reviewing ? reviewLabel : kind == .one ? "Add task" : kind == .steps ? "Add subtasks" : "Add tasks")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { focused = !reviewing && !locked }
        .onChange(of: literal) { _, _ in reminder = nil }
        .onChange(of: input) { before, after in
            // Keep an explicit choice while editing a title. A newly typed
            // reminder phrase takes precedence over the old picker value.
            guard reminder != nil else { return }
            let previous = try? desk.draft(before, literal: literal)
            let updated = try? desk.draft(after, literal: literal)
            if updated?.clock == nil || previous?.alertLead != updated?.alertLead { reminder = nil }
        }
        .sheet(item: $paywall) { PlusSheet(feature: $0) }
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                if reviewing {
                    Button("Back") {
                        input = lines.map(\.text).joined(separator: "\n")
                        reviewing = false
                        focused = true
                    }
                } else if stage == nil {
                    Button("Cancel") { dismiss() }
                }
            }
            ToolbarItem(placement: .confirmationAction) {
                Button(addLabel, action: submit)
                    .disabled(submitted || (!valid && !locked))
                    .keyboardShortcut("s", modifiers: .command)
                    .accessibilityIdentifier("save-quick")
            }
        }
    }

    private var choices: some View {
        let layout = type.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 4)) : AnyLayout(HStackLayout(spacing: 3))
        return layout {
            ForEach(CaptureKind.allCases) { option in
                Button {
                    if option == .steps && !library.hasPlus { paywall = .subtasks }
                    else { kind = option; focused = true }
                } label: {
                    HStack(spacing: 4) {
                        if option == .steps && !library.hasPlus { Image(systemName: "lock.fill").font(.caption) }
                        Text(option.rawValue).font(.subheadline.weight(.medium)).minimumScaleFactor(0.85)
                    }
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .foregroundStyle(option == kind ? Color.ink : .white)
                    .background(option == kind ? desk.scene.highlight : Color.clear, in: RoundedRectangle(cornerRadius: 13))
                    .contentShape(Rectangle())
                }.buttonStyle(.plain)
                    .accessibilityLabel(option.rawValue + (option == .steps && !library.hasPlus ? ", requires Plus" : ""))
                    .accessibilityAddTraits(option == kind ? .isSelected : [])
                    .accessibilityIdentifier("capture-" + option.rawValue)
            }
        }.padding(4).background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 17))
    }

    @ViewBuilder private func single(_ task: Item?) -> some View {
        TextField("What’s on your mind?", text: $input)
            .font(desk.terminal ? .system(.title3, design: .monospaced) : .title3)
            .focused($focused).submitLabel(.done).onSubmit(submit)
            .autocorrectionDisabled().accessibilityIdentifier("capture")
            .padding(.horizontal, 16).frame(minHeight: 57)
            .background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 18))
        if !literal {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack {
                    token("Today", "due today")
                    token("Tomorrow", "due tomorrow")
                    if task?.clock == nil { token("4 pm", "at 4 pm") }
                    if task?.pinned != true { token("Pin", "[pin]") }
                    if task == nil || task?.priority == .medium { token("High", "~high") }
                    if task?.estimate == nil { token("15 min", "est:15m") }
                    ForEach(library.book.projectNames.filter { !$0.contains(" ") }.prefix(10), id: \.self) {
                        token("#" + $0, "#" + $0)
                    }
                }
            }
        }
        if input.trimmed.isEmpty {
            Text(literal ? "Keep the words exactly as typed." : "Try “Pay all my bills tomorrow at 4 pm”")
                .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        } else {
            if let task {
                summary(task)
                if task.clock != nil { reminderOptions(task) }
            }
            if !literal && input.utf8.count < 8_192 {
                let count = BatchCapture.split(input, kind: .tasks).count
                if count > 1 {
                    Button { kind = .tasks; split() } label: {
                        Label("Review as \(count) tasks", systemImage: "list.bullet")
                            .frame(minHeight: 44)
                    }.accessibilityIdentifier("review-suggestion")
                }
            }
        }
    }

    private func reminderOptions(_ task: Item) -> some View {
        let layout = type.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4)) : AnyLayout(HStackLayout())
        return VStack(alignment: .leading, spacing: 2) {
            layout {
                Label("Remind me", systemImage: task.alertLead == nil ? "bell.slash" : "bell")
                    .accessibilityHidden(true)
                if !type.isAccessibilitySize { Spacer(minLength: 0) }
                ReminderPicker(lead: Binding(get: { task.alertLead }, set: { value in
                    reminder = value.map(CommandFields.Alert.set) ?? .clear
                }))
                .pickerStyle(.menu)
                .frame(maxWidth: type.isAccessibilitySize ? .infinity : nil, minHeight: 44, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            if let fire = task.alertInstant { AlertPreview(fire: fire, alerts: library.alerts) }
        }
        .padding(.horizontal, 14).padding(.vertical, 10)
        .background(.white.opacity(0.06), in: RoundedRectangle(cornerRadius: 16))
    }

    private var multiple: some View {
        VStack(alignment: .leading, spacing: 13) {
            TextField(kind == .steps ? "Paste a plan or type the steps" : "Paste a list or type several tasks",
                      text: $input, axis: .vertical)
                .lineLimit(4...10).font(desk.terminal ? .system(.body, design: .monospaced) : .body)
                .focused($focused).autocorrectionDisabled().accessibilityIdentifier("batch-text")
                .padding(16).background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 16))
            Text(instructions).font(.callout).foregroundStyle(Color.dim).fixedSize(horizontal: false, vertical: true)
            if locked {
                Button { paywall = .subtasks } label: {
                    Label("Unlock subtasks", systemImage: "lock.fill").frame(minHeight: 44)
                }
            }
        }
    }

    private var instructions: String {
        if literal { return "Use a new line for each title. Your words will stay as typed." }
        if stage != nil { return "Try “Choose a menu, buy food, then invite Sam”. Review each step before you save the parent." }
        if kind == .steps { return "Start with the parent, then the steps. Try “Plan dinner: choose a menu, buy food, invite Sam”." }
        return "Use new lines or try “Buy milk tomorrow at 4 pm then call Kai on Friday”. Check each task before saving."
    }

    private func review(_ items: [Item]?) -> some View {
        VStack(alignment: .leading, spacing: 15) {
            Text(stage == nil ? "Edit the suggestions below. One Undo reverses the whole batch." :
                    "Review the steps, then save the parent to keep them.")
                .font(.subheadline).foregroundStyle(Color.dim)
            ForEach($lines) { $line in
                if let i = lines.firstIndex(where: { $0.id == line.id }) {
                    reviewLine($line.text, index: i, item: items.flatMap { $0.indices.contains(i) ? $0[i] : nil })
                }
            }
            if lines.count < BatchCapture.limit {
                Button { lines.append(CaptureLine(text: "")) } label: {
                    Label(kind == .steps ? "Add a step" : "Add a line", systemImage: "plus.circle").frame(minHeight: 44)
                }
            }
        }
    }

    private func reviewLine(_ text: Binding<String>, index: Int, item: Item?) -> some View {
        let parent = kind == .steps && stage == nil && index == 0
        let number = parent ? "Parent" : kind == .tasks ? "Task \(index + 1)" : "Step \(index + (stage == nil ? 0 : 1))"
        return VStack(alignment: .leading, spacing: 5) {
            HStack {
                Text(number).font(.caption.weight(.semibold)).foregroundStyle(desk.scene.highlight)
                Spacer()
                Menu {
                    Button("Move up", systemImage: "arrow.up") { lines.swapAt(index, index - 1) }.disabled(index == 0)
                    Button("Move down", systemImage: "arrow.down") { lines.swapAt(index, index + 1) }
                        .disabled(index + 1 == lines.count)
                    Button("Remove", systemImage: "minus.circle", role: .destructive) { lines.remove(at: index) }
                        .disabled(lines.count <= 1)
                } label: { Image(systemName: "ellipsis").frame(width: 44, height: 44) }
                    .accessibilityLabel("Reorder or remove \(number)")
            }
            TextField("Title and schedule", text: text, axis: .vertical)
                .autocorrectionDisabled().accessibilityLabel(number).accessibilityIdentifier("draft-\(index)")
                .frame(minHeight: 44)
            if let item { summary(item) }
        }.padding(.horizontal, 14).padding(.bottom, 14)
            .background(.white.opacity(0.07), in: RoundedRectangle(cornerRadius: 16))
            .padding(.leading, kind == .steps && stage == nil && !parent ? 16 : 0)
    }

    private func summary(_ task: Item) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(task.title).font(.headline)
            Text(details(task)).font(.subheadline).foregroundStyle(desk.scene.highlight)
        }.frame(maxWidth: .infinity, alignment: .leading).accessibilityElement(children: .combine)
    }

    private var tools: some View {
        let layout = type.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
        return layout {
            if kind == .one {
                Button("Full editor") {
                    if input.trimmed.isEmpty { desk.replacePanel(with: .editor(nil, nil)) }
                    else if let task = try? draft() { desk.replacePanel(with: .editor(nil, task)) }
                    else { library.error = "Check the preview, or switch off recognition to use the literal title." }
                }.frame(minHeight: 44)
                if !type.isAccessibilitySize { Spacer() }
            }
            Toggle("Recognize fields", isOn: Binding(get: { !literal }, set: { literal = !$0 }))
                .font(.footnote).fixedSize(horizontal: !type.isAccessibilitySize, vertical: true)
        }
    }

    private func token(_ title: String, _ value: String) -> some View {
        Button(title) {
            if value.hasPrefix("due ") {
                input = input.replacingOccurrences(of: #"(?i)(?<!\S)(?:due )?(today|tomorrow)\b"#, with: "", options: .regularExpression)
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
        if kind != .one, let lead = item.alertLead { parts.append("Reminder · " + lead.title) }
        if item.pinned { parts.append("Pinned") }
        if item.priority != .medium { parts.append(item.priority.label) }
        if let minutes = item.estimate { parts.append("\(minutes) min") }
        if !item.recurrence.isEmpty { parts.append(item.recurrence) }
        parts += (item.strings("tags") + item.strings("context")).map { "@\($0)" }
        parts += item.strings("assignees").map { "+\($0)" }
        return parts.joined(separator: " · ")
    }
    private func split() {
        guard !input.trimmed.isEmpty else { return }
        guard input.utf8.count <= 256_000 else { library.error = "Paste a smaller section of your note."; return }
        let parts: [String]
        if literal {
            parts = input.split(whereSeparator: \.isNewline).compactMap { String($0).trimmed.nonempty }
        } else if stage != nil {
            parts = BatchCapture.splitChildren(input)
        } else {
            parts = BatchCapture.split(input, kind: kind)
        }
        guard !parts.isEmpty, parts.count <= BatchCapture.limit else {
            library.error = "Enter 1–\(BatchCapture.limit) tasks at a time."
            return
        }
        lines = parts.map { CaptureLine(text: $0) }
        reviewing = true
        focused = false
    }

    private func submit() {
        guard !submitted else { return }
        if locked { paywall = .subtasks; return }
        if kind != .one && !reviewing { split(); return }
        guard let rows = try? preview().get(), let first = rows.first else { return }
        if let stage { stage(rows) }
        else if kind == .one { guard desk.add(first) else { return } }
        else { guard desk.addBatch(rows) else { return } }
        submitted = true
        dismiss()
    }
}
