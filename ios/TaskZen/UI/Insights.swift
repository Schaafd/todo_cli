import SwiftUI

struct Insights: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    @State private var budget = 30
    @State private var energy = "any"
    private var agenda: Agenda { desk.agenda }
    private var possible: [Item] {
        let now = Date.now
        let today = agenda.today
        return Order.agenda.sorted(library.book.items.values.filter { row in
            row.open && row.status != .blocked && (desk.project == nil || desk.project == row.project)
                && (row.estimate ?? 0) <= budget
                && (energy == "any" || (row.text("energy_level").nonempty ?? "medium") == energy)
                && (Day.instant(row.text("defer_until")) ?? .distantPast) <= now
                && (row.day("start_date") ?? "") <= today
                && row.requirements.allSatisfy { library.book.items[$0]?.done == true }
        })
    }

    var body: some View {
        List {
            Section {
                HStack(alignment: .firstTextBaseline) {
                    Text("\(agenda.completedToday)").font(.system(.largeTitle, design: .serif))
                    Text("completed today").foregroundStyle(.secondary)
                }
                HStack(alignment: .bottom, spacing: 8) {
                    ForEach(agenda.weekly.indices, id: \.self) { i in
                        let n = agenda.weekly[i]
                        let date = Day.calendar.date(byAdding: .day, value: i-6, to: desk.date) ?? desk.date
                        let height = 80.0 * Double(n) / Double(max(agenda.weekly.max() ?? 1, 1))
                        VStack {
                            Text("\(n)").font(.caption.monospacedDigit())
                            RoundedRectangle(cornerRadius: 6)
                                .fill(n == 0 ? .white.opacity(0.16) : desk.scene.highlight)
                                .frame(maxWidth: 32).frame(height: max(4, height))
                            Text(date.formatted(.dateTime.weekday(.narrow))).font(.caption2)
                        }
                        .frame(maxWidth: .infinity)
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel("\(date.formatted(.dateTime.weekday(.wide))), \(n) completed")
                    }
                }.padding(.vertical, 10)
            } header: { Text(desk.project.map(library.book.label) ?? "All projects") }
            Section("Progress") {
                LabeledContent("Open", value: String(agenda.open))
                LabeledContent("Overdue", value: String(agenda.counts[.overdue, default: 0]))
                LabeledContent("Complete", value: agenda.progress, format: .percent.precision(.fractionLength(0)))
                LabeledContent("Estimated work", value: "\(agenda.minutes) min")
                LabeledContent("Time logged", value: "\(agenda.spent) min")
            }
            Section("Focus on this device") {
                LabeledContent("Finished sessions", value: String(library.vault.sessions))
                LabeledContent("Open focus", value: "\(library.vault.openFocusMinutes ?? 0) min")
            }
            Section {
                Stepper("\(budget) minutes available", value: $budget, in: 5...180, step: 5)
                Picker("Energy", selection: $energy) {
                    ForEach(["any", "low", "medium", "high"], id: \.self) { Text($0.capitalized).tag($0) }
                }
                let options = possible
                if options.isEmpty { Text("Nothing fits right now.").foregroundStyle(.secondary) }
                ForEach(options.prefix(4)) { item in
                    Button {
                        desk.revealItem(item.id)
                        desk.panel = nil
                    } label: {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(item.title).foregroundStyle(.white)
                            Text("\(library.book.label(item.project)) · \(item.estimate.map { "\($0) min" } ?? "No estimate")")
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                }
            } header: { Text("What fits?") } footer: {
                Text("Open work in agenda order. Excludes tasks that are blocked, deferred or waiting on prerequisites. Unestimated tasks are labelled.")
            }
        }
        .navigationTitle("Activity").navigationBarTitleDisplayMode(.inline)
    }
}

struct DetailView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    let id: Int
    var body: some View {
        List {
            if let item = library.book.items[id] {
                Section {
                    Text(item.title).font(.title2).textSelection(.enabled)
                    Button { desk.replacePanel(with: .editor(item, nil)) } label: { Label("Edit", systemImage: "square.and.pencil") }
                    Button { desk.toggle(item); desk.panel = nil } label: {
                        Label(item.done ? "Reopen" : "Complete", systemImage: "checkmark.circle")
                    }
                    Button { desk.pin(item) } label: { Label(item.pinned ? "Unpin" : "Pin", systemImage: "pin") }
                }
                Section("Task") {
                    LabeledContent("Project", value: library.book.label(item.project))
                    LabeledContent("Status", value: item.status.label)
                    LabeledContent("Priority", value: item.priority.label)
                    if item.archived { Text("Archived") }
                    if item.parent != nil { related("Parent", ids: [item.parent!]) }
                    related("Subtasks", ids: library.book.children(of: id).map(\.id))
                    related("Depends on", ids: item.requirements)
                    related("Blocks", ids: item.blocks)
                }
                if !item.text("description").isEmpty || !item.notes.isEmpty {
                    Section("Notes") {
                        if let desc = item.text("description").nonempty { Text(desc).textSelection(.enabled) }
                        ForEach(item.notes.indices, id: \.self) { idx in Text(item.notes[idx]).textSelection(.enabled) }
                    }
                }
                Section("Dates & time") {
                    forDates(item)
                    LabeledContent("Time spent", value: "\(item.spent) min")
                    if let minutes = item.estimate { LabeledContent("Estimate", value: "\(minutes) min") }
                    LabeledContent("Progress", value: item.progress, format: .percent)
                }
                Section("Details") {
                    ForEach(["tags", "context", "assignees", "stakeholders", "waiting_for", "files"], id: \.self) { key in
                        if !item.strings(key).isEmpty {
                            LabeledContent(key.displayName, value: item.strings(key).joined(separator: ", "))
                        }
                    }
                    ForEach(["energy_level", "effort", "recurrence", "location", "completed_by", "created_by", "delegated_to"], id: \.self) { key in
                        if let text = item.text(key).nonempty { LabeledContent(key.displayName, value: text) }
                    }
                    if let url = URL(string: item.text("url")), ["http", "https"].contains(url.scheme?.lowercased() ?? "") {
                        Link(item.text("url"), destination: url)
                    }
                }
                if let line = try? Markdown.line(item) {
                    ShareLink(item: line) { Label("Share Markdown with metadata", systemImage: "square.and.arrow.up") }
                }
            } else { Text("This task is no longer here.") }
        }
        .navigationTitle("Task #\(String(id))").navigationBarTitleDisplayMode(.inline)
    }

    private func related(_ label: String, ids: [Int]) -> some View {
        ForEach(ids, id: \.self) { key in
            if let row = library.book.items[key] {
                NavigationLink { DetailView(id: key) } label: {
                    VStack(alignment: .leading) {
                        Text("\(label) · #\(String(key))").font(.caption).foregroundStyle(.secondary)
                        Text(row.title)
                    }
                }
            }
        }
    }

    private func forDates(_ item: Item) -> some View {
        ForEach(["due_date", "start_date", "scheduled_date", "defer_until", "completed_date", "created", "modified"], id: \.self) { key in
            if let day = item.day(key) {
                LabeledContent(key.displayName, value: day)
            }
        }
    }
}
