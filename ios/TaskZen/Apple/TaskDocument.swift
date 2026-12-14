import SwiftUI
import UniformTypeIdentifiers

extension TaskFileFormat {
    var contentType: UTType {
        switch self {
        case .csv: return .commaSeparatedText
        case .json: return .json
        case .text: return .plainText
        case .markdown, .calendar: return UTType(filenameExtension: rawValue) ?? .plainText
        }
    }
}

struct TaskDocument: FileDocument {
    static let readableContentTypes = TaskFileFormat.allCases.map(\.contentType) + [.tabSeparatedText]
    let data: Data

    init(_ data: Data) { self.data = data }

    init(configuration: ReadConfiguration) throws {
        guard let content = configuration.file.regularFileContents else { throw CocoaError(.fileReadCorruptFile) }
        data = content
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }

    // Read one snapshot, then release the security scope before decoding.
    // A file picker grant never creates a persistent sync bookmark.
    static func readFile(_ url: URL) throws -> Data {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        // A coordinator can resolve a link before it calls the reader.
        guard url.isFileURL, try url.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw ZenError("Choose the original task file instead of a link.")
        }
        var issue: NSError?
        var result: Result<Data, Error>?
        NSFileCoordinator().coordinate(readingItemAt: url, options: .withoutChanges, error: &issue) { file in
            result = Result {
                let info = try file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey])
                guard info.isRegularFile == true && info.isSymbolicLink != true else {
                    throw ZenError("Choose a single task file.")
                }
                guard (info.fileSize ?? 0) <= TaskTransfer.byteLimit else { throw TaskTransfer.tooLarge }
                let handle = try FileHandle(forReadingFrom: file)
                defer { try? handle.close() }
                var buffer = Data()
                while let part = try handle.read(upToCount: 64 * 1024), !part.isEmpty {
                    guard buffer.count + part.count <= TaskTransfer.byteLimit else { throw TaskTransfer.tooLarge }
                    buffer.append(part)
                }
                return buffer
            }
        }
        if let issue { throw issue }
        guard let result else { throw ZenError("Couldn’t open the file. Download it in Files and try again.") }
        return try result.get()
    }
}
