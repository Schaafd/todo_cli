import Foundation

enum TaskCSV {
    // Start with the CLI's columns so data can travel through the same
    // spreadsheet templates. Dates stay calendar days and times stay local.
    private static let columns = [
        "id", "text", "completed", "project", "priority", "status", "tags", "context", "assignees",
        "due_date", "created", "description", "effort", "energy_level", "time_estimate", "time_spent",
        "progress", "pinned", "waiting_for", "url", "due_time", "reminder_minutes", "completed_date",
        "modified", "archived", "notes", "parent_id", "depends_on", "start_date", "scheduled_date",
        "defer_until", "location", "stakeholders", "recurrence", "taskzen_csv"
    ]
    private static let triggers = CharacterSet(charactersIn: "=+-@＝＋－＠")

    private static func quote(_ field: String) -> String {
        var value = field
        // Guard spreadsheet formula prefixes, including ones hidden by
        // whitespace. Escape an existing tab as well for a reversible file.
        if value.hasPrefix("\t") || value.first?.isNewline == true ||
            value.trimmed.unicodeScalars.first.map(triggers.contains) == true {
            value = "\t" + value
        }
        return "\"" + value.replacingOccurrences(of: "\"", with: "\"\"") + "\""
    }

    static func write(_ rows: [Item]) throws -> Data {
        var result = Data((columns.joined(separator: ",") + "\r\n").utf8)
        for row in rows {
            var values = TaskTransfer.fields(of: row)
            values["due_date"] = row.due.map(Value.text)
            values["due_time"] = row.clock.map(Value.text)
            values["reminder_minutes"] = row.alertLead.map { .int($0.rawValue) }
            values["depends_on"] = .text(row.requirements.map(String.init).joined(separator: ";"))
            values["taskzen_csv"] = .int(1)
            let line = try columns.map { name -> String in
                switch values[name] {
                case let .text(text): return quote(text)
                case let .flag(flag): return flag ? "true" : "false"
                case let .number(n): return NSDecimalNumber(decimal: n).stringValue
                case let .list(list):
                    let words = list.compactMap(\.string)
                    if (name == "notes" && words.count != 1) ||
                        words.contains(where: { $0.contains(",") || $0.contains(";") || $0.hasPrefix("[") || $0 != $0.trimmed }) {
                        return quote(String(decoding: try JSONEncoder().encode(words), as: UTF8.self))
                    }
                    return quote(words.joined(separator: ";"))
                default: return ""
                }
            }.joined(separator: ",") + "\r\n"
            result.append(contentsOf: line.utf8)
            guard result.count <= TaskTransfer.byteLimit else { throw TaskTransfer.tooLarge }
        }
        return result
    }

    static func read(_ source: String, tabSeparated: Bool, now: Date) throws -> [Item] {
        let headerLine = source.prefix { !$0.isNewline }
        let separator: Character = tabSeparated || headerLine.contains("\t") ? "\t" :
            (!headerLine.contains(",") && headerLine.contains(";") ? ";" : ",")
        var headers: [String] = []
        var records: [[String: Value]] = []
        var row: [String] = []
        var field = ""
        var quoted = false
        var justClosed = false

        func finishField() throws {
            guard row.count < 256 else { throw ZenError("Choose a spreadsheet with at most 256 columns.") }
            row.append(field)
            field = ""
            justClosed = false
        }
        func finishRow() throws {
            try finishField()
            defer { row.removeAll(keepingCapacity: true) }
            if row.allSatisfy({ $0.trimmed.isEmpty }) { return }
            if headers.isEmpty {
                headers = row.map(TaskFields.header)
                guard headers.contains("text") else { throw ZenError("Start the CSV with a title or text column heading.") }
                guard !headers.contains(""), Set(headers).count == headers.count else {
                    throw ZenError("Give each CSV column its own nonempty heading.")
                }
                return
            }
            guard headers.count == row.count else {
                throw ZenError("Task \(records.count + 1) · Expected \(headers.count) columns. Check the commas and quotes.")
            }
            guard records.count < TaskTransfer.rowLimit else { throw TaskTransfer.tooLarge }
            let ours = headers.firstIndex(of: "taskzen_csv").map { row[$0] == "1" } == true
            var record: [String: Value] = [:]
            for (name, cell) in zip(headers, row) where !cell.isEmpty {
                let raw = ours && cell.hasPrefix("\t") ? String(cell.dropFirst()) : cell
                record[name] = .text(raw)
            }
            records.append(record)
        }

        // Swift treats CRLF as one Character. Keep embedded newlines in
        // quoted descriptions verbatim and reject malformed cells atomically.
        for ch in source {
            if quoted {
                if ch == "\"" { quoted = false; justClosed = true }
                else { field.append(ch) }
            } else if ch == separator { try finishField() }
            else if ch.isNewline { try finishRow() }
            else if ch == "\"" && justClosed {
                field.append(ch)
                justClosed = false
                quoted = true
            } else if ch == "\"" && field.isEmpty { quoted = true }
            else {
                guard !justClosed && ch != "\"" else {
                    throw ZenError("Check quotation marks near task \(records.count + 1).")
                }
                field.append(ch)
            }
        }
        guard !quoted else { throw ZenError("Close the last quoted cell in the CSV.") }
        if !field.isEmpty || !row.isEmpty || justClosed { try finishRow() }
        return try TaskFields.parse(records, now: now)
    }
}
