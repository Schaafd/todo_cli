import XCTest
import AVFAudio
import AuthenticationServices
import AppIntents
import Metal
import EventKit
import UIKit
import SwiftUI
#if targetEnvironment(simulator)
import StoreKitTest
import StoreKit
#endif
@testable import TaskZen

private actor MemoryProfileStore: ProfileStorage {
    private var value: ProfileRecord?
    func read() -> ProfileRecord? { value }
    func write(_ entry: ProfileRecord?) { value = entry }
}

private actor TestIndex: TaskIndexing {
    private(set) var records: [String: SearchRecord] = [:]
    func update(_ book: Book?, rebuild: Bool) async -> Int {
        await Task.yield()
        records = book.map(SearchRecord.catalog) ?? [:]
        return records.count
    }
}

@MainActor
private final class TestSongPlayer: SongPlayer {
    var changed: ((SongPlayback) -> Void)?
    var state: SongPlayback = .stopped
    var authorized = true
    var ids: [UInt64] = []
    var plays = 0
    var hold = false
    var pending: CheckedContinuation<Void, Never>?
    func prepare(_ ids: [UInt64]) async throws {
        self.ids = ids
        if hold { await withCheckedContinuation { pending = $0 } }
    }
    func play() {
        plays += 1
        if case .paused(let id) = state { update(.playing(id)) }
        else if let id = ids.first { update(.playing(id)) }
    }
    func pause() { if case .playing(let id) = state { update(.paused(id)) } }
    func stop() { state = .stopped }
    func update(_ next: SongPlayback) { state = next; changed?(next) }
}

final class AppleTests: XCTestCase {
    @MainActor
    func testPersonalQueueContainsOnlyPicksAndCancelsStalePlayback() async throws {
        let player = TestSongPlayer()
        let sound = Sound(player: player)
        let first = try XCTUnwrap(SavedSong(libraryID: 4, title: "Water", artist: "Bay"))
        let second = try XCTUnwrap(SavedSong(libraryID: 7, title: "Sky", artist: nil))
        let link = try SavedSong(link: "spotify:track:abcdefghijklmnopqrstuv", title: "Open")
        let songs = [first, link, second]
        let mix = Soundscape()
        sound.listen(to: link, among: songs, mix: mix)
        sound.listen(to: first, among: [second], mix: mix)
        XCTAssertNil(sound.song)
        XCTAssertTrue(player.ids.isEmpty)
        sound.listen(to: second, among: songs, mix: mix)
        for _ in 0..<100 where !sound.songPlaying { try await Task.sleep(for: .milliseconds(20)) }
        XCTAssertEqual(player.ids, [7, 4])
        XCTAssertEqual(sound.song, second)
        XCTAssertTrue(sound.listening)
        XCTAssertFalse(sound.engaged)
        sound.toggleListening(.grove, mix: mix)
        XCTAssertEqual(player.state, .paused(7))
        XCTAssertFalse(sound.listening)
        sound.toggleListening(.grove, mix: mix)
        XCTAssertEqual(player.state, .playing(7))
        player.update(.playing(4))
        XCTAssertEqual(sound.song, first)
        sound.enterBackground()
        XCTAssertEqual(player.state, .paused(4))
        player.authorized = false
        sound.foreground()
        XCTAssertNil(sound.song)
        XCTAssertEqual(player.state, .stopped)

        player.authorized = true
        player.hold = true
        sound.listen(to: first, among: songs, mix: mix)
        for _ in 0..<100 where player.pending == nil { try await Task.sleep(for: .milliseconds(20)) }
        XCTAssertNotNil(player.pending)
        XCTAssertTrue(sound.songLoading)
        sound.reconcileSongs([second])
        player.pending?.resume()
        player.pending = nil
        try await Task.sleep(for: .milliseconds(50))
        XCTAssertEqual(player.plays, 2)
        XCTAssertNil(sound.song)
        XCTAssertFalse(sound.listening)

        player.hold = false
        sound.listen(to: first, among: songs, mix: mix)
        for _ in 0..<100 where !sound.songPlaying { try await Task.sleep(for: .milliseconds(20)) }
        XCTAssertTrue(sound.songPlaying)
        sound.play(.grove, mix: mix)
        XCTAssertEqual(player.state, .stopped)
        XCTAssertNil(sound.song)
        sound.stop()
        XCTAssertNotNil(Bundle.main.object(forInfoDictionaryKey: "NSAppleMusicUsageDescription"))
    }

    @MainActor
    func testTaskFilesPreviewIsPrivateAndImportIsOneUndo() async throws {
        let folder = try scratch()
        var sample = Vault()
        sample.preferences.chime = false
        try sample.book.save(Item("Pick up film", id: 8, project: "Travel"))
        let library = Library(preview: sample)
        let file = folder.appendingPathComponent("trip.csv")
        let input = "id,text,project,parent_id\n8,Pick up film,travel,\n3,Look for a cabin,Travel,\n4,Reserve,Travel,3"
        try Data(input.utf8).write(to: file, options: .atomic)
        let data = try TaskDocument.readFile(file)
        let rows = try TaskTransfer.read(data, filename: file.lastPathComponent)
        let plan = try TaskImport(rows, in: library.book, revision: library.revision)
        XCTAssertEqual(plan.duplicates, 1)
        XCTAssertEqual(plan.rows.map(\.id), [9, 10])
        XCTAssertEqual(plan.rows.last?.parent, 9)
        XCTAssertEqual(library.book, sample.book)
        XCTAssertEqual(library.vault.history.count, 0)
        let imported = await library.importTasks(plan)
        XCTAssertTrue(imported)
        XCTAssertEqual(library.book.items.count, 3)
        XCTAssertEqual(library.vault.history.count, 1)
        XCTAssertThrowsError(try TaskDocument.readFile(folder))
        XCTAssertEqual(try Data(contentsOf: file), data)
        for type in TaskFileFormat.allCases {
            XCTAssertTrue(TaskDocument.writableContentTypes.contains(type.contentType))
            let encoded = try TaskTransfer.encode(Array(library.book.items.values), as: type)
            XCTAssertFalse(encoded.isEmpty)
        }
        let link = folder.appendingPathComponent("linked.csv")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: file)
        XCTAssertThrowsError(try TaskDocument.readFile(link))
        library.undo()
        XCTAssertEqual(library.book.items, sample.book.items)
    }

    @MainActor
    func testImportWriteFailureAndStaleReviewNeverChangeTheBook() async throws {
        let root = try scratch()
        let folder = root.appendingPathComponent("Local")
        let disk = VaultDisk(directory: folder)
        let library = Library(disk: disk)
        library.setActive(false)
        let plan = try TaskImport([Item("Take a walk", id: 8, project: "trip")],
                                  in: library.book, revision: library.revision)
        try Data("busy".utf8).write(to: folder)
        let failed = await library.importTasks(plan)
        XCTAssertFalse(failed)
        XCTAssertNotNil(library.error)
        XCTAssertFalse(library.working)
        XCTAssertTrue(library.book.items.isEmpty && library.vault.history.isEmpty)
        XCTAssertEqual(try Data(contentsOf: folder), Data("busy".utf8))
        try FileManager.default.removeItem(at: folder)
        library.error = nil
        let imported = await library.importTasks(plan)
        XCTAssertTrue(imported)
        let stored = try disk.load()
        XCTAssertEqual(stored, library.vault)
        XCTAssertEqual(stored.history.count, 1)
        XCTAssertEqual(stored.book.items[1]?.title, "Take a walk")
        let stale = await library.importTasks(plan)
        XCTAssertFalse(stale)
        XCTAssertEqual(try disk.load(), stored)
        XCTAssertFalse(library.working)
        library.error = nil
        library.undo()
        XCTAssertTrue(try disk.load().book.items.isEmpty)
    }

    @MainActor
    func testCheckOffCommitsImmediatelyButOnlyTheRowLingers() async throws {
        var preview = Vault()
        preview.preferences.chime = false
        preview.preferences.haptics = false
        preview.preferences.lastLens = .today
        preview.preferences.order = .id
        for id in 1...3 {
            try preview.book.save(Capture.parse("Step \(id) due today", id: id, project: "inbox"))
        }
        let library = Library(preview: preview)
        let desk = Desk(library)
        desk.toggle(try library.book.item(1))
        desk.toggle(try library.book.item(2))
        XCTAssertEqual(desk.agenda.rows.map(\.id), [3])
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [1, 2, 3])
        XCTAssertEqual(desk.agenda.completedToday, 2)
        XCTAssertTrue(desk.isFinishing(try library.book.item(1)))
        library.undo()
        XCTAssertTrue(try library.book.item(2).open)
        XCTAssertEqual(desk.presentedRows(desk.agenda).filter(\.done).map(\.id), [1])
        desk.toggle(try library.book.item(1))
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [1, 2, 3])
        desk.toggle(try library.book.item(1))
        desk.choose(.pinned)
        XCTAssertTrue(desk.presentedRows(desk.agenda).isEmpty)
        desk.choose(.today)
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [2, 3])
        desk.reduceMotion = true
        desk.toggle(try library.book.item(3))
        XCTAssertNil(desk.pulse)
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [2, 3])
        try await Task.sleep(for: .milliseconds(1_550))
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [2])
        library.preference(\.keepCompletedToday, true)
        XCTAssertEqual(desk.agenda.rows.map(\.id), [1, 2, 3])
        desk.toggle(try library.book.item(2))
        XCTAssertEqual(desk.presentedRows(desk.agenda).map(\.id), [1, 2, 3])
        XCTAssertEqual(desk.agenda.listTotal, 3)
        XCTAssertEqual(desk.agenda.listProgress, 1)
        desk.toggleBoard()
        XCTAssertTrue(desk.board)
        desk.toggle(try library.book.item(3))
        desk.toggle(try library.book.item(3))
        XCTAssertEqual(desk.presentedRows(desk.agenda, column: .pending).map(\.id), [3])
        XCTAssertEqual(desk.presentedRows(desk.agenda, column: .completed).map(\.id), [1, 2])
        desk.clearFinishes()
        XCTAssertEqual(desk.presentedRows(desk.agenda, column: .completed).map(\.id), [1, 2, 3])
    }

    @MainActor
    func testShortcutsUseOneWorkspaceAndCompleteOnlyOnce() async throws {
        var preview = Vault()
        preview.preferences.chime = false
        preview.preferences.haptics = false
        let library = Library(preview: preview)
        let desk = Desk(library)
        let original = ZenActions.active
        ZenActions.active = desk
        defer { ZenActions.active = original }
        XCTAssertEqual(ZenShortcuts.appShortcuts.count, 7)
        XCTAssertEqual(Set(ZenList.allCases.map(\.lens)), Set(Lens.allCases))
        let add = AddZenTask()
        add.text = "Pay all my bills tomorrow at 4 pm #home"
        _ = try await add.perform()
        let item = try XCTUnwrap(library.book.items[1])
        XCTAssertEqual(item.project, "home")
        XCTAssertEqual(item.due, Day.shift(1))
        XCTAssertEqual(item.clock, "16:00")
        XCTAssertEqual(item.alertLead, .onTime)
        let query = try await ZenTaskQuery().entities(matching: "bills")
        XCTAssertEqual(query.map(\.id), [item.shortcutID])
        let project = OpenZenProject()
        project.target = ZenProjectEntity(id: "home")
        _ = try await project.perform()
        XCTAssertEqual(desk.project, "home")
        let search = SearchZenTasks()
        search.query = "bills"
        _ = try await search.perform()
        XCTAssertEqual(desk.agenda.rows.map(\.id), [item.id])
        let complete = CompleteZenTask()
        complete.task = try XCTUnwrap(query.first)
        _ = try await complete.perform()
        _ = try await complete.perform()
        XCTAssertTrue(library.book.items[1]?.done == true)
        library.undo()
        XCTAssertTrue(library.book.items[1]?.open == true)
        let open = OpenZenTask()
        open.target = ZenTaskEntity(item)
        _ = try await open.perform()
        XCTAssertEqual(desk.selection, item.id)
        let panel = desk.panel?.id
        XCTAssertNotNil(panel)
        XCTAssertThrowsError(try ZenActions.complete(item.shortcutID, in: desk))
        XCTAssertEqual(desk.panel?.id, panel)
        XCTAssertThrowsError(try ZenActions.open("task.1.reused", in: desk))
        desk.panel = nil
        let list = ShowZenList()
        list.list = .week
        _ = try await list.perform()
        XCTAssertEqual(desk.lens, .week)
        let focus = FocusZen()
        focus.minutes = 15
        focus.task = ZenTaskEntity(item)
        _ = try await focus.perform()
        XCTAssertEqual(library.vault.session?.taskID, 1)
        XCTAssertEqual(library.vault.session?.planned, 15 * 60)
    }

    @MainActor
    func testSpotlightContinuationsRespectOptOutAndClosedItems() async throws {
        let library = Library(preview: Vault())
        let desk = Desk(library)
        let task = try ZenActions.add("Order jasmine tea #studio", project: nil, in: desk)
        let ignored = try await ZenActions.search("jasmine", in: desk, fromSpotlight: true)
        XCTAssertTrue(ignored.isEmpty)
        XCTAssertThrowsError(try ZenActions.open(task.shortcutID, in: desk, fromSpotlight: true))
        library.preference(\.spotlight, true)
        let matches = try await ZenActions.search("jasmine", in: desk, fromSpotlight: true)
        XCTAssertEqual(matches.map(\.id), [task.id])
        XCTAssertEqual(desk.query, "jasmine")
        try ZenActions.open(task.shortcutID, in: desk, fromSpotlight: true)
        XCTAssertNotNil(desk.panel)
        desk.panel = nil
        XCTAssertTrue(library.edit("Completed", { try $0.toggle(task.id) }))
        XCTAssertThrowsError(try ZenActions.open(task.shortcutID, in: desk, fromSpotlight: true))
    }

    @MainActor
    func testPrivateSearchOptInEditUndoAndDeletionDuringUpdate() async throws {
        let library = Library(preview: Vault())
        let index = library.searchIndex
        let writer = TestIndex()
        index.start(library.vault, writer: writer)
        XCTAssertTrue(library.edit("Add") { try $0.save(Item("Read proofs", id: 1)) })
        while index.working { await Task.yield() }
        XCTAssertEqual(index.count, 0)
        library.preference(\.spotlight, true)
        while index.working { await Task.yield() }
        XCTAssertEqual(index.count, 1)
        XCTAssertTrue(library.edit("Done") { try $0.toggle(1) })
        while index.working { await Task.yield() }
        XCTAssertEqual(index.count, 0)
        library.undo()
        while index.working { await Task.yield() }
        XCTAssertEqual(index.count, 1)
        XCTAssertTrue(library.edit("New") { try $0.save(Item("Send cover", id: 2)) })
        library.preference(\.spotlight, false)
        while index.working { await Task.yield() }
        let results = await writer.records
        XCTAssertTrue(results.isEmpty)
        XCTAssertEqual(index.count, 0)
    }

    @MainActor
    func testAppleProfileIsLocalOptionalAndBoundToTheCorrectUser() async throws {
        let storage = MemoryProfileStore()
        let apple = ASAuthorizationAppleIDProvider()
        let account = AppleAccount(enabled: true, storage: storage) { _ in .authorized }
        let invalid = apple.createRequest()
        account.prepare(invalid)
        XCTAssertNotNil(invalid.state)
        XCTAssertTrue(invalid.requestedScopes?.isEmpty ?? true)
        await account.accept(subject: "first", state: "mismatched")
        await account.accept(subject: "first", state: invalid.state)
        XCTAssertNil(account.profile, "Reject both a state mismatch and a replay.")
        XCTAssertFalse(account.hasSavedProfile)
        let request = apple.createRequest()
        account.prepare(request)
        await account.accept(subject: "first", state: request.state)
        XCTAssertEqual(account.profile, Profile())
        await account.update(Profile(name: "  Sea\n  Glass ", home: .pinned))
        let profile = Profile(name: "Sea Glass", home: .pinned)
        XCTAssertEqual(account.profile, profile)
        let restarted = AppleAccount(enabled: true, storage: storage) { _ in .authorized }
        await restarted.refresh()
        XCTAssertEqual(restarted.profile, profile)
        await restarted.signOut()
        await restarted.refresh()
        XCTAssertNil(restarted.profile)
        let cached = await storage.read()
        XCTAssertNil(cached?.subject)
        XCTAssertEqual(cached?.profile, profile)
        let returning = apple.createRequest()
        restarted.prepare(returning)
        await restarted.accept(subject: "first", state: returning.state)
        XCTAssertEqual(restarted.profile, profile)
        await restarted.signOut()
        let different = apple.createRequest()
        restarted.prepare(different)
        await restarted.accept(subject: "second", state: different.state)
        XCTAssertEqual(restarted.profile, Profile())
        await restarted.remove()
        let removed = await storage.read()
        XCTAssertNil(removed)
        XCTAssertFalse(restarted.hasSavedProfile)
    }

    @MainActor
    func testAppleProfileVerificationOfflineRevocationAndPreviewIsolation() async {
        let storage = MemoryProfileStore()
        let saved = ProfileRecord(subject: "example", saved: nil)
        await storage.write(saved)
        let preview = AppleAccount(enabled: false, storage: storage) { _ in .authorized }
        await preview.refresh()
        await preview.remove(revoked: true)
        XCTAssertNil(preview.profile)
        let offline = AppleAccount(enabled: true, storage: storage) { _ in throw URLError(.notConnectedToInternet) }
        await offline.refresh()
        XCTAssertNil(offline.profile)
        XCTAssertNotNil(offline.message)
        let retained = await storage.read()
        XCTAssertEqual(retained, saved)
        let revoked = AppleAccount(enabled: true, storage: storage) { _ in .revoked }
        await revoked.refresh()
        XCTAssertNil(revoked.profile)
        let empty = await storage.read()
        XCTAssertNil(empty)
        let request = ASAuthorizationAppleIDProvider().createRequest()
        revoked.prepare(request)
        await revoked.remove(revoked: true)
        await revoked.accept(subject: "example", state: request.state)
        XCTAssertFalse(revoked.hasSavedProfile)
    }

    @MainActor
    func testPrivateKeychainRoundTrip() async throws {
        let storage = ProfileKeychain(service: "com.schaafd.TaskZenTests." + UUID().uuidString)
        addTeardownBlock { try await storage.write(nil) }
        let record = ProfileRecord(subject: "fixture", saved: nil)
        try await storage.write(record)
        let restored = try await storage.read()
        XCTAssertEqual(restored, record)
        var signedOut = record
        signedOut.subject = nil
        try await storage.write(signedOut)
        let preserved = try await storage.read()
        XCTAssertEqual(preserved, signedOut)
        try await storage.write(nil)
        let deleted = try await storage.read()
        XCTAssertNil(deleted)
    }

    private func scratch() throws -> URL {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        addTeardownBlock { try? FileManager.default.removeItem(at: root) }
        return root
    }

    @MainActor
    func testOfflineFilesReviewRestoreAndExternalEdit() async throws {
        let temp = try scratch()
        let folder = temp.appendingPathComponent("Drive", isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        let disk = VaultDisk(directory: temp.appendingPathComponent("Local"))
        let library = Library(disk: disk)
        library.setActive(false)
        XCTAssertTrue(library.edit("Add") { try $0.save(Item("Match the light", id: 1, project: "studio")) })
        await library.connectFolder(folder)
        let proposal = try XCTUnwrap(library.review, library.syncProblem ?? "Missing Drive preview")
        XCTAssertEqual(proposal.sent, 1)
        XCTAssertEqual(proposal.changes.map(\.direction), ["Send"])
        XCTAssertTrue(try DriveFiles.read(at: folder).originals.isEmpty)
        await library.confirm([:])
        XCTAssertNil(library.syncProblem)
        let page = folder.appendingPathComponent("projects/studio.md")
        let original = try String(contentsOf: page, encoding: .utf8)
        try original.replacingOccurrences(of: "Match the light", with: "Choose a lens")
            .write(to: page, atomically: true, encoding: .utf8)
        let restored = Library(disk: disk)
        restored.setActive(false)
        XCTAssertTrue(restored.connected)
        await restored.sync()
        XCTAssertNil(restored.syncProblem)
        XCTAssertEqual(restored.book.items[1]?.title, "Choose a lens")
        XCTAssertTrue(restored.edit("Complete") { try $0.toggle(1) })
        await restored.sync()
        XCTAssertEqual(try DriveFiles.read(at: folder).book.items[1]?.done, true)
        let updated = try String(contentsOf: page, encoding: .utf8)
        try updated.replacingOccurrences(of: "Choose a lens", with: "Pack the tripod")
            .write(to: page, atomically: true, encoding: .utf8)
        XCTAssertTrue(restored.edit("Rename") { book in
            var item = try book.item(1)
            item.title = "Pack the bag"
            try book.save(item)
        })
        await restored.sync()
        XCTAssertEqual(restored.review?.issues.map(\.id), [1])
        XCTAssertEqual(try DriveFiles.read(at: folder).book.items[1]?.title, "Pack the tripod")
        await restored.confirm([1: .here])
        XCTAssertNil(restored.syncProblem)
        XCTAssertEqual(try DriveFiles.read(at: folder).book.items[1]?.title, "Pack the bag")
        restored.saveSnapshot()
        XCTAssertTrue(restored.edit("Reopen") { try $0.toggle(1) })
        restored.restore(previous: false)
        XCTAssertFalse(restored.connected)
        XCTAssertEqual(restored.book.items[1]?.done, true)
    }

    @MainActor
    func testSamplesCannotConnectToExternalData() async throws {
        let folder = try scratch()
        let library = Library(preview: Vault())
        XCTAssertTrue(library.edit("Sample") { try $0.save(Item("Practice", id: 1)) })
        await library.connectFolder(folder)
        XCTAssertNotNil(library.syncProblem)
        XCTAssertNil(library.review)
        XCTAssertFalse(library.connected)
        XCTAssertTrue(try FileManager.default.contentsOfDirectory(atPath: folder.path).isEmpty)
    }

    @MainActor
    func testAssetsInTheAppBundle() throws {
        XCTAssertNotNil(Bundle.main.url(forResource: "default", withExtension: "metallib"))
        if let device = MTLCreateSystemDefaultDevice() {
            let shaders = try device.makeDefaultLibrary(bundle: .main)
            XCTAssertTrue(shaders.functionNames.contains("zenPortal"), "Missing the portal shader")
        }
        for scene in Sanctuary.allCases {
            if scene.photo {
                for suffix in scene.premium ? [".jpg"] : [".jpg", "Wide.jpg"] {
                    let art = try XCTUnwrap(UIImage(named: scene.rawValue + suffix))
                    XCTAssertGreaterThanOrEqual(art.size.width * art.scale, 850)
                }
            }
            let song = try AVAudioPlayer(contentsOf: XCTUnwrap(Bundle.main.url(forResource: scene.music.rawValue, withExtension: "m4a")))
            XCTAssertGreaterThan(song.duration, 60)
        }
        var tracks = Set(Score.allCases.compactMap { $0.asset(in: .tarn) })
        tracks.formUnion(Nature.allCases.compactMap(\.asset))
        XCTAssertEqual(tracks.count, 16)
        for name in tracks { try assertAudible(name, "m4a", duration: 25...320) }
        for chime in Chime.allCases { try assertAudible(chime.rawValue, "wav", duration: 0.3...6) }
    }

    private func assertAudible(_ name: String, _ ext: String, duration: ClosedRange<Double>) throws {
        let url = try XCTUnwrap(Bundle.main.url(forResource: name, withExtension: ext), "Missing \(name)")
        let file = try AVAudioFile(forReading: url)
        let format = file.processingFormat
        XCTAssertTrue(duration.contains(Double(file.length) / format.sampleRate), name)
        let buffer = try XCTUnwrap(AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(format.sampleRate)))
        try file.read(into: buffer)
        let first = try XCTUnwrap(buffer.floatChannelData?[0])
        let samples = UnsafeBufferPointer(start: first, count: Int(buffer.frameLength))
        let energy = samples.reduce(Float(0)) { $0 + $1 * $1 }
        XCTAssertGreaterThan(energy / Float(samples.count), 0.00001, "\(name) has a silent lead-in.")
    }

    @MainActor
    func testAudibleSessionMixPauseStaleRequestAndChime() async throws {
        let audio = Playback()
        addTeardownBlock { await audio.pause(request: 100, reset: true) }
        var mix = Soundscape(score: .satie, nature: .rain)
        let started = try await audio.play(mix, scene: .grove, request: 1)
        XCTAssertTrue(started)
        XCTAssertEqual(AVAudioSession.sharedInstance().category, .playback)
        let music = await audio.isPlaying(.score)
        let rain = await audio.isPlaying(.nature)
        XCTAssertTrue(music && rain)
        try await Task.sleep(for: .milliseconds(350))
        let position = await audio.position(.score)
        XCTAssertGreaterThan(position, 0)
        mix.nature = .off
        try await audio.play(mix, scene: .tide, request: 2)
        let continued = await audio.position(.score)
        let removed = await audio.isPlaying(.nature)
        XCTAssertGreaterThanOrEqual(continued, position)
        XCTAssertFalse(removed)
        try await audio.ring(.drop, audible: false)
        XCTAssertEqual(AVAudioSession.sharedInstance().category, .playback)
        await audio.pause(request: 3)
        let stale = try await audio.play(mix, scene: .tide, request: 2)
        XCTAssertFalse(stale)
        let paused = await audio.isPlaying(.score)
        XCTAssertFalse(paused)
        try await audio.ring(.bowl, audible: false)
        XCTAssertEqual(AVAudioSession.sharedInstance().category, .ambient)
        try await audio.ring(.bloom, audible: true)
        XCTAssertEqual(AVAudioSession.sharedInstance().category, .playback)
    }

    @MainActor
    func testNavigationUsesPortalPreferencesAndRespectsReducedMotion() {
        let library = Library(preview: Vault())
        let desk = Desk(library)
        XCTAssertEqual(desk.pace, .natural)
        XCTAssertNotNil(desk.taskEditAnimation)
        library.preference(\.portalPace, .brisk)
        XCTAssertEqual(desk.pace, .brisk)
        library.preference(\.portalStyle, .vortex)
        desk.choose(.today)
        XCTAssertEqual(desk.previousScene, .tarn)
        XCTAssertNotEqual(desk.scene, desk.previousScene)
        let destination = desk.background(.week, project: nil)
        XCTAssertNotEqual(destination, desk.scene)
        XCTAssertNil(desk.taskEditAnimation)
        XCTAssertEqual(desk.reveal, 0)
        library.preference(\.portalReveal, .after)
        XCTAssertEqual(desk.revealStyle, .after)
        desk.choose(.week)
        XCTAssertEqual(desk.scene, destination)
        desk.endTransition()
        XCTAssertNotNil(desk.taskEditAnimation)
        library.preference(\.portalStyle, .off)
        desk.choose(.pinned)
        XCTAssertNil(desk.previousScene)
        XCTAssertEqual(desk.reveal, 1)
        XCTAssertNil(desk.taskEditAnimation)
        library.preference(\.portalStyle, .prism)
        desk.reduceMotion = true
        desk.toggleMode()
        XCTAssertNil(desk.previousScene)
        XCTAssertEqual(desk.motion, .off)
        XCTAssertNil(desk.taskEditAnimation)
        desk.reduceMotion = false
        desk.choose(.open)
        XCTAssertEqual(desk.motion, .prism)
        XCTAssertNotNil(desk.previousScene)
    }

    @MainActor
    func testTidalDropLeavesSpaceToFallAndCompletionInterruptsThePortal() throws {
        var vault = Vault()
        vault.preferences.portalStyle = .ripple
        vault.preferences.chime = false
        vault.preferences.haptics = false
        let desk = Desk(Library(preview: vault))
        desk.choose(.today, origin: UnitPoint(x: 0.8, y: 0.06))
        let first = desk.passage
        XCTAssertEqual(desk.lens, .today)
        XCTAssertEqual(desk.sceneOrigin, UnitPoint(x: 0.8, y: 0.32))
        XCTAssertEqual(desk.reveal, 0)
        desk.complete(at: CGPoint(x: 18, y: 320))
        XCTAssertNotNil(desk.pulse)
        XCTAssertNil(desk.previousScene)
        XCTAssertNil(desk.portalFrame)
        desk.playTransition(first)
        XCTAssertEqual(desk.reveal, 1)
        XCTAssertNotNil(desk.pulse)
        desk.choose(.pinned, origin: UnitPoint(x: 1, y: 1))
        XCTAssertNil(desk.pulse)
        XCTAssertEqual(desk.sceneOrigin, UnitPoint(x: 0.83, y: 0.65))
        XCTAssertEqual(PortalStyle.vortex.focalPoint(.topLeading), .topLeading)
    }

    @MainActor
    func testInterruptedPortalAndCompletionKeepTheLatestSelection() throws {
        var vault = Vault()
        vault.preferences.haptics = false
        vault.preferences.chime = false
        let desk = Desk(Library(preview: vault))
        desk.choose(.today)
        let stale = desk.passage
        desk.choose(.pinned)
        desk.playTransition(stale)
        XCTAssertEqual(desk.reveal, 0)
        XCTAssertEqual(desk.lens, .pinned)
        desk.endTransition()
        XCTAssertNil(desk.portalFrame)
        XCTAssertNil(desk.previousScene)
        XCTAssertEqual(desk.reveal, 1)
        desk.complete(at: CGPoint(x: 110, y: 80))
        let first = try XCTUnwrap(desk.pulse)
        XCTAssertEqual(first.origin(in: CGRect(x: 10, y: -20, width: 400, height: 200)), UnitPoint(x: 0.25, y: 0.5))
        XCTAssertEqual(first.origin(in: .zero), .center)
        XCTAssertTrue((1.0...1.6).contains(Pulse.duration))
        desk.complete()
        desk.playPulse(first.id)
        XCTAssertNotEqual(desk.pulse?.id, first.id)
        XCTAssertEqual(desk.pulse?.amount, 0)
        desk.choose(.open)
        XCTAssertNil(desk.pulse)
        desk.reduceMotion = true
        desk.complete()
        XCTAssertNil(desk.pulse)
    }

    @MainActor
    func testModeSwitchKeepsSelectionAndTaskState() throws {
        let library = Library(preview: Vault())
        let desk = Desk(library)
        XCTAssertTrue(desk.add(try desk.draft("Proof cover #studio due today [pin]")))
        desk.choose(.today)
        XCTAssertEqual(desk.selection, 1)
        desk.toggleMode()
        XCTAssertTrue(desk.terminal)
        desk.choose(.pinned, project: "studio")
        XCTAssertEqual(desk.agenda.rows.map(\.title), ["Proof cover"])
        desk.toggleMode()
        XCTAssertFalse(desk.terminal)
        XCTAssertEqual(desk.selection, 1)
        library.undo()
        desk.reconcileSelection()
        XCTAssertNil(desk.selection)
    }

    #if targetEnvironment(simulator) && DEBUG
    @MainActor
    func testSearchDiscardsStaleInputAndReusesTheAppliedPreview() async throws {
        let library = SimulatorFixture.sample()
        let desk = Desk(library)
        let worker = AgendaSearch()
        let before = desk.searchRequest("cabin", global: false)
        let first = try await worker.results(for: before, in: library.book)
        XCTAssertFalse(desk.applySearch(first, text: "proofs", global: false))
        XCTAssertFalse(desk.applySearch(first, text: "cabin", global: true))
        XCTAssertTrue(library.edit("Rename") { book in
            var changed = try book.item(2)
            changed.title = "Book a room"
            try book.save(changed)
        })
        XCTAssertFalse(desk.applySearch(first, text: "cabin", global: false))
        XCTAssertEqual(desk.query, "")
        let after = desk.searchRequest("room", global: true)
        let current = try await worker.results(for: after, in: library.book)
        XCTAssertTrue(desk.applySearch(current, text: "room ", global: true))
        XCTAssertEqual(desk.cached(after)?.agenda.rows.map(\.id), [2])
        XCTAssertEqual(desk.selection, 2)
        XCTAssertEqual(desk.query, "room")
        XCTAssertEqual(desk.lens, .everything)
    }

    @MainActor
    func testActiveFilterRefreshesAtTheFirstDeferral() {
        let library = SimulatorFixture.sample()
        let desk = Desk(library)
        desk.date = Day.date("2026-12-12")!
        let wake = desk.date.addingTimeInterval(120)
        XCTAssertTrue(library.edit("Defer") { book in
            var delayed = try book.item(2)
            delayed.setText("defer_until", Day.stamp(wake))
            try book.save(delayed)
        })
        desk.choose(.everything, filter: "is:active cabin")
        XCTAssertTrue(desk.agenda.rows.isEmpty)
        let initial = desk.date
        desk.refreshDate(wake.addingTimeInterval(-1))
        XCTAssertEqual(desk.date, initial)
        desk.refreshDate(wake)
        XCTAssertEqual(desk.agenda.rows.map(\.id), [2])
        XCTAssertEqual(desk.selection, 2)
    }

    @MainActor
    func testBothLayoutsKeepTheSameSelection() throws {
        let library = SimulatorFixture.sample()
        let desk = Desk(library)
        desk.move(1)
        let chosen = try XCTUnwrap(desk.selection)
        let before = library.book
        let host = UIHostingController(rootView: AnyView(EmptyView()))
        // The host renders a content rectangle off-screen. Applying the outer
        // screen's status strip here would offset views of every other size.
        host.safeAreaRegions = []
        host.overrideUserInterfaceStyle = .dark
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        format.opaque = true
        let cases: [(String, CGSize, UserInterfaceSizeClass, DynamicTypeSize, Bool)] = [
            ("Compact", CGSize(width: 466, height: 678), .compact, .large, false),
            ("Wide", CGSize(width: 951, height: 669), .regular, .large, true),
            ("Portrait", CGSize(width: 626, height: 890), .regular, .large, true),
            ("LargerText", CGSize(width: 626, height: 890), .regular, .accessibility3, false),
            ("LargestText", CGSize(width: 358, height: 709), .compact, .accessibility5, false),
            ("Narrow", CGSize(width: 358, height: 709), .compact, .large, false),
            ("Board-LargestText", CGSize(width: 358, height: 709), .compact, .accessibility5, false)
        ]
        for mode in Mode.allCases {
            if mode != library.settings.mode { desk.toggleMode() }
            for (name, size, width, type, split) in cases {
                let board = name.hasPrefix("Board-")
                if desk.board != board { library.preference(\.board, board) }
                XCTAssertEqual(desk.board, board)
                XCTAssertEqual(Workspace.usesTwoPanes(size, width: width, text: type), split)
                host.rootView = AnyView(Workspace()
                    .environmentObject(library)
                    .environmentObject(desk)
                    .environmentObject(desk.sound)
                    .environment(\.dynamicTypeSize, type)
                    .environment(\.horizontalSizeClass, width)
                    .frame(width: size.width, height: size.height))
                let view = try XCTUnwrap(host.view)
                view.frame = CGRect(origin: .zero, size: size)
                view.setNeedsLayout()
                view.layoutIfNeeded()
                let image = UIGraphicsImageRenderer(size: size, format: format).image { _ in
                    view.drawHierarchy(in: view.bounds, afterScreenUpdates: true)
                }
                XCTAssertEqual(image.size, size)
                XCTAssertEqual(desk.selection, chosen)
                XCTAssertEqual(library.book, before)
                XCTAssertEqual(library.settings.mode, mode)
                let shot = XCTAttachment(image: image, quality: .original)
                shot.name = "\(mode.rawValue)-\(name)"
                shot.lifetime = .keepAlways
                add(shot)
            }
        }
    }
    #endif

    #if targetEnvironment(simulator)
    @MainActor
    func testSubscriptionDeadlineAndGracePeriod() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let future = now.addingTimeInterval(180)
        let past = now.addingTimeInterval(-180)
        func access(_ end: Date, _ state: Product.SubscriptionInfo.RenewalState?, _ grace: Date? = nil) -> Date? {
            PlusStore.accessDeadline(expires: end, state: state, grace: grace, now: now)
        }
        XCTAssertEqual(access(future, nil), future)
        XCTAssertEqual(access(future, .subscribed), future)
        XCTAssertNil(access(now, .subscribed))
        XCTAssertNil(access(past, nil))
        XCTAssertNil(access(future, .expired))
        XCTAssertNil(access(future, .revoked))
        XCTAssertNil(access(future, .inBillingRetryPeriod, future))
        XCTAssertEqual(access(past, .inGracePeriod, future), future)
        XCTAssertNil(access(past, .inGracePeriod))
        XCTAssertNil(access(past, .inGracePeriod, now))
        XCTAssertNil(access(past, .subscribed, future))
    }

    @MainActor
    func testPlusMonthlyAndYearlyPurchasesExpireAndRestore() async throws {
        let file = try XCTUnwrap(Bundle(for: AppleTests.self).url(forResource: "Plus", withExtension: "storekit"))
        XCTAssertNil(Bundle.main.url(forResource: "Plus", withExtension: "storekit"))
        print("StoreKit Test · install bundled catalog")
        let session = try SKTestSession(contentsOf: file)
        session.resetToDefaultState()
        session.disableDialogs = true
        guard session.disableDialogs else {
            XCTFail("StoreKit Test rejected the local catalog. Check the simulator runtime (FB22237318).")
            return
        }
        session.clearTransactions()
        defer { session.clearTransactions(); session.resetToDefaultState() }
        print("StoreKit Test · read initial entitlements and products")
        let store = PlusStore()
        await store.start()?.value
        #if !TASKZEN_DUO_CI
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let scene = try XCTUnwrap(scenes.first { $0.activationState == .foregroundActive } ?? scenes.first)
        #endif
        XCTAssertFalse(store.unlocked)
        XCTAssertTrue(store.checked)
        await store.loadProducts()
        XCTAssertEqual(store.products.count, 2, store.message ?? "Check StoreKit configuration")
        XCTAssertEqual(store.trialPlans, Set(PlusPlan.allCases), "A new customer can choose either seven-day offer")
        for product in store.products.values {
            let info = try XCTUnwrap(product.subscription)
            let offer = try XCTUnwrap(info.introductoryOffer)
            XCTAssertEqual(offer.paymentMode, .freeTrial)
            XCTAssertEqual(offer.periodCount, 1)
            XCTAssertEqual(offer.price, 0)
            XCTAssertTrue(PlusPlan.isWeek(offer.period))
        }
        // Preserve expired history when switching billing periods in this group.
        for plan in PlusPlan.allCases {
            if plan == .yearly {
                let group = try XCTUnwrap(store.products[plan]?.subscription?.subscriptionGroupID)
                let consumed = await PlusPlan.usedIntroduction(in: group)
                XCTAssertTrue(consumed, "A signed trial survives expiration and changing billing periods")
                await store.loadProducts()
                XCTAssertTrue(store.trialPlans.isEmpty, "The monthly trial also uses this group's annual offer")
            }
            let product = try XCTUnwrap(store.products[plan])
            XCTAssertTrue(plan.matches(product))
            XCTAssertEqual(product.price, Decimal(string: plan == .monthly ? "4.99" : "49.99")!)
            await store.purchase(plan) { _ in
                XCTAssertEqual(store.operation, .purchase)
                await store.purchase(plan) { _ in XCTFail("Duplicate checkout"); return .userCancelled }
                await store.restore()
                XCTAssertEqual(store.operation, .purchase)
                return .userCancelled
            }
            XCTAssertNil(store.current)
            XCTAssertNil(store.operation)
            XCTAssertNil(store.message)
            await store.purchase(plan) { _ in .pending }
            XCTAssertFalse(store.unlocked)
            XCTAssertTrue(store.message?.contains("approval") == true)
            #if TASKZEN_DUO_CI
            // The headless 27.1 and 27.2 Duo hosts can stall indefinitely
            // presenting a confirmation. Exercise a second real StoreKit
            // entry point here. Only Transaction.updates can grant access.
            print("StoreKit Test · external purchase \(plan.name)")
            let sale = try await session.buyProduct(identifier: plan.id)
            XCTAssertEqual(sale.productID, plan.id)
            // A loaded hosted Mac can take over 30 seconds to deliver
            // the transaction. Only the live listener may unlock Plus.
            let deadline = ContinuousClock.now.advanced(by: .seconds(90))
            while store.current != plan && ContinuousClock.now < deadline {
                try await Task.sleep(for: .milliseconds(100))
            }
            #else
            print("StoreKit Test · purchase \(plan.name) in the foreground scene")
            await store.purchase(plan) { try await $0.purchase(confirmIn: scene) }
            #endif
            XCTAssertEqual(store.current, plan, store.message ?? "Purchase did not unlock Plus")
            XCTAssertTrue(store.unlocked)
            XCTAssertEqual(store.trialEnd != nil, plan == .monthly, "Only the first period is a free trial")
            XCTAssertTrue(store.trialPlans.isEmpty)
            XCTAssertNil(store.message)
            XCTAssertTrue(session.allTransactions().contains { $0.productIdentifier == plan.id })
            let restored = PlusStore()
            print("StoreKit Test · restore \(plan.name)")
            await restored.restore()
            XCTAssertEqual(restored.current, plan, restored.message ?? "Purchase did not restore")
            XCTAssertTrue(restored.unlocked)
            XCTAssertEqual(restored.trialEnd, store.trialEnd)
            XCTAssertNil(restored.operation)
            XCTAssertEqual(restored.message, "Purchases restored.")
            print("StoreKit Test · expire \(plan.name)")
            try session.expireSubscription(productIdentifier: plan.id)
            // Expiration is immediate in the test server, but propagation
            // to the simulator can take as long as purchase delivery. Require
            // both live stores to lock before another AppStore.sync() call.
            let stop = ContinuousClock.now.advanced(by: .seconds(30))
            repeat {
                await store.refresh()
                await restored.refresh()
                if store.current == nil && restored.current == nil { break }
                try await Task.sleep(for: .milliseconds(250))
            } while ContinuousClock.now < stop
            XCTAssertNil(store.current)
            XCTAssertFalse(store.unlocked)
            XCTAssertNil(store.trialEnd)
            XCTAssertNil(restored.current)
            XCTAssertFalse(restored.unlocked)
            // A fresh restore must stay locked even with a signed transaction
            // still present in the history.
            print("StoreKit Test · restore expired \(plan.name)")
            let expired = PlusStore()
            await expired.restore()
            XCTAssertNil(expired.current)
            XCTAssertTrue(expired.checked)
            XCTAssertNil(expired.operation)
            XCTAssertTrue(expired.message?.contains("No active Plus plan") == true)
            await expired.loadProducts()
            XCTAssertEqual(expired.products.count, 2)
            XCTAssertTrue(expired.trialPlans.isEmpty, "A fresh store must not offer a second trial")
        }
    }

    @MainActor
    func testManualDragIsLocalAndRequiresAnUnchangedList() throws {
        XCTAssertNil(Bundle.main.object(forInfoDictionaryKey: "UTExportedTypeDeclarations"))
        var vault = Vault()
        vault.preferences.haptics = false
        try vault.book.save(Item("First", id: 1))
        var other = Item("Second", id: 2)
        other.status = .blocked
        try vault.book.save(other)
        let library = Library(preview: vault)
        library.plus.useSample(unlocked: false)
        let desk = Desk(library)
        let drag = TaskLift()
        let item = try library.book.item(2)
        let start = CGPoint(x: 300, y: 100)
        let before = CGPoint(x: 90, y: 8)
        drag.layout.frames[.viewport(nil)] = CGRect(x: 0, y: 0, width: 330, height: 190)
        drag.layout.frames[.row(nil, 1)] = CGRect(x: 10, y: 0, width: 310, height: 62)
        drag.layout.frames[.row(nil, 2)] = CGRect(x: 10, y: 62, width: 310, height: 72)

        drag.begin(item, at: start, desk: desk)
        XCTAssertNil(drag.source)
        library.preference(\.order, .manual)
        drag.begin(item, at: start, desk: desk)
        XCTAssertEqual(drag.source?.id, item.id)
        drag.move(item.id, to: start)
        XCTAssertNil(drag.landing)
        drag.move(item.id, to: before)
        XCTAssertEqual(drag.landing, .init(status: nil, beside: 1))
        drag.finish(item.id, at: CGPoint(x: 90, y: -12), desk: desk)
        XCTAssertNil(drag.source)
        XCTAssertNil(drag.landing)
        XCTAssertEqual(library.book, vault.book)

        drag.begin(item, at: start, desk: desk)
        drag.finish(item.id, at: before, desk: Desk(library))
        XCTAssertEqual(library.book, vault.book)
        drag.begin(item, at: start, desk: desk)
        drag.finish(item.id, at: before, desk: desk)
        XCTAssertEqual(desk.agenda.rows.map(\.id), [2, 1])
        XCTAssertEqual(library.book.items[2]?.status, .blocked)
        XCTAssertNil(drag.source)
        XCTAssertNil(drag.landing)
        library.undo()
        XCTAssertEqual(desk.agenda.rows.map(\.id), [1, 2])

        let current = try library.book.item(2)
        drag.begin(current, at: start, desk: desk)
        desk.pin(current)
        drag.finish(current.id, at: before, desk: desk)
        XCTAssertEqual(desk.agenda.rows.map(\.id), [1, 2])
        XCTAssertTrue(try library.book.item(2).pinned)
    }

    @MainActor
    func testStatusStripHandlesGapsWideLabelsAndReversedColumns() throws {
        var vault = Vault()
        var card = Item("Cover proofs", id: 1)
        card.pinned = true
        try vault.book.save(card)
        var blocked = Item("Wildflowers", id: 2)
        blocked.status = .blocked
        try vault.book.save(blocked)
        vault.preferences.board = true
        vault.preferences.lastLens = .open
        let library = Library(preview: vault)
        let desk = Desk(library)
        let centers: [StateOfTask: CGFloat] = [.pending: 48, .inProgress: 132, .blocked: 201,
                                              .completed: 276, .cancelled: 352]
        var strip = TaskDragLayout()
        strip.frames[.strip] = CGRect(x: 0, y: 0, width: 402, height: 64)
        func target(_ x: CGFloat) -> StateOfTask? {
            strip.target(at: CGPoint(x: x, y: 20))?.status
        }
        for (status, center) in centers {
            strip.frames[.shortcut(status)] = CGRect(x: center - 30, y: 0, width: 60, height: 50)
        }
        XCTAssertEqual(target(0), .pending)
        XCTAssertEqual(target(90), .pending)
        XCTAssertEqual(target(91), .inProgress)
        XCTAssertEqual(target(401), .cancelled)
        XCTAssertNil(target(.nan))
        for (status, center) in centers {
            strip.frames[.shortcut(status)] = CGRect(x: 402 - center - 30, y: 0, width: 60, height: 50)
        }
        XCTAssertEqual(target(0), .cancelled)
        XCTAssertEqual(target(352), .pending)
        let source = try library.book.item(1)
        XCTAssertTrue(desk.accept(desk.token(source), status: target(201)))
        XCTAssertEqual(desk.agenda.columns[.blocked]?.count, 2)
        XCTAssertTrue(try library.book.item(1).pinned)
        library.undo()
        XCTAssertEqual(desk.agenda.columns[.blocked]?.count, 1)
    }

    @MainActor
    func testBoardDropGuardUndoAndManualOrdering() throws {
        var vault = Vault()
        try vault.book.save(Item("First", id: 1))
        try vault.book.save(Item("Second", id: 2))
        let library = Library(preview: vault)
        let desk = Desk(library)
        library.plus.useSample(unlocked: false)
        desk.toggleBoard()
        XCTAssertFalse(desk.board)
        XCTAssertNotNil(desk.panel)
        desk.panel = nil
        library.plus.useSample(unlocked: true)
        desk.toggleBoard()
        XCTAssertTrue(desk.board)
        let card = try library.book.item(1)
        let token = desk.token(card)
        XCTAssertFalse(Desk(library).accept(token, status: .completed))
        XCTAssertFalse(desk.accept(token, status: nil))
        XCTAssertTrue(desk.accept(token, status: .inProgress))
        XCTAssertEqual(library.book.items[1]?.status, .inProgress)
        XCTAssertFalse(desk.accept(token, status: .completed))
        XCTAssertTrue(desk.accept(desk.token(try library.book.item(1)), status: .completed))
        XCTAssertEqual(desk.agenda.columns[.completed]?.map(\.id), [1])
        library.undo()
        XCTAssertEqual(library.book.items[1]?.status, .inProgress)
        let stale = desk.token(try library.book.item(1))
        library.plus.useSample(unlocked: false)
        XCTAssertFalse(desk.board)
        XCTAssertFalse(desk.accept(stale, status: .blocked))
        XCTAssertEqual(library.book.items[1]?.status, .inProgress)
        library.preference(\.order, .manual)
        desk.reorder(try library.book.item(1), down: true)
        XCTAssertEqual(desk.agenda.rows.map(\.id), [2, 1])
        library.undo()
        XCTAssertEqual(desk.agenda.rows.map(\.id), [1, 2])
    }

    @MainActor
    func testBatchReviewIsAtomicAcrossEntitlementAndSyncChanges() throws {
        let library = Library(preview: Vault())
        let desk = Desk(library)
        let plan = try BatchCapture.prepare(["Plan dinner", "Book a table tomorrow at 4 pm", "Invite Kai"],
                                            kind: .steps, project: "personal", lens: .open, literal: false)
        library.plus.useSample(unlocked: false)
        XCTAssertFalse(desk.addBatch(plan))
        XCTAssertTrue(library.book.items.isEmpty)
        library.error = nil
        XCTAssertTrue(desk.addBatch(try BatchCapture.prepare(["Buy milk", "Call Sam"], kind: .tasks,
                                                             project: "home", lens: .open, literal: false)))
        XCTAssertEqual(library.book.items.count, 2)
        library.plus.useSample(unlocked: true)
        XCTAssertTrue(desk.addBatch(plan))
        XCTAssertEqual(desk.selection, 3)
        XCTAssertEqual(library.book.children(of: 3).count, 2)
        XCTAssertEqual(library.book.items[4]?.clock, "16:00")
        XCTAssertEqual(library.book.items[4]?.alertLead, .onTime)
        library.undo()
        XCTAssertEqual(library.book.items.count, 2)
    }

    @MainActor
    func testFreeWorkspaceKeepsChildrenAndRefusesNewOnes() throws {
        var initial = Vault()
        try initial.book.save(Item("Garden", id: 1))
        var step = Item("Water", id: 2)
        step.parent = 1
        try initial.book.save(step)
        let library = Library(preview: initial)
        library.plus.useSample(unlocked: false)
        XCTAssertTrue(library.edit("Finish a step") { try $0.toggle(2) })
        XCTAssertTrue(library.book.items[2]?.done == true)
        step.id = 3
        XCTAssertFalse(library.edit("Add a step") { try $0.save(step) })
        XCTAssertNil(library.book.items[3])
        XCTAssertEqual(library.book.children(of: 1).count, 1)
        library.plus.useSample(unlocked: true)
        XCTAssertTrue(library.edit("Add a step") { try $0.save(step) })
        library.plus.useSample(unlocked: false)
        XCTAssertTrue(library.edit("Finish the other step") { try $0.toggle(3) })
        XCTAssertEqual(library.book.children(of: 1).count, 2)
    }

    @MainActor
    func testPairingRequiresAnExplicitAvailableProjectBeforeReadingEventKit() async throws {
        let library = Library(disk: VaultDisk(directory: try scratch()))
        library.setActive(false)
        let list = ReminderList(id: "unused", name: "Assignments", account: "Local")
        for choice in ["", "removed"] {
            await library.connectList(list, project: choice)
            XCTAssertEqual(library.syncProblem, "Choose an available project before connecting Reminders.")
            XCTAssertNil(library.review)
            XCTAssertTrue(library.vault.routes.isEmpty)
            XCTAssertTrue(library.book.pages.isEmpty)
        }
    }

    /// Only the disposable CI simulator has this marker and the pre-granted
    /// permission. Only a fresh local calendar is created, read and removed.
    @MainActor
    func testEventKitRoundTripInIsolatedCalendar() async throws {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try XCTSkipUnless(FileManager.default.fileExists(atPath: docs.appendingPathComponent("task-zen-ci").path),
                          "Requires a disposable CI simulator")
        let disk = VaultDisk(directory: try scratch())
        var library = Library(disk: disk)
        library.setActive(false)
        guard library.reminders.authorized else { return XCTFail("CI did not grant Reminders access") }
        let other = EKEventStore()
        let calendar = EKCalendar(for: .reminder, eventStore: other)
        calendar.title = "Zen test \(UUID().uuidString)"
        calendar.source = try XCTUnwrap(other.sources.first { $0.sourceType == .local })
        try other.saveCalendar(calendar, commit: true)
        let id = calendar.calendarIdentifier
        defer {
            if let list = other.calendar(withIdentifier: id) { try? other.removeCalendar(list, commit: true) }
        }
        let list = ReminderList(id: id, name: calendar.title, account: "Disposable simulator")
        let seed = EKReminder(eventStore: other)
        seed.calendar = calendar
        seed.title = "Outside"
        seed.notes = "Morning"
        seed.priority = 9
        try other.save(seed, commit: true)
        let outside = seed.calendarItemIdentifier
        XCTAssertTrue(library.edit("Add") { book in
            var local = Item("Inside", id: 1, project: "studio")
            local.due = "2030-01-02"
            local.priority = .high
            local.notes = ["One", "Two"]
            try book.save(local)
        })
        let folder = try scratch()
        await library.connectFolder(folder)
        await library.confirm([:])
        XCTAssertNotNil(library.vault.drive)
        await library.connectList(list, project: "studio")
        XCTAssertEqual(library.review?.received, 1, library.syncProblem ?? "Preview")
        XCTAssertEqual(library.review?.sent, 1)
        XCTAssertEqual(library.review?.changes.map(\.direction), ["Send", "Receive"])
        await library.confirm([:])
        await library.sync()
        XCTAssertEqual(try DriveFiles.read(at: folder).book.items[2]?.title, "Outside")
        let route = try XCTUnwrap(library.vault.routes.first, library.syncProblem ?? "Missing route")
        let inside = try XCTUnwrap(route.links[1]?.identifier)
        library = Library(disk: disk)
        library.setActive(false)
        XCTAssertNil(library.blocked)
        XCTAssertEqual(library.vault.routes.first, route)
        XCTAssertEqual(library.book.items[2]?.title, "Outside")
        XCTAssertEqual(library.book.items[2]?.priority, .low)
        other.reset()
        let written = try XCTUnwrap(other.calendarItem(withIdentifier: inside) as? EKReminder)
        XCTAssertEqual(written.title, "Inside")
        XCTAssertEqual(written.notes, "One\nTwo")
        XCTAssertEqual(written.dueDateComponents?.day, 2)
        XCTAssertEqual(written.priority, 3)
        // Reminders can edit the time, alarm and URL. A day-only edit here
        // should keep all three, including when EventKit normalizes the zone.
        let timed = DateComponents(calendar: Calendar(identifier: .gregorian), timeZone: .current,
                                   year: 2030, month: 1, day: 2, hour: 9, minute: 30)
        written.startDateComponents = timed
        written.dueDateComponents = timed
        written.addAlarm(EKAlarm(relativeOffset: -900))
        written.url = URL(string: "https://example.org/notes")
        try other.save(written, commit: true)
        other.reset()
        let scheduled = try XCTUnwrap(other.calendarItem(withIdentifier: inside) as? EKReminder)
        let zone = scheduled.dueDateComponents?.timeZone
        XCTAssertTrue(library.edit("Change day") { book in
            var item = try book.item(1)
            item.due = "2030-01-04"
            try book.save(item)
        })
        await library.sync()
        XCTAssertNil(library.syncProblem)
        other.reset()
        let moved = try XCTUnwrap(other.calendarItem(withIdentifier: inside) as? EKReminder)
        XCTAssertEqual(moved.dueDateComponents?.day, 4)
        XCTAssertEqual(moved.dueDateComponents?.hour, 9)
        XCTAssertEqual(moved.dueDateComponents?.minute, 30)
        XCTAssertEqual(moved.dueDateComponents?.timeZone, zone)
        XCTAssertEqual(moved.url?.absoluteString, "https://example.org/notes")
        XCTAssertTrue(moved.alarms?.contains { $0.relativeOffset == -900 } ?? false)
        XCTAssertEqual(library.book.items[1]?.clock, "09:30")
        XCTAssertEqual(library.book.items[1]?.alertLead, .fifteen)
        XCTAssertTrue(library.edit("Change time and reminder") { book in
            var item = try book.item(1)
            item.clock = "16:00"
            item.alertLead = .thirty
            try book.save(item)
        })
        await library.sync()
        XCTAssertNil(library.syncProblem)
        other.reset()
        let adjusted = try XCTUnwrap(other.calendarItem(withIdentifier: inside) as? EKReminder)
        XCTAssertEqual(adjusted.dueDateComponents?.hour, 16)
        XCTAssertEqual(adjusted.dueDateComponents?.minute, 0)
        XCTAssertEqual(adjusted.alarms?.map { $0.relativeOffset }, [-1800])
        XCTAssertEqual(adjusted.url?.absoluteString, "https://example.org/notes")
        let updatedDisk = try DriveFiles.read(at: folder)
        XCTAssertEqual(updatedDisk.book.items[1]?.clock, "16:00")
        XCTAssertEqual(updatedDisk.book.items[1]?.alertLead, .thirty)
        await library.sync()
        XCTAssertNil(library.review)
        let edit = try XCTUnwrap(other.calendarItem(withIdentifier: outside) as? EKReminder)
        edit.title = "Updated in Reminders"
        edit.isCompleted = true
        try other.save(edit, commit: true)
        // Simulate a CLI save between phone checks. The phone should merge
        // it with the other reminder's edit and deliver both changes.
        let external = try DriveFiles.read(at: folder)
        var desktop = external.book
        var original = try desktop.item(1)
        original.title = "Changed in Markdown"
        original.setStrings("tags", ["keep-this"])
        try desktop.save(original)
        try external.apply(DrivePlan.make(base: external.book, local: desktop, remote: external.book), at: folder)
        XCTAssertTrue(library.edit("Done") { try $0.toggle(1) })
        await library.sync()
        XCTAssertNil(library.syncProblem)
        XCTAssertNil(library.review)
        XCTAssertEqual(library.book.items[2]?.done, true)
        XCTAssertEqual(library.book.items[2]?.title, "Updated in Reminders")
        other.reset()
        let completed = try XCTUnwrap(other.calendarItem(withIdentifier: inside) as? EKReminder)
        XCTAssertTrue(completed.isCompleted)
        XCTAssertEqual(completed.title, "Changed in Markdown")
        let exchanged = try DriveFiles.read(at: folder)
        XCTAssertEqual(exchanged.book.items[2]?.title, "Updated in Reminders")
        XCTAssertEqual(exchanged.book.items[2]?.done, true)
        completed.isCompleted = false
        try other.save(completed, commit: true)
        await library.sync()
        XCTAssertEqual(library.book.items[1]?.done, false)
        XCTAssertEqual(try DriveFiles.read(at: folder).book.items[1]?.done, false)
        XCTAssertEqual(library.book.items[1]?.strings("tags"), ["keep-this"])
        let rows = try await library.reminders.read(route)
        XCTAssertEqual(rows.count, 2)
        try other.remove(completed, commit: true)
        await library.sync()
        XCTAssertEqual(library.review?.issues.map(\.id), [1])
        XCTAssertNotNil(library.book.items[1])
        await library.confirm([1: .there])
        XCTAssertNil(library.book.items[1])
        XCTAssertTrue(library.edit("Delete") { try $0.delete(2) })
        await library.sync()
        XCTAssertEqual(library.review?.issues.map(\.id), [2])
        await library.confirm([2: .here])
        let empty = try await library.reminders.read(route)
        XCTAssertTrue(empty.isEmpty)
        await library.sync()
        XCTAssertNil(library.syncProblem)
        XCTAssertTrue(try DriveFiles.read(at: folder).book.items.isEmpty)
    }
    #endif
}
