import Foundation

@main
enum ZenCheck {
    static let now = Day.date("2026-12-12")!
    static var count = 0

    static func check(_ passed: Bool, _ detail: String = "", file: StaticString = #fileID, line: UInt = #line) {
        precondition(passed, detail, file: file, line: line)
        count += 1
    }

    static func mustFail(_ body: () throws -> Void, file: StaticString = #fileID, line: UInt = #line) {
        do { try body(); check(false, "Expected an error", file: file, line: line) }
        catch { count += 1 }
    }

    static func savedSongs() throws {
        var settings = Preferences()
        check(settings.songs.isEmpty)
        let track = "abcdefghijklmnopqrstuv"
        let spotify = try SavedSong(link: " https://open.spotify.com/intl-de/track/\(track)?si=private#secret ", title: "Lake\nFog")
        check(spotify.destination?.absoluteString == "https://open.spotify.com/track/\(track)")
        check(spotify.service == "Spotify" && spotify.title == "Lake Fog")
        let renamed = try SavedSong(link: "spotify:track:\(track)", title: "Still water")
        let album = try SavedSong(link: "https://music.apple.com/US/album/name/322?other=private&i=321", title: "Day")
        let single = try SavedSong(link: "https://music.apple.com/gb/song/name/321", title: "Daybreak")
        check(album.destination?.absoluteString == "https://music.apple.com/us/album/322?i=321")
        check(single.destination?.absoluteString == "https://music.apple.com/gb/song/321")
        check(album.id == single.id && album.service == "Apple Music" && album.libraryID == nil)
        check(SavedSong(libraryID: 0, title: "", artist: nil) == nil)
        let library = SavedSong(libraryID: UInt64.max, title: "  Respite  ", artist: "Taylor")!
        check(library.destination == nil && library.title == "Respite" && library.libraryID == UInt64.max)
        settings.addSongs([spotify, album, spotify, library])
        check(settings.songs == [spotify, album, library])
        let file = try JSONEncoder().encode(settings)
        check(!String(decoding: file, as: UTF8.self).contains("private"))
        var restored = try JSONDecoder().decode(Preferences.self, from: file)
        check(restored == settings)
        restored.addSongs([renamed, single])
        check(restored.songs == [renamed, single, library])
        restored.forget(spotify)
        check(restored.songs == [single, library])
        restored.forget(library)
        restored.forget(single)
        check(restored.selectedSongs == nil)
        mustFail { _ = try SavedSong(link: "spotify:track:\(track)", title: " ") }
        for bad in [
            "file:///tracks/document", "https://other.example/track/\(track)",
            "http://open.spotify.com/track/\(track)", "https://open.spotify.com:8443/track/\(track)",
            "https://open.spotify.com@other.test/track/\(track)", "https://other.test@open.spotify.com/track/\(track)",
            "https://open.spotify.com/track/\(track)/1", "https://open.spotify.com/playlist/\(track)",
            "https://open.spotify.com/track/short", "spotify:track:\(track)#", "spotify:artist:\(track)",
            "https://music.apple.com/us/album/name/32", "https://music.apple.com/us/album/name/32?i=12&i=13",
            "https://music.apple.com/us/playlist/name/123", "https://music.apple.com/us/song/name/0",
            "https://music.apple.com/us/album/name/32?i=abc", "https://music.apple.com.xx/us/song/34"
        ] { mustFail { _ = try SavedSong(link: bad, title: "Sea") } }
    }

    static func completionOrder() {
        let tasks = (1...29).map { id in
            var row = Item("Paper \(id % 11)", id: id, now: now)
            row.pinned = id % 3 == 1
            row.priority = id % 4 == 2 ? .high : .medium
            if id % 5 != 0 {
                row.due = Day.shift(id % 3, from: now)
                if id % 2 != 0 { row.clock = "1\(id % 6):30" }
            }
            row.setCustom("zenOrder", .int(6 - id % 7))
            row.setStatus(.completed, now: now)
            return row
        }
        for order in Order.allCases {
            let sorted = order.sorted(tasks)
            for row in sorted {
                let rest = sorted.filter { $0.id != row.id }
                check(order.including(row, in: rest) == sorted)
                check(order.including(row, in: sorted) == sorted)
            }
        }
    }

    static func soundscapes() throws {
        try savedSongs()
        var settings = Preferences()
        check(settings.completionSound == .check && settings.keepCompletedToday == nil)
        settings.keepCompletedToday = true
        for scene in Sanctuary.allCases {
            check(settings.mix.score.asset(in: scene) == scene.music.rawValue)
            check(settings.mix.title(in: scene) == scene.score)
        }
        for song in Score.allCases where song != .scene {
            check(song.asset(in: .tarn) == song.asset(in: .grove))
        }
        var mix = Soundscape(score: .off, nature: .rain, musicLevel: 1.2, natureLevel: 0)
        check(!mix.audible && mix.title(in: .grove) == Nature.rain.title)
        mix.natureLevel = 0.5
        mix.background = true
        settings.mix = mix
        settings.chimeStyle = .bowl
        settings.chimeInSilentMode = true
        let restored = try JSONDecoder().decode(Preferences.self, from: JSONEncoder().encode(settings))
        check(restored.volume == 1 && restored.mix == mix.valid && restored.mix.audible)
        check(restored.completionSound == .bowl && restored.chimeInSilentMode == true)
        check(restored.keepCompletedToday == true)
        mix.nature = .off
        check(mix.valid.score == .scene)
        mix.musicLevel = -.infinity
        check(!mix.valid.audible)
    }

    static func main() async throws {
        if CommandLine.arguments[1] == "--bridge" {
            let root = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
            let drive = try DriveFiles.read(at: root)
            var mobile = drive.book
            check(mobile.items[1]?.clock == "16:00" && mobile.items[1]?.alertLead == .onTime)
            try mobile.toggle(1)
            try mobile.save(Capture.parse("Hang art #gallery [pin] tomorrow at 9 am 30 minutes before", id: mobile.next, project: "studio"))
            let ordered = Order.manual.sorted(Array(mobile.items.values))
            try mobile.move(ordered[1], beside: ordered[0], visible: ordered)
            let initial = ReminderFields(try mobile.item(2))
            let row = RemoteRow(identifier: "g", fingerprint: "g1", fields: initial)
            let paired = try ReminderPlan.make(book: mobile, route: Route(id: "r", name: "Gallery", project: "gallery"), rows: [row])
            let export = try DrivePlan.make(base: drive.book, local: paired.merged, remote: drive.book)
            try drive.apply(export, at: root)
            let disk = VaultDisk(directory: URL(fileURLWithPath: CommandLine.arguments[3]))
            try disk.persist(Vault(book: export.merged, routes: [paired.route]))
            return
        }
        if ["--bridge-return", "--bridge-assistant"].contains(CommandLine.arguments[1]) {
            let root = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
            let disk = VaultDisk(directory: URL(fileURLWithPath: CommandLine.arguments[3]))
            let previous = try disk.load()
            let incoming = try DriveFiles.read(at: root)
            let plan = try DrivePlan.make(base: previous.book, local: previous.book, remote: incoming.book)
            check(plan.issues.isEmpty && plan.received == 1 && plan.updates.isEmpty)
            let before = try previous.book.item(2)
            let after = try plan.merged.item(2)
            check(before.shortcutID == after.shortcutID && plan.merged.itemForShortcut(before.shortcutID) == after)
            check(before.manualRank == 0 && after.manualRank == 0)
            if CommandLine.arguments[1] == "--bridge-assistant" {
                check(SearchRecord.catalog(plan.merged)[before.shortcutID]?.title == "Frame the prints")
                var remote = ReminderFields(before)
                remote.done = true
                let row = RemoteRow(identifier: "g", fingerprint: "g1", fields: remote)
                var sync = try ReminderPlan.make(book: plan.merged, route: previous.routes[0], rows: [row])
                check(sync.issues.isEmpty && sync.received == 1 && sync.sent == 1)
                let edit = sync.operations[0]
                check(edit.original?.identifier == "g" && edit.fields?.title == "Frame the prints")
                check(edit.fields?.done == true && edit.fields?.clock == "14:45" && edit.fields?.lead == .thirty)
                let written = RemoteRow(identifier: "g", fingerprint: "g1", fields: try ReminderFields(sync.merged.item(2)))
                try sync.bind(2, to: written)
                let export = try DrivePlan.make(base: incoming.book, local: sync.merged, remote: incoming.book)
                check(export.issues.isEmpty && export.updates.count == 1)
                try incoming.apply(export, at: root)
                let reopened = try DriveFiles.read(at: root).book
                check(SearchRecord.catalog(reopened).isEmpty && reopened.itemForShortcut(before.shortcutID)?.done == true)
                let again = try ReminderPlan.make(book: reopened, route: sync.route, rows: [written])
                check(again.issues.isEmpty && again.received == 0 && again.sent == 0 && again.linked == 0)
                return
            }
            let row = RemoteRow(identifier: "g", fingerprint: "g1", fields: ReminderFields(before))
            let sync = try ReminderPlan.make(book: plan.merged, route: previous.routes[0], rows: [row])
            check(sync.issues.isEmpty && sync.sent == 1)
            check(sync.operations.first?.fields?.clock == "11:45" && sync.operations.first?.fields?.lead == .day)
            check(sync.operations[0].original?.identifier == "g" && sync.operations[0].fields?.title == "Hang the prints")
            return
        }
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        try upgradeFrom1_0(root)
        completionOrder()
        try soundscapes()
        try transfers(root)
        try searchIdentity()
        try roundtrip(root)
        try searchAndRecovery(root)
        try await searchCancellation()
        try reminderChecks(root)
        try identityAndNotes()
        try safeReassignment()
        try inputs()
        try scheduleAndCapture(root)
        try scenes()
        try boardChecks()
        try bookAndDrive(root)
        print("\(count) Task Zen checks passed.")
    }

    // A real 1.0 encoder produced this synthetic workspace before scheduling,
    // boards and per-list scenes existed. Never resolve its dummy bookmark.
    static func upgradeFrom1_0(_ root: URL) throws {
        let folder = root.appendingPathComponent("upgrade")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        try FileManager.default.copyItem(at: root.appendingPathComponent("Legacy-1.0.json"),
                                         to: folder.appendingPathComponent("workspace.json"))
        let disk = VaultDisk(directory: folder)
        var vault = try disk.load()
        check(vault.book.items.count == 2 && vault.book.items[2]?.parent == 1)
        check(vault.queries["Prints"] == "print" && vault.history.first?.label == "Plan the exhibition")
        check(vault.session?.taskID == 1 && vault.session?.remaining == 1380 && vault.session?.end == nil)
        check(vault.preferences.mode == .terminal && vault.preferences.lastProject == "studio")
        check(vault.preferences.mix == Soundscape(musicLevel: 0.42))
        check(vault.preferences.chimeStyle == nil && vault.preferences.chimeInSilentMode == nil)
        check(vault.preferences.scene(for: "studio", lens: .open, plus: false) == .tide)
        check(vault.preferences.lists == nil && vault.preferences.board == nil && vault.preferences.portalStyle == nil)
        check(vault.drive?.bookmark == Data("example only".utf8) && vault.drive?.baseline == vault.book)
        check(vault.routes.count == 1 && vault.routes[0].links.count == 2)
        let route = vault.routes[0]
        check(route.links[1]?.previous.clock == nil && route.links[1]?.previous.lead == nil)
        var rows = route.links.sorted { $0.key < $1.key }.map { _, pair in
            RemoteRow(identifier: pair.identifier, fingerprint: pair.fingerprint, fields: pair.previous)
        }
        let current = try ReminderPlan.make(book: vault.book, route: route, rows: rows, now: now)
        check(current.issues.isEmpty && current.received == 0 && current.sent == 0 && current.merged == vault.book)
        var scheduled = rows[0].fields
        scheduled.clock = "09:15"
        scheduled.lead = .onTime
        rows[0] = RemoteRow(identifier: rows[0].identifier, fingerprint: rows[0].fingerprint, fields: scheduled)
        let update = try ReminderPlan.make(book: vault.book, route: route, rows: rows, now: now)
        check(update.issues.isEmpty && update.received == 1 && update.sent == 0)
        let drive = try DrivePlan.make(base: vault.book, local: update.merged, remote: vault.book)
        check(drive.issues.isEmpty && drive.updates.count == 1 && drive.updates["studio"] != nil)
        vault.book = drive.merged
        vault.drive?.baseline = drive.merged
        vault.routes[0] = update.route
        try disk.persist(vault)
        let reopened = try disk.load()
        check(reopened == vault && reopened.book.items[1]?.clock == "09:15" && reopened.book.items[1]?.alertLead == .onTime)
        check(reopened.routes[0].links[1]?.identifier == "fixture-1" && reopened.book.items[2]?.parent == 1)
        let again = try ReminderPlan.make(book: reopened.book, route: reopened.routes[0], rows: rows, now: now)
        check(again.issues.isEmpty && again.received == 0 && again.sent == 0 && again.linked == 0)
    }

    static func boardChecks() throws {
        var layout = TaskDragLayout()
        func land(_ x: CGFloat, _ y: CGFloat) -> TaskDragLayout.Landing? {
            layout.target(at: CGPoint(x: x, y: y))
        }
        layout.frames[.strip] = CGRect(x: 0, y: 60, width: 390, height: 55)
        check(land(130, 65) == nil)
        layout.frames[.shortcut(.blocked)] = CGRect(x: 50, y: 60, width: 90, height: 46)
        layout.frames[.shortcut(.pending)] = CGRect(x: 148, y: 60, width: 90, height: 46)
        check(land(144, 98)?.status == .blocked && land(145, 98)?.status == .pending)
        check(land(150, 110)?.status == .pending && land(390, 90) == nil)
        check(land(.infinity, 101) == nil && land(82, .nan) == nil)
        layout.frames[.heading(.pending)] = CGRect(x: 12, y: 115, width: 170, height: 44)
        layout.frames[.viewport(.pending)] = CGRect(x: 12, y: 159, width: 170, height: 315)
        layout.frames[.viewport(.blocked)] = CGRect(x: 194, y: 159, width: 170, height: 315)
        layout.frames[.row(.pending, 1)] = CGRect(x: 22, y: 134, width: 150, height: 90)
        layout.frames[.row(.pending, 3)] = CGRect(x: 22, y: 234, width: 150, height: 90)
        layout.frames[.row(.blocked, 4)] = CGRect(x: 204, y: 434, width: 150, height: 90)
        check(land(90, 140) == .init(status: .pending))
        check(land(90, 159) == .init(status: .pending, beside: 1))
        check(land(90, 227) == .init(status: .pending, beside: 1, after: true))
        check(land(90, 230) == .init(status: .pending, beside: 3))
        check(land(90, 280) == .init(status: .pending, beside: 3, after: true))
        check(land(90, 400) == .init(status: .pending))
        check(land(188, 200) == nil && land(310, 140) == nil)
        check(land(255, 450) == .init(status: .blocked, beside: 4))
        check(land(255, 490) == nil && land(255, 200) == .init(status: .blocked))

        layout.frames = [
            .viewport(nil): CGRect(x: 0, y: 0, width: 375, height: 300),
            .row(nil, 1): CGRect(x: 12, y: -18, width: 351, height: 64),
            .row(nil, 2): CGRect(x: 12, y: 46, width: 351, height: 154),
            .row(nil, 3): CGRect(x: 12, y: 200, width: 351, height: 122)
        ]
        check(land(13, 45.99) == .init(status: nil, beside: 1, after: true))
        check(land(13, 46) == .init(status: nil, beside: 2))
        check(land(346, 122) == .init(status: nil, beside: 2))
        check(land(346, 123) == .init(status: nil, beside: 2, after: true))
        check(land(110, 200) == .init(status: nil, beside: 3))
        check(land(300, -8) == nil && land(150, 301) == nil && land(370, 17) == nil)
        layout.frames[.row(nil, 1)] = nil
        check(land(44, 7) == nil)

        var vault = Vault()
        for i in 1...7 {
            var task = Item("Row \(i)", id: i, project: i == 7 ? "elsewhere" : "studio", now: now)
            task.due = i == 6 ? Day.shift(2, from: now) : Day.key(now)
            if i == 4 { task.archived = true }
            if i == 5 { task.setStatus(.cancelled, now: now) }
            if i == 2 { task.setStatus(.completed, now: now) }
            try vault.book.save(task, now: now)
        }
        func today(_ board: Bool, _ query: String = "") -> [Item] {
            Agenda(vault.book, lens: .today, project: "studio", order: .manual, query: query,
                   now: now, board: board).rows
        }
        let cards = today(true)
        check(cards.map(\.id) == [1,3,2,5] && today(false).map(\.id) == [1,3])
        check(today(true, "is:open") == today(false))
        check(Set(StateOfTask.columns) == Set(StateOfTask.allCases))
        try vault.edit("Move") { book in
            try book.move(cards[1], to: .completed, beside: cards[2], visible: cards, now: now)
        }
        check(today(true).map(\.id) == [1,3,2,5] && vault.book.items[3]?.done == true)
        check(today(false).map(\.id) == [1] && vault.history.last?.after.count == 1)
        let changed = vault.book
        mustFail { try vault.book.move(cards[1], to: .pending, visible: cards) }
        check(changed == vault.book)
        try vault.undo()
        check(today(true) == cards)
        try vault.edit("Reorder") { book in
            try book.move(cards[0], beside: cards[1], after: true, visible: cards.filter(\.open), now: now)
        }
        check(today(false).map(\.id) == [3,1])
        try vault.undo()
        // Deliberately exhaust a gap and make sure rebalancing touches no
        // closed cards, other projects or unselected dates.
        vault.book.items[1]?.setCustom("zenOrder", .int(9))
        vault.book.items[2]?.setCustom("zenOrder", .int(10))
        vault.book.items[2]?.setStatus(.pending, now: now)
        let dense = today(false)
        try vault.edit("Reorder") { book in
            try book.move(dense[2], beside: dense[1], visible: dense, now: now)
        }
        check(today(false).map(\.id) == [1,3,2])
        check(vault.book.items[6]?.custom("zenOrder") == nil)
        check(vault.book.items[7]?.custom("zenOrder") == nil)
        try vault.undo()
        check(today(false) == dense)
        vault.book.items[1]?.setCustom("zenOrder", .int(Int.max))
        check(vault.book.items[1]?.manualRank == Item.orderSpace)
        check(try ConsoleCommand.parse("board") == .global("board"))
        for command in ["siri", "spotlight", "account", "plus", "scene", "sound", "music", "import", "export"] {
            check(try ConsoleCommand.parse(":" + command.uppercased()) == .global(command))
            mustFail { _ = try ConsoleCommand.parse(command + " unexpected") }
        }
    }

    static func scenes() throws {
        let gallery = ScenePack.allCases.flatMap(\.scenes)
        check(gallery.count == Set(gallery).count && Set(gallery) == Set(Sanctuary.allCases))
        check(Sanctuary.originals.count == 4 && gallery.filter { !$0.premium } == Sanctuary.originals)
        check(gallery.allSatisfy { Sanctuary.originals.contains($0.music) && !$0.title.isEmpty })
        check(PortalStyle.allCases.filter { !$0.warps } == [.dissolve, .off] && PortalStyle.off.duration == 0)
        check(PortalStyle.ripple.duration == 3.15)
        check(PortalPace.allCases.allSatisfy { PortalStyle.off.duration(at: $0) == 0 })
        for style in PortalStyle.allCases where style != .off {
            check(style.duration(at: .brisk) < style.duration && style.duration == style.duration(at: .natural))
            check(style.duration < style.duration(at: .unhurried))
            check((style.warps ? 1.0...3.2 : 0.5...0.9).contains(style.duration))
        }
        check(PortalStyle.dissolve.duration < PortalStyle.prism.duration)
        check(PortalStyle.prism.duration < PortalStyle.vortex.duration)
        check(PortalStyle.vortex.duration < PortalStyle.ripple.duration)
        var p = Preferences()
        check(p.variesByList)
        for source in Lens.allCases {
            let old = p.scene(for: nil, lens: source, plus: false)
            for target in Lens.allCases where target != source {
                let next = p.scene(for: nil, lens: target, plus: false, avoiding: old)
                check(next != old && !next.premium)
            }
        }
        for style in PortalStyle.allCases {
            for pace in PortalPace.allCases {
                let length = style.duration(at: pace, reveal: .after)
                let normal = style.duration(at: pace)
                check(style.warps ? length > normal : length == normal)
                guard style.warps else { continue }
                let tail = normal / length
                let crest = PortalReveal.after.phases(at: tail * 0.5, style: style)
                check(abs(crest.motion - 0.5) < 0.0001 && crest.opacity == 1)
                let mid = PortalReveal.after.phases(at: (tail + 1) / 2, style: style)
                check(mid.motion == 1 && abs(mid.opacity - 0.5) < 0.0001)
                let finish = PortalReveal.after.phases(at: 1, style: style)
                check(finish.motion == 1 && abs(finish.opacity) < 0.0001)
            }
        }
        // Old archives do not have list, board or animation fields.
        p = try JSONDecoder().decode(Preferences.self, from: JSONEncoder().encode(p))
        check(p.lists == nil && p.portalStyle == nil && p.portalPace == nil && p.board == nil)
        p.assign(.grove, to: .general, project: nil, lens: .open)
        p.assign(.tide, to: .project, project: "work", lens: .today)
        p.assign(.wave, to: .list, project: "work", lens: .today)
        p.assign(.fox, to: .list, project: nil, lens: .today)
        check(p.scene(for: "work", lens: .today, plus: true) == .wave)
        check(p.scene(for: "work", lens: .today, plus: false) == .tide)
        check(p.scene(for: "work", lens: .open, plus: true) == .tide)
        check(p.scene(for: nil, lens: .today, plus: true) == .fox)
        check(p.scene(for: "home", lens: .today, plus: true) == .grove)
        p.portalStyle = .vortex
        p.portalPace = .unhurried
        p.portalReveal = .after
        p.board = true
        let decoded = try JSONDecoder().decode(Preferences.self, from: JSONEncoder().encode(p))
        check(decoded == p)
        p.assign(nil, to: .list, project: "work", lens: .today)
        check(p.scene(for: "work", lens: .today, plus: true) == .tide)
        p.landscape = .aurora
        p.assignLandscapes(to: ["work","home","studio","park","farm","shop"])
        check(p.projects.values.allSatisfy { !$0.premium } && p.projects["work"] == .tide)
        check(p.scene(for: nil, lens: .open, plus: false) == .tarn)
        check(p.scene(for: nil, lens: .open, plus: true) == .aurora)
        p.varyScenes = true
        check(p.scene(for: nil, lens: .today, plus: true, avoiding: .fox) == .fox)
        check(!p.scene(for: nil, lens: .today, plus: false, avoiding: .grove).premium)
        check(p.scene(for: "work", lens: .open, plus: false) == .tide)
    }

    static func roundtrip(_ root: URL) throws {
        let travel = root.appendingPathComponent("travel.md")
        let (header, rail) = try Markdown.read(String(contentsOf: travel, encoding: .utf8), project: "Grüße漢字🌄")
        check(header.label == "Long weekend 🌄" && rail.count == 1)
        var ticket = rail[0]
        ticket.setStatus(.completed, now: Day.instant("2026-12-12T20:21:22.885006Z")!)
        try header.markdown([ticket], updatingStatsAt: now).write(to: travel, atomically: true, encoding: .utf8)
        let file = root.appendingPathComponent("study.md")
        let (page, tasks) = try Markdown.read(String(contentsOf: file, encoding: .utf8), project: "study")
        check(page.label == "Study room")
        check(tasks.count == 5)
        check(tasks.first?.due == "2027-03-14")
        check(tasks.first?.text("due_date") == "2027-03-14T00:05:00.001199+13:00")
        check(tasks.first?.title == "Read @home, @work & <!-- id:9 --> [PIN] 漢字")
        check(tasks.first { $0.id == 5 }?.parent == 4)
        check(tasks.first { $0.id == 9 }?.requirements == [4])
        let copy = try Markdown.read(page.markdown(tasks), project: "study")
        check(page == copy.0 && tasks == copy.1)
        var changed = tasks
        changed[0].title += " ✓"
        changed[0].touch(now)
        try page.markdown(changed).write(to: file, atomically: true, encoding: .utf8)

        var hike = try Capture.parse("Hike #weekend due tomorrow est:45m @home ~high [pin]", id: 18, project: "inbox", now: now)
        check(hike.due == "2026-12-13")
        hike.setStatus(.completed, now: now)
        hike.notes = ["Bring rain gear"]
        try ProjectPage("weekend").markdown([hike]).write(to: root.appendingPathComponent("weekend.md"), atomically: true, encoding: .utf8)

        let wrapped = """
        ---
        name: sample project with a long
          name
        display_name: A long and
          descriptive title
        description: |-
          One example
          - [ ] Example <!-- id:200 -->
        ---
        # A long and descriptive title

        One example
        - [ ] Example <!-- id:200 -->

        - [ ] A real row
        """
        let (wrappedPage, proper) = try Markdown.read(wrapped, project: "sample project with a long name")
        check(wrappedPage.label == "A long and descriptive title")
        check(proper.count == 1 && proper.first?.id == 1 && proper.first?.title == "A real row")
        let wrappedText = try wrappedPage.markdown(proper)
        check(wrappedText.contains("One example\n- [ ] Example <!-- id:200 -->"))
        let (_, old) = try Markdown.read("- [ ] Mail @home <!-- id:7 -->\n  - Note: Keep this\n- [x] Film", project: "old")
        check(old[1].id == 8 && old[1].done)
        check(old[0].strings("context") == ["home"] && old[0].notes == ["Keep this"])
        for broken in ["- [ ] Bad <!-- id:3 --> <!-- todo: {", "- [x] Lost <!-- todo:{} -->",
                       "- [ ] a <!-- id:1 -->\n- [ ] b <!-- id:1 -->", "---\nname: wrong\n---\n", "~~~\n"] {
            mustFail { _ = try Markdown.read(broken, project: "study") }
        }
        for broken in ["#foo", "Hike #../bad", "Hike ~urgent", "Hike due 2026-02-29", "Hike est:10days"] {
            mustFail { _ = try Capture.parse(broken, id: 2, project: "inbox") }
        }
    }
}

extension ZenCheck {
    static func bookAndDrive(_ cases: URL) throws {
        let root = cases.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let connection = try DriveConnection.make(for: root)
        let empty = try connection.coordinated(write: false) { try DriveFiles.read(at: $0) }
        check(empty.book == Book() && !empty.hasDirectory)
        try empty.apply(DrivePlan.make(base: Book(), local: Book(), remote: Book()), at: root)
        let prepared = try DriveFiles.read(at: root)
        check(prepared.hasDirectory && prepared.originals.isEmpty)
        var book = Book()
        var one = Item("Call the studio", id: 1, now: now)
        one.due = "2026-12-12"
        try book.save(one, now: now)
        var child = Item("Find number", id: 2, now: now)
        child.parent = 1
        try book.save(child, now: now)
        var next = Item("Print", id: 3, project: "Grüße", now: now)
        next.requirements = [1]
        try book.save(next, now: now)
        check(book.items[1]?.blocks == [3] && book.next == 4)
        let old = book
        var cyclic = book
        one.requirements = [3]
        try cyclic.save(one)
        mustFail { _ = try cyclic.validated() }
        mustFail { try book.delete(1) }
        mustFail { try book.addProject("INBOX") }
        var moved = try book.item(1)
        moved.project = "home"
        try book.save(moved)
        check(book.items[2]?.project == "home")
        let move = Edit("Move", from: old, to: book)
        let reversed = try move.reversing(book)
        check(reversed == old)
        try book.toggle(2)
        mustFail { _ = try move.reversing(book) }
        book = old

        let publish = try DrivePlan.make(base: Book(), local: book, remote: empty.book)
        check(publish.sent == 3 && publish.updates.count == 2)
        try connection.coordinated(write: true) { try empty.apply(publish, at: $0) }
        let remote = try DriveFiles.read(at: root)
        check(remote.book == publish.merged)
        let base = remote.book
        let rest = try DrivePlan.make(base: base, local: base, remote: base)
        check(rest.updates.isEmpty && rest.issues.isEmpty)
        var here = base, there = base
        here.items[1]?.pinned = true
        there.items[1]?.title = "Call at noon"
        let merge = try DrivePlan.make(base: base, local: here, remote: there)
        check(merge.merged.items[1]?.title == "Call at noon" && merge.merged.items[1]?.pinned == true)
        check(merge.updates.count == 1)
        here.items[1]?.title = "Call in an hour"
        let conflict = try DrivePlan.make(base: base, local: here, remote: there)
        check(conflict.issues.first?.fields == ["Title"] && conflict.updates.isEmpty)
        check(conflict.issues[0].differences(inDrive: true).map(\.id) == ["Title", "Pinned"])
        let resolved = try DrivePlan.make(base: base, local: here, remote: there, decisions: [1: .there])
        check(resolved.merged == there)
        var missing = base
        missing.items[2] = nil
        let partial = try DrivePlan.make(base: base, local: base, remote: missing)
        check(partial.issues.count == 1 && partial.updates.isEmpty)
        mustFail { _ = try DrivePlan.make(base: base, local: here, remote: Book()) }

        var collision = base
        try collision.save(Item("A", id: 4))
        var other = base
        try other.save(Item("B", id: 4))
        let both = try DrivePlan.make(base: base, local: collision, remote: other, decisions: [4: .both])
        check(both.merged.items.count == 5 && both.merged.items[5]?.title == "A")

        var series = Book()
        var first = Item("Morning stretch", id: 1, now: now)
        first.recurrence = "daily"
        first.due = Day.key(now)
        first.setCustom("zenManagedRepeat", .flag(true))
        first.setCustom("zenReminder", .text("original-key"))
        try series.save(first, now: now)
        var desktop = series
        desktop.items[1]?.setStatus(.completed, now: now)
        try desktop.save(Item("Another task", id: 2, now: now), now: now)
        let advanced = try DrivePlan.make(base: series, local: series, remote: desktop, now: now)
        check(advanced.merged.items.count == 3 && advanced.sent == 2)
        check(advanced.merged.items[1]?.custom("zenNextID") == .int(3))
        check(advanced.merged.items[2]?.title == "Another task")
        check(advanced.merged.items[3]?.due == Day.shift(1, from: now))
        check(advanced.merged.items[3]?.open == true && advanced.merged.items[3]?.custom("zenReminder") == nil)
        let settled = try DrivePlan.make(base: advanced.merged, local: advanced.merged, remote: advanced.merged)
        check(settled.updates.isEmpty && settled.merged.items.count == 3)
        let fresh = try DrivePlan.make(base: Book(), local: Book(), remote: desktop)
        check(fresh.merged.items.count == 2 && fresh.updates.isEmpty)

        let changedFile = root.appendingPathComponent("projects/inbox.md")
        let original = try Data(contentsOf: changedFile)
        let changed = original + Data("\nNew text.\n".utf8)
        try changed.write(to: changedFile, options: .atomic)
        mustFail { try remote.apply(merge, at: root) }
        let unchanged = try Data(contentsOf: changedFile)
        check(unchanged == changed)
        let link = root.appendingPathComponent("projects/alias.md")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: changedFile)
        mustFail { _ = try DriveFiles.read(at: root) }
        check(RepeatRule.next("weekdays", after: now) == "2026-12-14")
        var recurring = Item("Write", id: 4, now: now)
        recurring.due = Day.key(now)
        recurring.recurrence = "weekly"
        recurring.setCustom("zenManagedRepeat", .flag(true))
        try book.save(recurring)
        try book.toggle(4)
        check(book.items[5]?.due == "2026-12-19")
        try book.toggle(4)
        try book.toggle(4)
        check(book.items.count == 5)
    }
}

extension ZenCheck {
    static func safeReassignment() throws {
        var book = Book()
        let parent = Item("Kitchen", id: 1, now: now)
        try book.save(parent, now: now)
        var child = Item("Order paint", id: 2, now: now)
        child.parent = parent.id
        child.notes = ["One coat"]
        try book.save(child, now: now)
        let source = Route(id: "a", name: "Original", project: "inbox")
        let reminder = RemoteRow(identifier: "r", fingerprint: "old", fields: ReminderFields(child))
        let paired = try ReminderPlan.make(book: book, route: source, rows: [reminder])
        check(paired.linked == 1 && paired.route.links[2]?.identifier == "r")
        let vault = Vault(book: paired.merged, routes: [paired.route])
        var moved = paired.merged
        var newParent = try moved.item(1)
        newParent.project = "studio"
        try moved.save(newParent)
        mustFail { try vault.checkMoves(to: moved) }
        try Vault(book: paired.merged).checkMoves(to: moved)
        let destination = Route(id: "b", name: "Studio", project: "studio")
        let preview = try ReminderPlan.make(book: moved, route: destination, rows: [])
        check(preview.issues.map(\.id) == [2] && !preview.issues[0].allowsRemote)
        check(preview.operations.map(\.id) == [1] && preview.merged.items[2] != nil)
        let invalid = try ReminderPlan.make(book: moved, route: destination, rows: [], choices: [2: .there])
        check(!invalid.issues.isEmpty && invalid.merged.items[2] != nil)
        var copy = try ReminderPlan.make(book: moved, route: destination, rows: [], choices: [2: .here])
        check(copy.issues.isEmpty && copy.sent == 2 && copy.operations.allSatisfy { $0.original == nil })
        let fresh = RemoteRow(identifier: "new", fingerprint: "new-key", fields: reminder.fields)
        try copy.bind(2, to: fresh)
        check(copy.merged.items[2]?.custom("zenReminder") == .text("new-key"))
        let reconnected = try ReminderPlan.make(book: moved, route: destination, rows: [fresh])
        check(reconnected.issues.isEmpty && reconnected.sent == 1 && reconnected.linked == 1)

        // A different note or due day disambiguates otherwise identical titles.
        var other = child
        other.id = 3
        other.notes = ["Two coats"]
        try book.save(other)
        let another = RemoteRow(identifier: "s", fingerprint: "another", fields: ReminderFields(other))
        let unique = try ReminderPlan.make(book: book, route: source, rows: [another, reminder])
        check(unique.linked == 2 && unique.received == 0)
        check(unique.route.links[2]?.identifier == "r" && unique.route.links[3]?.identifier == "s")

        // Independent work must not inherit the original row's metadata.
        var base = Book()
        try base.save(Item("Old", id: 1, now: now), now: now)
        var local = base
        local.items[1]?.pinned = true
        var remote = base
        remote.items[1] = Item("Reused number", id: 1, now: now.addingTimeInterval(90))
        let dispute = try DrivePlan.make(base: base, local: local, remote: remote)
        check(dispute.issues.first?.fields == ["Task ID reused"] && dispute.updates.isEmpty)
        let both = try DrivePlan.make(base: base, local: local, remote: remote, decisions: [1: .both])
        check(both.merged.items[1]?.pinned == false && both.merged.items[2]?.pinned == true)
        var exhausted = local
        exhausted.highWater = Int.max - 1
        mustFail { _ = try DrivePlan.make(base: base, local: exhausted, remote: remote, decisions: [1: .both]) }
        let replacement = try DrivePlan.make(base: base, local: base, remote: remote)
        check(replacement.issues.count == 1)
        var equivalent = base
        equivalent.items[1]?.setText("created", Day.stamp(now).replacingOccurrences(of: "+00:00", with: "Z"))
        equivalent.items[1]?.title = "Same task"
        let valid = try DrivePlan.make(base: base, local: local, remote: equivalent)
        check(valid.issues.isEmpty && valid.merged.items[1]?.title == "Same task" && valid.merged.items[1]?.pinned == true)
    }

    static func reminderChecks(_ cases: URL) throws {
        // A freshly imported folder and a separate list. Connecting after
        // completion must export one finished task with the original time.
        var sample = Vault()
        check(sample.unpairedProjects == ["inbox"])
        try sample.book.addProject("Inbox")
        for id in 1...3 { try sample.book.save(Item("Study \(id)", id: id, project: "class", now: now), now: now) }
        let finishedAt = Day.instant("2026-12-12T17:30:00.061723+05:30")!
        try sample.book.toggle(3, now: finishedAt)
        let course = Route(id: "course", name: "Assignments", project: "class")
        let originals = try (1...2).map { id in
            RemoteRow(identifier: "row-\(id)", fingerprint: nil, fields: ReminderFields(try sample.book.item(id)))
        }
        let first = try ReminderPlan.make(book: sample.book, route: course, rows: originals, now: now.addingTimeInterval(300))
        check(first.linked == 2 && first.sent == 1 && first.received == 0 && first.issues.isEmpty)
        check(first.operations.first?.id == 3 && first.operations.first?.fields?.done == true)
        check(first.operations.first?.completionDate == finishedAt)
        check(sample.unpairedProjects == ["class", "Inbox"])
        sample.routes = [course]
        sample.routes[0].paused = true
        check(sample.unpairedProjects == ["Inbox"])
        sample.routes.removeAll()
        check(sample.unpairedProjects.contains("class"))

        var book = Book()
        var local = try Capture.parse("Tea #home due tomorrow @family ~low", id: 1, project: "home", now: now)
        local.notes = ["Oolong"]
        try book.save(local, now: now)
        try book.save(Item("Do not share", id: 2, project: "work"))
        let route = Route(id: "test", name: "Weekend", project: "home")
        let remote = RemoteRow(identifier: "A", fingerprint: "A1", fields: ReminderFields(
            title: "Walk", body: "Lake", day: nil, priority: .medium, done: true), completedAt: now)
        var plan = try ReminderPlan.make(book: book, route: route, rows: [remote], now: now)
        check(plan.operations.count == 1 && plan.operations[0].id == 1)
        check(plan.received == 1 && plan.merged.items[3]?.done == true && plan.merged.items[3]?.text("description") == "Lake")
        check(plan.merged.items[3]?.text("completed_date") == Day.stamp(now))
        let saved = RemoteRow(identifier: "B", fingerprint: "B2", fields: ReminderFields(local))
        try plan.bind(1, to: saved)
        let savedBook = plan.merged
        let linked = plan.route
        let stable = try ReminderPlan.make(book: savedBook, route: linked, rows: [remote, saved])
        check(stable.operations.isEmpty && stable.issues.isEmpty && stable.merged == savedBook)
        check(stable.route.links.count == 2)
        let recovered = try ReminderPlan.make(book: book, route: route, rows: [saved])
        check(recovered.operations.isEmpty && recovered.linked == 1 && recovered.received == 0)
        var ownRepeat = book
        ownRepeat.items[1]?.recurrence = "daily"
        ownRepeat.items[1]?.setCustom("zenManagedRepeat", .flag(true))
        var nativeRepeat = saved
        nativeRepeat.recurring = true
        mustFail { _ = try ReminderPlan.make(book: ownRepeat, route: route, rows: [nativeRepeat]) }
        mustFail { _ = try ReminderPlan.make(book: ownRepeat, route: linked, rows: [nativeRepeat, remote]) }
        let nativeOnly = try ReminderPlan.make(book: book, route: route, rows: [nativeRepeat])
        check(nativeOnly.linked == 1 && nativeOnly.operations.isEmpty)
        let managedOnly = try ReminderPlan.make(book: ownRepeat, route: route, rows: [saved])
        var finished = saved.fields
        finished.done = true
        let completion = RemoteRow(identifier: "B", fingerprint: "B2", fields: finished, completedAt: now)
        let advanced = try ReminderPlan.make(book: managedOnly.merged, route: managedOnly.route, rows: [completion], now: now)
        check(advanced.merged.items[3]?.due == Day.shift(2, from: now))
        check(advanced.merged.items[3]?.custom("zenReminder") == nil && advanced.merged.items[3]?.done == false)
        let repeated = try ReminderPlan.make(book: advanced.merged, route: advanced.route, rows: [completion], now: now)
        check(repeated.operations.map(\.id) == [3] && repeated.merged.items.count == 3)
        var edited = savedBook
        edited.items[1]?.priority = .high
        var change = saved.fields
        change.title = "Jasmine tea"
        change.done = true
        let incoming = RemoteRow(identifier: "new-local-key", fingerprint: "B2", fields: change, completedAt: now)
        let merged = try ReminderPlan.make(book: edited, route: linked, rows: [remote, incoming])
        check(merged.merged.items[1]?.done == true && merged.merged.items[1]?.title == "Jasmine tea")
        check(merged.merged.items[1]?.strings("tags") == ["family"])
        check(merged.operations.first?.fields?.priority == .high)
        edited.items[1]?.title = "Green tea"
        let conflict = try ReminderPlan.make(book: edited, route: linked, rows: [remote, incoming])
        check(conflict.issues.first?.fields == ["Title"])
        check(conflict.issues[0].differences(inDrive: false).map(\.id) == ["Title", "Priority", "Completed"])
        let resolved = try ReminderPlan.make(book: edited, route: linked, rows: [remote, incoming], choices: [1: .there])
        check(resolved.issues.isEmpty && resolved.merged.items[1]?.title == "Jasmine tea")
        let missing = try ReminderPlan.make(book: savedBook, route: linked, rows: [remote])
        check(missing.issues.count == 1 && missing.operations.isEmpty && missing.merged.items.count == 3)
        let removeHere = try ReminderPlan.make(book: savedBook, route: linked, rows: [remote], choices: [1: .there])
        check(removeHere.merged.items[1] == nil && removeHere.operations.isEmpty)
        var deleted = savedBook
        try deleted.delete(1)
        let blocked = try ReminderPlan.make(book: deleted, route: linked, rows: [remote, saved])
        check(blocked.issues.first?.here == nil && blocked.operations.isEmpty)
        let removeThere = try ReminderPlan.make(book: deleted, route: linked, rows: [remote, saved], choices: [1: .here])
        check(removeThere.operations.count == 1 && removeThere.operations.first?.fields == nil)
        let duplicate = RemoteRow(identifier: "duplicate", fingerprint: "B2", fields: saved.fields)
        mustFail { _ = try ReminderPlan.make(book: book, route: route, rows: [remote, remote]) }
        mustFail { _ = try ReminderPlan.make(book: savedBook, route: linked, rows: [incoming, duplicate]) }
        let reconnect = try ReminderPlan.make(book: savedBook, route: route, rows: [saved, remote])
        check(reconnect.received == 0 && reconnect.sent == 0 && reconnect.issues.isEmpty)
        var reverse = savedBook
        try reverse.toggle(3)
        let reopen = try ReminderPlan.make(book: reverse, route: linked, rows: [remote, saved])
        check(reopen.operations.count == 1 && reopen.operations.first?.fields?.done == false)
    }
}

extension ZenCheck {
    static func searchCancellation() async throws {
        var book = Book()
        for id in 1...650 {
            try book.save(Item(id == 64 ? "Second proof" : "Read notes", id: id, now: now), now: now)
        }
        let worker = AgendaSearch()
        func request(_ term: String) -> AgendaRequest {
            AgendaRequest(revision: 3, lens: .open, project: nil, order: .id, query: term, date: now, today: Day.key(now))
        }
        let first = request("Read")
        let snapshot = book
        let pending = Task { try await worker.results(for: first, in: snapshot) }
        pending.cancel()
        do {
            _ = try await pending.value
            check(false, "A cancelled search must not publish its rows.")
        } catch is CancellationError { check(pending.isCancelled) }

        let target = request("Proof")
        let result = try await worker.results(for: target, in: book)
        check(result.request == target && result.request != first)
        check(result.agenda.rows.map(\.id) == [64] && result.agenda.problem == nil)
        let invalid = try await worker.results(for: request("is:badfilter"), in: book)
        check(invalid.agenda.problem != nil && invalid.agenda.rows.isEmpty)
    }

    static func searchAndRecovery(_ cases: URL) throws {
        let directory = cases.appendingPathComponent(UUID().uuidString, isDirectory: true)
        let disk = VaultDisk(directory: directory)
        defer { try? FileManager.default.removeItem(at: directory) }
        var vault = try disk.load()
        try vault.edit("Three tasks") { book in
            try book.save(Capture.parse("Listen to rain @home #studio @art ~high due today est:10m",
                                        id: 1, project: "inbox", now: now), now: now)
            try book.save(Capture.parse("Ship prints @office #studio ~critical [pin] due tomorrow",
                                        id: 2, project: "inbox", now: now), now: now)
            var task = Item("Write a line", id: 3, now: now)
            task.notes = ["Apple & pear"]
            task.due = "2026-12-01"
            task.setStatus(.blocked)
            try book.save(task, now: now)
        }
        let book = vault.book
        for (query, expected) in [
            ("", [1, 2, 3]), ("rain", [1]), ("project:stu* NOT tag:art", [2]),
            ("is:open (due:today OR is:overdue)", [1, 3]), ("priority:high,critical", [1, 2]),
            ("@office #studio", [2]), ("due:today..tomorrow", [1, 2]), ("id:2..4", [2, 3]),
            ("context:home estimate:<=10", [1]), ("text:*int?", [2]), ("is:active", [1, 2]),
            ("\"apple & pear\"", [3]), ("due:this-week", [1, 2]), ("has:estimate", [1]),
            ("is:blocked", [3]), ("due:<=today AND missing:estimate", [3]), ("#3", [3])
        ] {
            let result = Agenda(book, lens: .everything, project: nil, order: .id, query: query, now: now)
            check(result.rows.map(\.id) == expected && result.problem == nil, query)
        }
        for broken in ["is:madeup", "due:13-12", "NOT", "x OR", "(tag:a", "due:tomorrow..today", "text:\"oops", "bad:abc"] {
            mustFail { _ = try Query.compile(broken, now: now) }
        }
        var delayed = book
        var deferred = try delayed.item(1)
        let wake = now.addingTimeInterval(3600)
        deferred.setText("defer_until", Day.stamp(wake))
        try delayed.save(deferred, now: now)
        let hidden = Agenda(delayed, lens: .open, project: nil, order: .id, query: "is:active", now: now)
        check(hidden.nextDeferral == wake && hidden.rows.map(\.id) == [2])
        let awake = Agenda(delayed, lens: .open, project: nil, order: .id, query: "is:active", now: wake)
        check(awake.nextDeferral == .distantFuture && awake.rows.map(\.id) == [1, 2])
        let view = Agenda(book, lens: .open, project: nil, order: .agenda, query: "", now: now)
        check(view.rows.map(\.id) == [2, 3, 1])
        check(view.open == 3 && view.counts[.overdue] == 1 && view.counts[.week] == 1)
        var progress = book
        try progress.toggle(1, now: now)
        let today = Agenda(progress, lens: .today, project: "studio", order: .agenda, query: "", now: now)
        check(today.listTotal == 1 && today.listDone == 1 && today.listProgress == 1 && today.progress == 0.5)
        // Also finish an overdue item and a future item, on separate clients.
        var dayBook = progress
        try dayBook.toggle(3, now: now)
        try dayBook.toggle(2, now: now)
        var undated = Item("Walk", id: 4, now: now)
        undated.setStatus(.completed, now: now)
        try dayBook.save(undated, now: now)
        var archived = Item("Already filed", id: 5, now: now)
        archived.archived = true
        archived.setStatus(.completed, now: now)
        try dayBook.save(archived, now: now)
        var dueNow = Item("Already planned", id: 6, now: now)
        dueNow.due = Day.key(now)
        try dayBook.save(dueNow, now: now)
        var request = AgendaRequest(revision: 1, lens: .today, project: nil, order: .id,
                                    query: "", date: now, today: Day.key(now))
        let originalRequest = request
        check(request.resolve(in: dayBook).agenda.rows.map(\.id) == [6])
        request.keepCompletedToday = true
        check(request != originalRequest)
        let kept = request.resolve(in: dayBook).agenda
        check(kept.rows.map(\.id) == [1, 2, 3, 4, 6])
        check(kept.listDone == 4 && kept.listTotal == 5 && kept.listProgress == 0.8)
        check(kept.completedToday == 4 && kept.counts[.today] == 1 && kept.open == 1)
        let studio = Agenda(dayBook, lens: .today, project: "studio", order: .id, query: "", now: now,
                            keepCompletedToday: true)
        check(studio.rows.map(\.id) == [1, 2] && studio.listTotal == 2)
        let filtered = Agenda(dayBook, lens: .today, project: nil, order: .id, query: "is:open", now: now,
                              keepCompletedToday: true)
        check(filtered.rows.map(\.id) == [6])
        let nextDay = Agenda(dayBook, lens: .today, project: nil, order: .id, query: "",
                             now: Day.date(Day.shift(1, from: now))!, keepCompletedToday: true)
        check(nextDay.rows.isEmpty && nextDay.completedToday == 0)
        let open = Agenda(dayBook, lens: .open, project: nil, order: .id, query: "", now: now,
                          keepCompletedToday: true)
        check(open.rows.map(\.id) == [6])
        for lens in Lens.allCases {
            let scoped = Agenda(progress, lens: lens, project: nil, order: .agenda, query: "", now: now)
            check(scoped.counts[lens, default: 0] == scoped.rows.count)
        }
        var session = FocusSession(minutes: 10, task: book.items[1], now: now)
        session.toggle(at: now.addingTimeInterval(75))
        check(session.left(at: now.addingTimeInterval(300)) == 525)
        session.toggle(at: now.addingTimeInterval(400))
        vault.session = session
        try vault.endFocus(now: now.addingTimeInterval(1100), record: true)
        check(vault.sessions == 1 && vault.book.items[1]?.spent == 10)
        check(vault.openFocusMinutes == nil)
        vault.session = FocusSession(minutes: 5, task: nil, now: now)
        try vault.endFocus(now: now.addingTimeInterval(125), record: true)
        check(vault.openFocusMinutes == 2 && vault.sessions == 1)
        vault.session = FocusSession(minutes: 5, task: nil, now: now)
        try vault.endFocus(now: now.addingTimeInterval(220), record: false)
        check(vault.openFocusMinutes == 2 && vault.sessions == 1)
        vault.session = FocusSession(minutes: 1, task: nil, now: now)
        try vault.endFocus(now: now.addingTimeInterval(61), record: true)
        try vault.endFocus(now: now.addingTimeInterval(70), record: true)
        check(vault.openFocusMinutes == 3 && vault.sessions == 2)
        check(vault.book.items[1]?.spent == 10)
        try vault.undo()
        check(vault.book == book)
        vault.preferences.spotlight = true
        try disk.persist(vault)
        try disk.persist(vault, snapshot: true)
        try vault.edit("Completed") { try $0.toggle(1, now: now) }
        try disk.persist(vault)
        let reopened = try disk.load()
        check(reopened == vault && reopened.book.items[1]?.done == true)
        try Data("corrupt".utf8).write(to: directory.appendingPathComponent("workspace.json"))
        mustFail { _ = try disk.load() }
        let recovered = try disk.restore(previous: true)
        check(recovered.book == book && recovered.routes.isEmpty && recovered.preferences.spotlight == nil)
        let manual = try disk.restore(previous: false)
        check(manual.book == book && manual.preferences.spotlight == nil)
    }
}

extension ZenCheck {
    static func searchIdentity() throws {
        var book = Book()
        var item = Item("Bring sketchbook", id: 1, now: now)
        item.setText("description", "Private note")
        try book.save(item)
        let key = item.shortcutID
        check(book.itemForShortcut(key)?.id == item.id)
        check(book.itemForShortcut("task.1.") == nil)
        check(book.itemForShortcut("task.01." + item.text("created")) == nil)
        item.title = "Bring paints"
        item.project = "studio"
        try book.save(item)
        check(book.itemForShortcut(key)?.project == "studio")
        let results = SearchRecord.catalog(book)
        check(results.count == 1 && results[key]?.title == "Bring paints" && results[key]?.project == "studio")
        try book.toggle(1)
        check(SearchRecord.catalog(book).isEmpty)
        try book.toggle(1)
        check(SearchRecord.catalog(book).count == 1)
        item.archived = true
        try book.save(item)
        check(SearchRecord.catalog(book).isEmpty)
        item.archived = false
        item.setStatus(.cancelled)
        try book.save(item)
        check(SearchRecord.catalog(book).isEmpty)
        try book.delete(1)
        try book.save(Item("Another task", id: 1, now: now.addingTimeInterval(60)))
        check(book.itemForShortcut(key) == nil)
    }

    static func identityAndNotes() throws {
        var vault = Vault()
        try vault.edit("New") { book in
            var item = Item("Garden", id: 1, now: now)
            item.notes = ["Personal annotation"]
            item.setText("description", "Send this")
            try book.save(item, now: now)
        }
        try vault.edit("Rename") { book in
            var task = try book.item(1)
            task.title = "Plant bulbs"
            try book.save(task, now: now)
        }
        let send = ReminderFields(try vault.book.item(1))
        let remote = RemoteRow(identifier: "i", fingerprint: "f", fields: send)
        let route = Route(id: "1", name: "New", project: "inbox")
        let linked = try ReminderPlan.make(book: vault.book, route: route, rows: [remote], now: now)
        check(linked.linked == 1 && send.body == "Send this")
        vault.book = linked.merged
        var fromDesktop = vault.book
        fromDesktop.items[1]?.setText("description", "")
        let shared = try ReminderPlan.make(book: fromDesktop, route: linked.route, rows: [remote], now: now)
        check(shared.operations.first?.fields?.body == "")
        check(shared.merged.items[1]?.notes == ["Personal annotation"])
        var incoming = send
        incoming.body = ""
        let empty = RemoteRow(identifier: "i", fingerprint: "f", fields: incoming)
        let cleared = try ReminderPlan.make(book: vault.book, route: linked.route, rows: [empty], now: now)
        check(cleared.merged.items[1]?.notes == ["Personal annotation"])
        let stable = try ReminderPlan.make(book: cleared.merged, route: cleared.route, rows: [empty], now: now)
        check(stable.operations.isEmpty && stable.merged == cleared.merged)
        var changed = vault
        changed.book = cleared.merged
        mustFail { try changed.undo() }
        try vault.undo()
        check(vault.book.items[1]?.title == "Garden")
        check(vault.book.items[1]?.custom("zenReminder") == .text("f"))
        try vault.undo()
        check(vault.book.items.isEmpty)
        let afterUndo = try ReminderPlan.make(book: vault.book, route: linked.route, rows: [remote])
        check(afterUndo.issues.map(\.id) == [1] && afterUndo.operations.isEmpty)
    }

    static func inputs() throws {
        for stamp in ["2026-12-13T02:30:00+00:00", "2026-12-12T23:00:00-10:00", "2026-12-13T00:10:00+14:00"] {
            let instant = Day.instant(stamp)!
            var evening = Item("Wrap up", id: 1, now: instant)
            evening.setStatus(.completed, now: instant)
            evening.setText("due_date", stamp)
            evening.setText("start_date", stamp)
            check(evening.day("created") == Day.key(instant))
            check(evening.day("completed_date") == Day.key(instant))
            check(evening.due == String(stamp.prefix(10)) && evening.day("start_date") == evening.due)
            check(try Query.compile("created:today modified:today", now: instant)(evening))
        }
        check(Day.sameInstant("2026-12-12T15:00:00.543Z", "2026-12-12T09:00:00.543000-06:00"))
        check(!Day.sameInstant("2026-12-12T15:00:00.544Z", "2026-12-12T09:00:00.543000-06:00"))
        check(!Day.sameInstant("2026-12-12T15:00:00.000001Z", "2026-12-12T15:00:00Z"))
        check(Day.instant("15:00:00.123") == nil)
        for (input, expected) in [
            ("2026-12-12T15:00:00.885Z", "2026-12-12T15:00:00.885000+00:00"),
            ("2026-12-12T23:45:00.061723-03:30", "2026-12-13T03:15:00.061723+00:00"),
            ("2000-12-31T23:59:59.999999Z", "2000-12-31T23:59:59.999999+00:00"),
            ("2026-12-12T15:00:00Z", "2026-12-12T15:00:00+00:00")
        ] {
            check(Day.instant(input).map { Day.stamp($0) } == expected)
            check(Day.instant(expected).map { Day.stamp($0) } == expected)
        }
        check(Day.stamp(Date(timeIntervalSinceReferenceDate: -0.0000003)) == "2001-01-01T00:00:00+00:00")
        for day in ["2000-02-29", "2024-02-29", "2027-01-31", "2028-12-31"] { check(Day.valid(day)) }
        for day in ["0000-12-31", "2026-2-2", "2026-11-31", "2026-13-01", "1900-02-29",
                    "2026-02-29", "2030-1x-10", "2027-00-10", "2026-10-00"] { check(!Day.valid(day)) }
        for (source, target) in [
            ("todo add Tea #home", ConsoleCommand.create("Tea #home", literal: false)),
            (":quick Tea #home", .create("Tea #home", literal: true)),
            ("ls -p press", .lens(.open, project: "press")), ("edit 1 Think", .update(1, CommandFields(title: "Think"))),
            ("edit 1 --priority high --due none", .update(1, CommandFields(priority: .high, due: .clear))),
            ("edit 1 --text 'House paint' -p supplies", .update(1, CommandFields(title: "House paint", project: "supplies"))),
            ("edit 1 -- --remove flag", .update(1, CommandFields(title: "--remove flag"))),
            (": todo quick \"Tea #home\" --due 'next week' -p 'R & D' --dry-run",
                .create("Tea #home", literal: true, fields: CommandFields(project: "R & D", due: .set("2026-12-19"), preview: true))),
            ("add “Don't forget” —priority=critical --tag=tea -t bags -c home",
                .create("Don't forget", literal: false, fields: CommandFields(priority: .critical, tags: ["tea", "bags"], contexts: ["home"]))),
            ("quick -- --priority -p", .create("--priority -p", literal: true)),
            ("quick \"--priority\" --project=\"Red Ink\"", .create("--priority", literal: true, fields: CommandFields(project: "Red Ink"))),
            ("list -p 'R & D' --all --pinned --priority low --sort title",
                .lens(.everything, project: "R & D", filter: "is:pinned priority:low", order: .title)),
            ("list --status completed -t home", .lens(.everything, filter: "NOT is:archived status:completed (tag:home OR context:home)")),
            ("ls --overdue", .lens(.overdue)), ("today -p yard", .lens(.today, project: "yard")),
            ("cd 'Writing room'", .lens(.open, project: "Writing room")), ("project ~", .lens(.open)),
            ("search 'is:open (due:today OR is:overdue)'", .search("is:open (due:today OR is:overdue)")),
            ("complete 2 -p green", .action("done", 2, scope: "green")),
            ("x 12", .action("done", 12)), ("today", .lens(.today)), ("9", .lens(.done)),
            ("rm", .action("delete", nil)), ("?", .global("help")), ("search #home", .search("#home"))
        ] {
            let parsed = try ConsoleCommand.parse(source, now: now)
            check(parsed == target, source)
        }
        var task = try Capture.parse("Read #folio @print due Tuesday ~low", id: 2, project: "studio", now: now)
        let overrides = CommandFields(project: "press", priority: .high, due: .clear, tags: ["print", "fold"], contexts: ["home"])
        task = try overrides.applying(to: task, editing: false)
        check(task.project == "folio" && task.due == nil && task.title == "Read" && task.priority == .high)
        check(task.strings("tags") == ["print", "fold"] && task.strings("context") == ["home"])
        let changed = try CommandFields(project: "press", fromProject: "folio", due: .set("2027-01-01")).applying(to: task, editing: true)
        check(changed.title == "Read" && changed.project == "press" && changed.due == "2027-01-01")
        mustFail { _ = try CommandFields(fromProject: "other").applying(to: task, editing: true) }
        for line in ["delete -1", "done 1 2", "pin 0", "add", "open junk", "list --today --overdue", "add --due",
                     "edit 1 --due --priority high", "edit 1 --due 2027-13-15", "edit 1 --prority critical", "edit 1 ''",
                     "edit 1 Name --text Different", "edit 1 --project ../x", "edit 1 --priority always", "cd 'unfinished",
                     "add Title --tag 'a b'", "list -t 'OR 1'", "edit 1 --text=", "list --status nope", "ls --sort x"] {
            mustFail { _ = try ConsoleCommand.parse(line) }
        }
    }
}

extension ZenCheck {
    static func scheduleAndCapture(_ root: URL) throws {
        func draft(_ text: String) throws -> Item { try Capture.parse(text, id: 1, project: "test", now: now) }
        let bills = try draft("Pay all my bills tomorrow at 4 pm")
        guard case let .update(id, changes) = try ConsoleCommand.parse("edit 1 --at '4:30 pm' --remind 1d") else {
            preconditionFailure("Expected a schedule edit")
        }
        let scheduled = try changes.applying(to: bills, editing: true, now: now)
        check(id == 1 && scheduled.due == bills.due && scheduled.clock == "16:30" && scheduled.alertLead == .day)
        let unscheduled = try CommandFields(clock: .clear).applying(to: scheduled, editing: true, now: now)
        check(unscheduled.due == bills.due && unscheduled.clock == nil && unscheduled.alertLead == nil)
        let silent = try CommandFields(reminder: .clear).applying(to: scheduled, editing: true, now: now)
        check(silent.clock == scheduled.clock && silent.alertLead == nil)
        let nextClock = try CommandFields(clock: .set("09:00")).applying(to: draft("Wake up"), editing: false, now: now)
        check(nextClock.due == "2026-12-13" && nextClock.clock == "09:00" && nextClock.alertLead == .onTime)
        mustFail { _ = try ConsoleCommand.parse("add Test --at '4:61 pm'") }
        mustFail { _ = try ConsoleCommand.parse("quick Test --at 12:30 --remind 17m") }
        mustFail { _ = try CommandFields(reminder: .set(.day)).applying(to: unscheduled, editing: true) }
        mustFail { _ = try CommandFields(due: .clear, clock: .set("10:00")).applying(to: scheduled, editing: true) }
        check(bills.title == "Pay all my bills" && bills.due == "2026-12-13")
        check(bills.clock == "16:00" && bills.alertLead == .onTime && bills.dueInstant == bills.alertInstant)
        struct Example: Decodable {
            let input, title: String
            let day, clock: String?
            let minutes: Int?
        }
        let data = try Data(contentsOf: root.appendingPathComponent("SharedPhrases.json"))
        let examples = try JSONDecoder().decode([Example].self, from: data)
        check(!examples.isEmpty)
        for example in examples {
            let value = try draft(example.input)
            check(value.title == example.title && value.clock == example.clock && value.due == example.day &&
                  value.alertLead?.rawValue == example.minutes,
                  "\(example.input) produced \(value.title), \(value.clock ?? "-"), \(value.due ?? "-"), \(value.alertLead?.title ?? "-")")
        }
        let late = WallClock.date("23:30", on: Day.key(now))!
        check(WallClock.suggestedTime(on: Day.key(late), now: late) == "23:59")
        check(WallClock.suggestedTime(on: Day.shift(1, from: late), now: late) == "09:00")
        check(WallClock.suggestedTime(on: Day.key(now), now: now) == "13:00")
        let plain = try draft("Pay all my bills tomorrow")
        check(plain.clock == nil && plain.alertLead == nil)
        check(try draft("Ship \\tomorrow \\4pm").title == "Ship tomorrow 4pm")
        check(try draft("Get there on time").due == nil)
        check(try draft("Review https://example.org/12:00 @tomorrow #Friday").due == nil)
        check(try draft("Meet at 12 pm").clock == "12:00")
        for input in ["Mail tomorrow 27:00", "Pay at 4pm and 5pm", "Go 12:65", "Go at 18 pm", "Read tomorrow 17 minutes before"] {
            mustFail { _ = try draft(input) }
        }
        for invalid in ["2:05", "24:00", "-1:00", "01:23:00", "15:67", "аа:аа"] { check(WallClock.parts(invalid) == nil) }
        var chicago = Day.calendar
        chicago.timeZone = TimeZone(identifier: "America/Chicago")!
        let due = WallClock.date("16:00", on: "2027-03-14", calendar: chicago)!
        let previous = AlertLead.day.date(before: due, calendar: chicago)!
        check(chicago.component(.hour, from: previous) == 16 && due.timeIntervalSince(previous) == 23 * 3600)
        let early = AlertLead.thirty.date(before: due, calendar: chicago)!
        check(due.timeIntervalSince(early) == 1800)
        for (zone, month, day, offset) in [("America/Chicago", 3, 14, -23 * 3600),
                                          ("America/Chicago", 11, 7, -25 * 3600),
                                          ("Australia/Lord_Howe", 10, 3, -23 * 3600 - 1800),
                                          ("Asia/Kolkata", 3, 14, -24 * 3600)] {
            let parts = DateComponents(timeZone: TimeZone(identifier: zone)!, year: 2027,
                                       month: month, day: day, hour: 16, minute: 15)
            check(AlertLead.day.relativeOffset(for: parts) == Double(offset))
            check(AlertLead.matching(offset: Double(offset), due: parts) == .day)
            check(AlertLead.matching(offset: -86400, due: parts) == .day)
            check(AlertLead.matching(offset: -2700, due: parts) == nil)
            for lead in AlertLead.allCases {
                check(AlertLead.matching(offset: lead.relativeOffset(for: parts), due: parts) == lead)
            }
        }
        var reset = bills
        reset.due = nil
        check(reset.clock == nil && reset.alertLead == nil && reset.custom("zenDueTime") == nil)
        reset.due = "2026-12-14"
        check(reset.alertInstant == nil)
        let list = BatchCapture.split("Buy bread and butter tomorrow at 4 pm; call Ana then send proofs\n- Book train", kind: .tasks)
        check(list == ["Buy bread and butter tomorrow at 4 pm", "call Ana", "send proofs", "Book train"], String(describing: list))
        let batchReminder = BatchCapture.split("Call Ana tomorrow at 4 pm and remind me 30 minutes before then book a train", kind: .tasks)
        let reminderRows = try BatchCapture.prepare(batchReminder, kind: .tasks, project: "home", lens: .open, literal: false, now: now)
        check(reminderRows.count == 2 && reminderRows.first?.title == "Call Ana" && reminderRows.first?.alertLead == .thirty)
        for connector in [" and ", ", ", ", and "] {
            let phrase = "Call Ana tomorrow at 4 pm\(connector)remind me 30 minutes before, then book a train"
            let fragments = BatchCapture.splitChildren(phrase)
            let subtasks = try BatchCapture.children(fragments, project: "studio", literal: false, now: now)
            check(subtasks.count == 2 && subtasks[0].title == "Call Ana" && subtasks[0].alertLead == .thirty &&
                  subtasks[1].title == "book a train", String(describing: fragments))
            let plan = BatchCapture.split("Plan trip: " + phrase, kind: .steps)
            check(plan == ["Plan trip"] + fragments, String(describing: plan))
        }
        let staged = BatchCapture.splitChildren("Choose a menu, buy food, then invite Sam")
        check(staged == ["Choose a menu", "buy food", "invite Sam"], String(describing: staged))
        let existing = try BatchCapture.children(["Print proofs tomorrow at 4 pm", "Buy envelopes"], project: "press", literal: false, now: now)
        check(existing.first?.clock == "16:00" && existing.first?.alertLead == .onTime)
        check(existing.count == 2 && existing.allSatisfy { $0.project == "press" && $0.parent == nil })
        mustFail { _ = try BatchCapture.children(["Fly #other"], project: "home", literal: false) }
        check(try ConsoleCommand.parse("batch Buy fruit then call Sam") == .batch(.tasks, "Buy fruit then call Sam"))
        check(try ConsoleCommand.parse("steps Weekend: hike, bike") == .batch(.steps, "Weekend: hike, bike"))
        let steps = BatchCapture.split("Plan dinner #friends: choose menu, buy food, and invite Sam", kind: .steps)
        check(steps == ["Plan dinner #friends", "choose menu", "buy food", "invite Sam"], String(describing: steps))
        let tasks = try BatchCapture.prepare(steps, kind: .steps, project: "studio", lens: .today, literal: false, now: now)
        check(tasks.allSatisfy { $0.project == "friends" && $0.due == Day.key(now) })
        var vault = Vault()
        try vault.book.save(bills, now: now)
        try vault.edit("Batch") { book in try book.insertBatch(tasks, now: now) }
        check(vault.book.items.count == 5 && vault.book.children(of: 2).count == 3)
        try vault.undo()
        check(vault.book.items.count == 1 && vault.book.items[1] == bills)
        mustFail { _ = try BatchCapture.prepare(["Fly", "Pack #other"], kind: .steps, project: "studio", lens: .open, literal: false) }
        mustFail { _ = try BatchCapture.prepare(Array(repeating: "a", count: 101), kind: .tasks, project: "studio", lens: .open, literal: false) }
        var broken = tasks
        broken[3].title = ""
        mustFail { try vault.book.insertBatch(broken) }
        check(vault.book.items.count == 1)
        check(LocalAlert.upcoming(in: vault, now: now).count == 1)
        check(LocalAlert.upcoming(in: vault, now: due).isEmpty)
        var done = vault
        try done.book.toggle(1)
        check(LocalAlert.upcoming(in: done, now: now).isEmpty)
        var native = RemoteRow(identifier: "ek1", fingerprint: "x", fields: ReminderFields(bills))
        let route = Route(id: "r", name: "Receipts", project: "test")
        let pair = try ReminderPlan.make(book: vault.book, route: route, rows: [native])
        check(pair.linked == 1 && pair.sent == 0)
        vault.routes = [pair.route]
        check(LocalAlert.upcoming(in: vault, now: now).isEmpty)
        var paused = vault
        paused.routes[0].paused = true
        check(LocalAlert.upcoming(in: paused, now: now).isEmpty)
        paused.book.items[1]?.alertLead = .thirty
        check(LocalAlert.upcoming(in: paused, now: now).map(\.lead) == [.thirty])
        var movedFields = native.fields
        movedFields.clock = "16:15"
        movedFields.lead = .fifteen
        native = RemoteRow(identifier: "ek1", fingerprint: "x", fields: movedFields)
        let received = try ReminderPlan.make(book: pair.merged, route: pair.route, rows: [native])
        check(received.received == 1 && received.sent == 0 && received.merged.items[1]?.clock == "16:15")
        var edited = received.merged
        edited.items[1]?.alertLead = .day
        let next = try ReminderPlan.make(book: edited, route: received.route, rows: [native])
        check(next.operations.first?.fields?.lead == .day && next.operations.first?.fields?.clock == "16:15")
        movedFields.lead = .thirty
        native = RemoteRow(identifier: "ek1", fingerprint: "x", fields: movedFields)
        let collision = try ReminderPlan.make(book: edited, route: received.route, rows: [native])
        check(collision.issues.first?.fields == ["Reminder"])
        var changed = pair.merged
        changed.items[1]?.setCustom("myExtension", .text("safe"))
        let independent = try DrivePlan.make(base: pair.merged, local: changed, remote: received.merged)
        check(independent.issues.isEmpty && independent.merged.items[1]?.custom("myExtension") == .text("safe"))
        check(independent.merged.items[1]?.alertLead == .fifteen)
        let legacy = try JSONDecoder().decode(ReminderFields.self, from: Data(#"{"title":"Read","body":"","day":"2026-12-12","priority":"medium","done":false}"#.utf8))
        check(legacy.clock == nil && legacy.lead == nil)
    }
}
