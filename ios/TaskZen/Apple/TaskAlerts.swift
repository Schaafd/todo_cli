import Foundation
import UserNotifications
import Combine

/// One writer coalesces edits arriving during authorization, sync or undo.
/// Only requests that belong to Task Zen are replaced.
@MainActor
final class TaskAlerts: NSObject, ObservableObject, UNUserNotificationCenterDelegate {
    enum Access { case unknown, off, enabled, sample }
    @Published private(set) var access: Access = .unknown
    @Published private(set) var queued = 0
    @Published private(set) var deferred = 0
    @Published private(set) var problem: String?
    @Published var destination: String?
    private var center: UNUserNotificationCenter?
    private var latest: Vault?
    private var running = false
    private var ask = false
    private static let limit = 60

    func start(sample: Bool) {
        guard !sample else { access = .sample; return }
        let service = UNUserNotificationCenter.current()
        service.delegate = self
        center = service
    }

    func refresh(_ vault: Vault, request: Bool = false) {
        guard let center else { return }
        latest = vault
        ask = ask || request
        guard !running else { return }
        running = true
        Task {
            defer { running = false }
            while let snapshot = latest {
                latest = nil
                let prompt = ask
                ask = false
                let entries = await Task.detached(priority: .utility) {
                    LocalAlert.upcoming(in: snapshot)
                }.value
                guard latest == nil else { ask = ask || prompt; continue }
                do {
                    problem = nil
                    var settings = await center.notificationSettings()
                    if prompt && settings.authorizationStatus == .notDetermined {
                        _ = try await center.requestAuthorization(options: [.alert, .sound])
                        settings = await center.notificationSettings()
                    }
                    switch settings.authorizationStatus {
                    case .notDetermined: access = .unknown
                    case .authorized, .provisional, .ephemeral: access = .enabled
                    default: access = .off
                    }
                    guard latest == nil else { continue }
                    try await reconcile(entries, using: center)
                } catch {
                    problem = "Couldn't schedule a task reminder. \(error.localizedDescription)"
                }
            }
        }
    }

    private func reconcile(_ entries: [LocalAlert], using center: UNUserNotificationCenter) async throws {
        let pending = await center.pendingNotificationRequests()
        let ours = pending.filter { $0.identifier.hasPrefix(LocalAlert.prefix) }
        let slots = max(0, Self.limit - (pending.count - ours.count))
        let upcoming = entries.prefix(access == .enabled ? slots : 0)
        let existing = Dictionary(grouping: ours, by: \.identifier)
        let stale = Set(existing.keys).subtracting(upcoming.map(\.id))
        guard latest == nil else { return }
        if !stale.isEmpty { center.removePendingNotificationRequests(withIdentifiers: Array(stale)) }

        var count = 0
        for alert in upcoming {
            guard latest == nil else { return }
            let trigger = UNCalendarNotificationTrigger(
                dateMatching: Day.calendar.dateComponents([.calendar, .year, .month, .day, .hour, .minute, .second],
                                                           from: alert.date), repeats: false)
            guard let when = trigger.nextTriggerDate(), when > Date() else { continue }
            let body = alert.lead == .onTime ? "Due now" :
                "Due \(alert.due.formatted(date: .abbreviated, time: .shortened))"
            if let old = existing[alert.id]?.first,
               old.content.title == alert.title, old.content.body == body,
               let oldTime = (old.trigger as? UNCalendarNotificationTrigger)?.nextTriggerDate(),
               abs(oldTime.timeIntervalSince(when)) < 1 {
                count += 1
                continue
            }
            let content = UNMutableNotificationContent()
            content.title = alert.title
            content.body = body
            content.sound = .default
            content.threadIdentifier = "taskzen.due"
            try await center.add(UNNotificationRequest(identifier: alert.id, content: content, trigger: trigger))
            count += 1
        }
        queued = count
        deferred = max(0, entries.count - count)
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                                            willPresent notification: UNNotification) async -> UNNotificationPresentationOptions {
        [.banner, .sound, .list]
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                                            didReceive response: UNNotificationResponse) async {
        let key = response.notification.request.identifier
        guard key.hasPrefix(LocalAlert.prefix), response.actionIdentifier == UNNotificationDefaultActionIdentifier else { return }
        await MainActor.run { destination = key }
    }
}
