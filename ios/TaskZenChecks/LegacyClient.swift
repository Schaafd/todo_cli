import CoreData
import Foundation

/// The original HTTP app stays a separate product. Exercise its real model
/// and cache with no network connection or access to a user's database.
@main
enum LegacyClient {
    private static func fields(_ request: some Encodable) throws -> [String: Any] {
        try JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as! [String: Any]
    }

    static func main() throws {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let raw = Data(#"""
        {"id":7,"text":"Review","due_date":"2027-01-05T00:00:00+00:00","due_time":"16:10",
         "reminder_minutes":30,"manual_order":-42,"parent_id":5,"tags":["paper","墨"],
         "created_at":"2026-12-12T13:45:34.015+00:00"}
        """#.utf8)
        let task = try decoder.decode(TodoTask.self, from: raw)
        let date = task.dueDate!
        let payload = try fields(TaskCreateRequest(title: "Test", dueDate: date))
        precondition(payload["due_date"] as? String == "2027-01-05" && payload["due_time"] as? String == "16:10")
        let queued = try decoder.decode(TodoTask.self, from: JSONEncoder().encode(task))
        precondition(task == queued && queued.parentID == 5 && queued.manualOrder == -42 && queued.reminderMinutes == 30)
        let title = try fields(TaskUpdateRequest(title: "Report"))
        let clear = try fields(TaskUpdateRequest(clearDueDate: true))
        let dayOnly = try fields(TaskUpdateRequest(dueDate: date, includeTime: false))
        precondition(title["due_date"] == nil && clear["due_date"] is NSNull && dayOnly["due_time"] is NSNull)

        let rawDay = Data(#"{"id":"1","text":"All day","due_date":"2027-01-05T00:00:00+00:00"}"#.utf8)
        let day = try decoder.decode(TodoTask.self, from: rawDay)
        let newDay = try decoder.decode(TodoTask.self, from: JSONEncoder().encode(day))
        precondition(day.dueTime == nil && day == newDay)
        let old = Data(#"{"id":7,"text":"Review","due_date":819000000,"created_at":818900000}"#.utf8)
        let existing = try decoder.decode(TodoTask.self, from: old)
        precondition(existing.createdAt!.timeIntervalSinceReferenceDate == 818900000 &&
                     existing.dueDate!.timeIntervalSinceReferenceDate == 819000000)

        let model = CoreDataStack.createManagedObjectModel()
        let store = NSPersistentStoreCoordinator(managedObjectModel: model)
        try store.addPersistentStore(ofType: NSInMemoryStoreType, configurationName: nil, at: nil)
        let context = NSManagedObjectContext(concurrencyType: .mainQueueConcurrencyType)
        context.persistentStoreCoordinator = store
        for original in [day, task] {
            let cache = CachedTask(context: context)
            cache.update(from: original)
        }
        try context.save()
        context.reset()
        let loaded = try context.fetch(CachedTask.fetchRequest())
        let tasks = loaded.map { $0.toTodoTask() }
        precondition(tasks.count == 2 && tasks.contains(task) && tasks.contains(day))
        let legacy = loaded.first { $0.taskId == "1" }!
        legacy.tagsJSON = #"["retained"]"#
        precondition(legacy.toTodoTask().tags == ["retained"] && legacy.toTodoTask().dueTime == nil)
        print("Original iOS client · \(TimeZone.current.identifier) · API, offline queue and cache passed")
    }
}
