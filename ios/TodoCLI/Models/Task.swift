import Foundation

struct TodoTask: Identifiable, Codable, Equatable {
    let id: String
    var text: String
    var description: String?
    var project: String?
    var status: String
    var completed: Bool
    var priority: TaskPriority
    var dueDate: Date?
    var dueTime: String?
    var reminderMinutes: Int?
    var manualOrder: Int?
    var parentID: Int?
    var tags: [String]
    var createdAt: Date?

    enum CodingKeys: String, CodingKey {
        case id, text, description, project, status, completed, priority, tags
        case dueDate = "due_date"
        case dueTime = "due_time"
        case reminderMinutes = "reminder_minutes"
        case manualOrder = "manual_order"
        case parentID = "parent_id"
        case createdAt = "created_at"
    }

    init(
        id: String,
        text: String,
        description: String? = nil,
        project: String? = nil,
        status: String = "pending",
        completed: Bool = false,
        priority: TaskPriority = .medium,
        dueDate: Date? = nil,
        tags: [String] = [],
        createdAt: Date? = nil
    ) {
        self.id = id
        self.text = text
        self.description = description
        self.project = project
        self.status = status
        self.completed = completed
        self.priority = priority
        self.dueDate = dueDate
        self.dueTime = dueDate.map(TaskCalendar.time)
        self.tags = tags
        self.createdAt = createdAt
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)

        // id can be Int or String from backend
        if let intId = try? container.decode(Int.self, forKey: .id) {
            id = String(intId)
        } else {
            id = try container.decode(String.self, forKey: .id)
        }

        text = try container.decode(String.self, forKey: .text)
        description = try container.decodeIfPresent(String.self, forKey: .description)
        project = try container.decodeIfPresent(String.self, forKey: .project)
        status = try container.decodeIfPresent(String.self, forKey: .status) ?? "pending"
        completed = try container.decodeIfPresent(Bool.self, forKey: .completed) ?? false

        let priorityString = try container.decodeIfPresent(String.self, forKey: .priority) ?? "medium"
        priority = TaskPriority(rawValue: priorityString) ?? .medium

        tags = try container.decodeIfPresent([String].self, forKey: .tags) ?? []

        dueTime = try container.decodeIfPresent(String.self, forKey: .dueTime)
        reminderMinutes = try container.decodeIfPresent(Int.self, forKey: .reminderMinutes)
        manualOrder = try container.decodeIfPresent(Int.self, forKey: .manualOrder)
        parentID = try container.decodeIfPresent(Int.self, forKey: .parentID)
        if let raw = try? container.decode(String.self, forKey: .dueDate) {
            if dueTime != nil || raw.count == 10 || raw.dropFirst(11).hasPrefix("00:00:00") {
                dueDate = TaskCalendar.date(day: String(raw.prefix(10)), time: dueTime)
            } else {
                // Old servers may still send a single ISO instant.
                dueDate = TaskCalendar.instant(raw)
                dueTime = dueDate.map(TaskCalendar.time)
            }
        } else {
            // Existing queued offline edits use JSONEncoder's reference date.
            dueDate = try container.decodeIfPresent(Double.self, forKey: .dueDate)
                .map(Date.init(timeIntervalSinceReferenceDate:))
            if !container.contains(.dueTime), let dueDate, TaskCalendar.time(dueDate) != "00:00" {
                dueTime = TaskCalendar.time(dueDate)
            }
        }
        if let raw = try? container.decode(String.self, forKey: .createdAt) {
            createdAt = TaskCalendar.instant(raw)
        } else {
            createdAt = try container.decodeIfPresent(Double.self, forKey: .createdAt)
                .map(Date.init(timeIntervalSinceReferenceDate:))
        }
    }

    mutating func setTimedDeadline(_ date: Date) {
        dueDate = date
        dueTime = TaskCalendar.time(date)
    }

    var isOverdue: Bool {
        guard let due = dueDate, !completed, status != "cancelled" else { return false }
        return dueTime == nil ? due < Calendar.current.startOfDay(for: Date()) : due < Date()
    }

    var isDueToday: Bool {
        guard let due = dueDate else { return false }
        return Calendar.current.isDateInToday(due)
    }
}

enum TaskPriority: String, Codable, CaseIterable, Comparable {
    case low
    case medium
    case high
    case critical

    var displayName: String {
        rawValue.capitalized
    }

    var sortOrder: Int {
        switch self {
        case .critical: return 0
        case .high: return 1
        case .medium: return 2
        case .low: return 3
        }
    }

    static func < (lhs: TaskPriority, rhs: TaskPriority) -> Bool {
        lhs.sortOrder < rhs.sortOrder
    }
}

/// Send a local day and a separate wall time. Encoding a Date directly
/// would send seconds from 2001 to an API expecting seconds from 1970.
private enum TaskCalendar {
    static var calendar: Calendar {
        var result = Calendar(identifier: .gregorian)
        result.timeZone = .current
        return result
    }

    static func time(_ date: Date) -> String {
        let parts = calendar.dateComponents([.hour, .minute], from: date)
        return String(format: "%02d:%02d", parts.hour ?? 0, parts.minute ?? 0)
    }

    static func day(_ date: Date) -> String {
        let parts = calendar.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0)
    }

    static func date(day: String, time: String?) -> Date? {
        let fields = day.split(separator: "-").compactMap { Int($0) }
        let clock = (time ?? "00:00").split(separator: ":").compactMap { Int($0) }
        guard fields.count == 3, clock.count == 2 else { return nil }
        return calendar.date(from: DateComponents(year: fields[0], month: fields[1], day: fields[2],
                                                  hour: clock[0], minute: clock[1]))
    }

    static func instant(_ string: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return ISO8601DateFormatter().date(from: string) ?? fractional.date(from: string)
            ?? DateFormatter.apiFormatter.date(from: string)
    }
}

struct TaskCreateRequest: Encodable {
    let title: String
    var description: String?
    var priority: String?
    var dueDate: Date?
    var projectId: String?
    var tags: [String]?
    var includeTime = true

    func encode(to encoder: Encoder) throws {
        try TaskUpdateRequest(title: title, description: description, priority: priority, dueDate: dueDate,
                              projectId: projectId, tags: tags, includeTime: includeTime).encode(to: encoder)
    }
}

struct TaskUpdateRequest: Encodable {
    var title: String?
    var description: String?
    var priority: String?
    var dueDate: Date?
    var projectId: String?
    var tags: [String]?
    var completed: Bool?
    var includeTime = true
    var clearDueDate = false

    enum CodingKeys: String, CodingKey {
        case title, description, priority, tags, completed
        case dueDate = "due_date"
        case dueTime = "due_time"
        case projectId = "project_id"
    }

    func encode(to encoder: Encoder) throws {
        var data = encoder.container(keyedBy: CodingKeys.self)
        try data.encodeIfPresent(title, forKey: .title)
        try data.encodeIfPresent(description, forKey: .description)
        try data.encodeIfPresent(priority, forKey: .priority)
        try data.encodeIfPresent(projectId, forKey: .projectId)
        try data.encodeIfPresent(tags, forKey: .tags)
        try data.encodeIfPresent(completed, forKey: .completed)
        if clearDueDate {
            try data.encodeNil(forKey: .dueDate)
        } else if let dueDate {
            try data.encode(TaskCalendar.day(dueDate), forKey: .dueDate)
            if includeTime { try data.encode(TaskCalendar.time(dueDate), forKey: .dueTime) }
            else { try data.encodeNil(forKey: .dueTime) }
        }
    }
}

struct TasksResponse: Codable {
    let tasks: [TodoTask]
}

struct TaskResponse: Codable {
    let task: TodoTask
}

struct TaskCreateResponse: Codable {
    let success: Bool
    let taskId: String?
    let task: TodoTask?

    enum CodingKeys: String, CodingKey {
        case success
        case taskId = "task_id"
        case task
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        success = try container.decode(Bool.self, forKey: .success)
        task = try container.decodeIfPresent(TodoTask.self, forKey: .task)

        if let intId = try? container.decodeIfPresent(Int.self, forKey: .taskId) {
            taskId = String(intId)
        } else {
            taskId = try container.decodeIfPresent(String.self, forKey: .taskId)
        }
    }
}

struct ToggleResponse: Codable {
    let success: Bool
    let completed: Bool
}

struct SuccessResponse: Codable {
    let success: Bool
}

extension DateFormatter {
    static let apiFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        return formatter
    }()
}
