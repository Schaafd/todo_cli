import CoreData
import Foundation

@objc(CachedTask)
public class CachedTask: NSManagedObject {
    @NSManaged public var taskId: String
    @NSManaged public var text: String
    @NSManaged public var taskDescription: String?
    @NSManaged public var project: String?
    @NSManaged public var status: String?
    @NSManaged public var completed: Bool
    @NSManaged public var priority: String?
    @NSManaged public var dueDate: Date?
    @NSManaged public var createdAt: Date?
    @NSManaged public var tagsJSON: String?
    @NSManaged public var lastSyncedAt: Date?
}

extension CachedTask {
    // The programmatic Core Data schema also holds unsent changes. Keep
    // it compatible with existing stores by extending its JSON field and
    // continuing to accept the original unkeyed list of tags.
    private struct Details: Codable {
        let tags: [String]
        let dueDay: String?
        let dueTime: String?
        let reminderMinutes: Int?
        let manualOrder: Int?
        let parentID: Int?
    }

    func toTodoTask() -> TodoTask {
        let data = Data((tagsJSON ?? "").utf8)
        let decoder = JSONDecoder()
        let details = try? decoder.decode(Details.self, from: data)
        let tags = details?.tags ?? (try? decoder.decode([String].self, from: data)) ?? []
        let day = details?.dueDay.flatMap { TaskCalendar.date(day: $0, time: details?.dueTime) }
        var task = TodoTask(
            id: taskId,
            text: text,
            description: taskDescription,
            project: project,
            status: status ?? "pending",
            completed: completed,
            priority: TaskPriority(rawValue: priority ?? "medium") ?? .medium,
            dueDate: day ?? dueDate,
            tags: tags,
            createdAt: createdAt
        )
        if let details {
            task.dueTime = details.dueTime
            task.reminderMinutes = details.reminderMinutes
            task.manualOrder = details.manualOrder
            task.parentID = details.parentID
        } else if task.dueTime == "00:00" {
            task.dueTime = nil
        }
        return task
    }

    /// Updates this CachedTask from a TodoTask model object.
    func update(from task: TodoTask) {
        taskId = task.id
        text = task.text
        taskDescription = task.description
        project = task.project
        status = task.status
        completed = task.completed
        priority = task.priority.rawValue
        dueDate = task.dueDate
        createdAt = task.createdAt
        let details = Details(tags: task.tags, dueDay: task.dueDate.map(TaskCalendar.day),
                              dueTime: task.dueTime, reminderMinutes: task.reminderMinutes,
                              manualOrder: task.manualOrder, parentID: task.parentID)
        if let data = try? JSONEncoder().encode(details) {
            tagsJSON = String(decoding: data, as: UTF8.self)
        }
        lastSyncedAt = Date()
    }

    @nonobjc public class func fetchRequest() -> NSFetchRequest<CachedTask> {
        return NSFetchRequest<CachedTask>(entityName: "CachedTask")
    }
}

// MARK: - PendingChangeEntity

@objc(PendingChangeEntity)
public class PendingChangeEntity: NSManagedObject {
    @NSManaged public var changeId: UUID
    @NSManaged public var changeType: String
    @NSManaged public var payloadJSON: String
    @NSManaged public var createdAt: Date

    @nonobjc public class func fetchRequest() -> NSFetchRequest<PendingChangeEntity> {
        return NSFetchRequest<PendingChangeEntity>(entityName: "PendingChangeEntity")
    }
}
