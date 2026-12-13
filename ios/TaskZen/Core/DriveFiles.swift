import Foundation
import Darwin

/// A user-picked folder in Files. Its projects/ directory has the exact
/// layout used by todo --config. No account credentials or private containers.
struct DriveFiles: Sendable {
    var book = Book()
    private(set) var hasDirectory = false
    var originals: [String: Data] = [:]
    private static let fm = FileManager.default

    static func read(at root: URL) throws -> Self {
        let directory = root.appendingPathComponent("projects", isDirectory: true)
        var result = DriveFiles()
        let top = try fm.contentsOfDirectory(at: root, includingPropertiesForKeys: nil, options: [.skipsHiddenFiles])
        guard fm.fileExists(atPath: directory.path) else {
            if !top.isEmpty || root.lastPathComponent == "projects" {
                throw ZenError("Choose an empty folder or the folder that contains projects, one level above the Markdown files.")
            }
            return result
        }
        guard try directory.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey]).isDirectory == true,
              try directory.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw ZenError("The projects folder must be a regular directory.")
        }
        result.hasDirectory = true
        let keys: Set<URLResourceKey> = [.isRegularFileKey, .isSymbolicLinkKey, .contentModificationDateKey,
                                         .ubiquitousItemDownloadingStatusKey, .ubiquitousItemHasUnresolvedConflictsKey]
        let files = try fm.contentsOfDirectory(at: directory, includingPropertiesForKeys: Array(keys))
        for file in files.sorted(by: { $0.lastPathComponent < $1.lastPathComponent }) {
            if file.lastPathComponent.hasSuffix(".md.icloud") {
                try? fm.startDownloadingUbiquitousItem(at: file)
                throw ZenError("A project is downloading. In Files, choose Keep Downloaded for this folder and retry.")
            }
            guard file.pathExtension.lowercased() == "md" else { continue }
            let info = try file.resourceValues(forKeys: keys)
            guard file.pathExtension == "md", info.isRegularFile == true, info.isSymbolicLink != true else {
                throw ZenError("Check \(file.lastPathComponent). Only regular .md files can be synced.")
            }
            if info.ubiquitousItemHasUnresolvedConflicts == true {
                throw ZenError("Resolve conflicting versions of \(file.lastPathComponent) in Files, then retry.")
            }
            if let status = info.ubiquitousItemDownloadingStatus, status != .current {
                try? fm.startDownloadingUbiquitousItem(at: file)
                throw ZenError("Waiting for the latest copy of \(file.lastPathComponent). Retry after it downloads.")
            }
            let name = file.deletingPathExtension().lastPathComponent
            let data = try Data(contentsOf: file)
            guard let source = String(data: data, encoding: .utf8), !source.trimmed.isEmpty else {
                throw ZenError("\(name).md is empty or unreadable. Sync paused to protect your tasks.")
            }
            let (page, tasks) = try Markdown.read(source, project: name, fallback: info.contentModificationDate ?? .distantPast)
            try result.book.ingest(page, rows: tasks)
            result.originals[name] = data
        }
        _ = try result.book.validated()
        return result
    }

    /// The local CLI uses flock on this same file. File coordination handles
    /// Files providers, the byte comparison also catches uncoordinated edits.
    func apply(_ plan: DrivePlan, at root: URL) throws {
        guard plan.issues.isEmpty else { throw ZenError("Review the conflicting changes first.") }
        guard !plan.updates.isEmpty || !hasDirectory else { return }
        let lock = root.appendingPathComponent(".write.lock")
        let fd = open(lock.path, O_CREAT | O_RDWR | O_NOFOLLOW, 0o600)
        guard fd >= 0 else { throw ZenError("This folder isn’t writable. Choose a folder where you can save files.") }
        defer { close(fd) }
        guard flock(fd, LOCK_EX | LOCK_NB) == 0 else { throw ZenError("Another editor is saving this workspace. Retry shortly.") }
        defer { flock(fd, LOCK_UN) }
        let fresh = try Self.read(at: root)
        guard fresh.originals == originals else {
            throw ZenError("The folder changed during sync. Refresh to review the latest version.")
        }
        let folder = root.appendingPathComponent("projects", isDirectory: true)
        if !Self.fm.fileExists(atPath: folder.path) {
            try Self.fm.createDirectory(at: folder, withIntermediateDirectories: false)
        }
        var written = [String]()
        do {
            for name in plan.updates.keys.sorted() {
                let target = folder.appendingPathComponent(try name.checkedProject() + ".md")
                let data = plan.updates[name]!
                if let old = originals[name] {
                    guard try Data(contentsOf: target) == old else { throw ZenError("A project changed. Please refresh.") }
                    try data.write(to: target, options: .atomic)
                } else {
                    try data.write(to: target, options: .withoutOverwriting)
                }
                written.append(name)
            }
        } catch {
            for name in written.reversed() {
                let target = folder.appendingPathComponent(name + ".md")
                // Never roll back somebody else's concurrent edit.
                if (try? Data(contentsOf: target)) == plan.updates[name] {
                    if let data = originals[name] { try? data.write(to: target, options: .atomic) }
                    else { try? Self.fm.removeItem(at: target) }
                }
            }
            throw error
        }
    }
}

struct DriveConnection: Codable, Equatable, Sendable {
    var bookmark: Data
    var folder: String
    var baseline: Book = Book()
    var lastSync: Date?

    static func make(for url: URL) throws -> Self {
        let started = url.startAccessingSecurityScopedResource()
        defer { if started { url.stopAccessingSecurityScopedResource() } }
        return Self(bookmark: try url.bookmarkData(options: .minimalBookmark, includingResourceValuesForKeys: nil,
                                                    relativeTo: nil), folder: url.lastPathComponent)
    }

    // Call outside the main actor. Scope every open, including error paths.
    func coordinated<T>(write: Bool, _ body: (URL) throws -> T) throws -> T {
        var stale = false
        let url = try URL(resolvingBookmarkData: bookmark, options: [.withoutUI], relativeTo: nil, bookmarkDataIsStale: &stale)
        guard !stale else { throw ZenError("The folder bookmark expired. Select the folder again in Sync.") }
        let started = url.startAccessingSecurityScopedResource()
        defer { if started { url.stopAccessingSecurityScopedResource() } }
        var coordinationError: NSError?
        var result: Result<T, Error>?
        let coordinator = NSFileCoordinator()
        if write {
            coordinator.coordinate(writingItemAt: url, options: .forMerging, error: &coordinationError) { safe in
                result = Result { try body(safe) }
            }
        } else {
            coordinator.coordinate(readingItemAt: url, options: .withoutChanges, error: &coordinationError) { safe in
                result = Result { try body(safe) }
            }
        }
        if let coordinationError { throw coordinationError }
        guard let result else { throw ZenError("The folder couldn’t be opened. Reconnect it in Sync.") }
        return try result.get()
    }
}
