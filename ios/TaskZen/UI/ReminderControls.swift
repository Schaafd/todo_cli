import SwiftUI

struct ReminderControls: View {
    @Binding var item: Item
    @EnvironmentObject private var library: Library

    private var defaultTime: String {
        let next = Day.calendar.date(byAdding: .hour, value: 1, to: Date()) ?? Date()
        return item.due == Day.key() ? WallClock.key(next) : "09:00"
    }

    var body: some View {
        if item.due != nil {
            Toggle(isOn: Binding(get: { item.clock != nil }, set: { enabled in
                item.clock = enabled ? defaultTime : nil
                item.alertLead = enabled ? .onTime : nil
            })) { Label("Due time", systemImage: "clock") }.accessibilityIdentifier("has-time")
            if let clock = item.clock {
                DatePicker("Time", selection: Binding(
                    get: { WallClock.date(clock, on: item.due ?? Day.key()) ?? Date() },
                    set: { item.clock = WallClock.key($0) }
                ), displayedComponents: .hourAndMinute)
                .accessibilityIdentifier("due-time")
                Picker(selection: $item.alertLead) {
                    Text("Off").tag(nil as AlertLead?)
                    ForEach(AlertLead.allCases) { option in
                        Text(option.title).tag(Optional(option))
                    }
                } label: { Label("Remind me", systemImage: "bell") }
                .accessibilityIdentifier("reminder-offset")
                if let fire = item.alertInstant, item.open {
                    AlertPreview(fire: fire, alerts: library.alerts)
                }
            }
        }
    }
}

private struct AlertPreview: View {
    let fire: Date
    @ObservedObject var alerts: TaskAlerts
    var body: some View {
        Group {
            if fire <= .now {
                Label("This alert time has passed. Choose a later time.", systemImage: "bell.slash")
                    .foregroundStyle(Color.sun)
            } else if alerts.access == .off {
                NotificationSettingsLink()
            } else {
                Text("Reminder · \(fire.formatted(date: .abbreviated, time: .shortened))")
                    .foregroundStyle(.secondary)
            }
        }.font(.footnote).fixedSize(horizontal: false, vertical: true)
    }
}

private struct NotificationSettingsLink: View {
    @Environment(\.openURL) private var open
    var body: some View {
        Button {
            if let url = URL(string: UIApplication.openNotificationSettingsURLString) { open(url) }
        } label: { Label("Allow notifications in Settings", systemImage: "bell.slash") }
    }
}

struct AlertSettings: View {
    @EnvironmentObject private var library: Library
    @ObservedObject var alerts: TaskAlerts
    var body: some View {
        Section {
            switch alerts.access {
            case .sample: Label("Notifications paused in this preview", systemImage: "bell.slash")
            case .unknown:
                Button { alerts.refresh(library.vault, request: true) } label: {
                    Label("Enable task reminders", systemImage: "bell")
                }
            case .off: NotificationSettingsLink()
            case .enabled:
                LabeledContent("Scheduled on this iPhone", value: String(alerts.queued))
            }
            if let problem = alerts.problem { Text(problem).foregroundStyle(Color.sun) }
        } header: { Text("Reminders") } footer: {
            VStack(alignment: .leading, spacing: 6) {
                Text("Timed tasks default to an on-time alert. Once a linked alarm syncs, Apple Reminders handles it.")
                if alerts.deferred > 0 {
                    Text("\(alerts.deferred) more waiting. " + (alerts.access == .enabled ?
                         "Open Task Zen regularly to schedule the next alerts." : "Allow notifications to schedule them."))
                }
            }
        }
    }
}

struct OpenFromAlert: ViewModifier {
    @ObservedObject var alerts: TaskAlerts
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var desk: Desk

    func body(content: Content) -> some View {
        content.onChange(of: alerts.destination, initial: true) { _, key in
            guard let key else { return }
            alerts.destination = nil
            guard let item = library.book.items.values.first(where: {
                LocalAlert.prefix + String($0.id) + "." + $0.text("created") == key
            }) else { return }
            desk.revealItem(item.id)
            if desk.panel == nil { desk.openEditor(item) }
        }
    }
}
