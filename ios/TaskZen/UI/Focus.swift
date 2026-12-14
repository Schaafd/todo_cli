import SwiftUI

struct FocusView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @State private var minutes = 25
    @State private var selection: Int?
    @State private var stop = false
    @State private var prepared = false
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var breathe = false

    private func durationName(_ length: Int) -> String {
        length == 1 ? "1 minute" : "\(length) minutes"
    }

    private var durationMenu: some View {
        Menu {
            ForEach([1, 5, 10, 15, 25, 30, 45, 60, 90, 120], id: \.self) { length in
                Button { minutes = length } label: {
                    if minutes == length { Label(durationName(length), systemImage: "checkmark") }
                    else { Text(durationName(length)) }
                }.accessibilityIdentifier("focus-preset-\(length)")
            }
        } label: {
            HStack(spacing: 7) {
                Text(durationName(minutes)).monospacedDigit()
                Image(systemName: "chevron.up.chevron.down").font(.footnote)
            }.frame(minHeight: 44)
        }
        .accessibilityLabel("Focus duration").accessibilityValue(durationName(minutes))
        .accessibilityHint("Choose a preset").accessibilityIdentifier("focus-duration")
    }

    private var adjustment: some View {
        Stepper("Adjust duration", value: $minutes, in: 1...120).labelsHidden()
            .accessibilityValue(durationName(minutes))
    }

    // The dial and the text buttons share one clock. A second tap pauses
    // without discarding elapsed time or logging a partial session.
    private func toggleClock() {
        let now = Date.now
        library.change { vault in
            if let session = vault.session {
                if session.left(at: now) == 0 { try vault.endFocus(now: now, record: true) }
                else { vault.session?.toggle(at: now) }
            } else {
                let task = selection.flatMap { vault.book.items[$0] }
                guard selection == nil || task?.open == true else {
                    throw ZenError("Choose an open task or use Open focus.")
                }
                vault.session = FocusSession(minutes: minutes, task: task, now: now)
            }
        }
    }

    private func dial(_ session: FocusSession?) -> some View {
        let running = session?.end != nil
        let action = session == nil ? "Start" : running ? "Pause" : "Resume"
        return TimelineView(.animation(minimumInterval: 1, paused: !running)) { frame in
            let seconds = Int(ceil(session?.left(at: frame.date) ?? Double(minutes * 60)))
            let total = session?.planned ?? minutes * 60
            Button(action: toggleClock) {
                ZStack {
                    Circle().fill(.black.opacity(0.24)).overlay(Circle().stroke(.white.opacity(0.38)))
                    Circle().inset(by: 8).stroke(.white.opacity(0.5), lineWidth: 0.7)
                        .scaleEffect(!reduced && breathe && running ? 0.91 : 1)
                    Circle().trim(from: 0, to: 1 - Double(seconds) / Double(max(total, 1)))
                        .stroke(desk.scene.highlight, style: StrokeStyle(lineWidth: 3.5, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                    VStack(spacing: 12) {
                        Text(String(format: "%02d:%02d", seconds/60, seconds%60))
                            .font(.system(size: 56, weight: .light, design: .rounded)).monospacedDigit()
                            .lineLimit(1).minimumScaleFactor(0.5)
                        Label(action, systemImage: running ? "pause.fill" : "play.fill")
                            .font(.subheadline.weight(.semibold)).foregroundStyle(desk.scene.highlight)
                    }
                    .padding(.horizontal, 22)
                }
                .aspectRatio(1, contentMode: .fit).frame(maxWidth: 270).contentShape(Circle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(action + " focus timer")
            .accessibilityValue(Duration.seconds(seconds).formatted(.units(allowed: [.minutes, .seconds], width: .wide)))
            .accessibilityIdentifier("focus-dial")
        }
        .padding(.horizontal, 14)
    }

    var body: some View {
        ZStack {
            Scenery().ignoresSafeArea()
            Color.black.opacity(0.26).ignoresSafeArea()
            ScrollView {
                VStack(spacing: 18) {
                    let session = library.vault.session
                    if let session {
                        Text(session.taskID.flatMap { library.book.items[$0]?.title } ?? "Open focus")
                            .font(.system(.title2, design: .serif)).multilineTextAlignment(.center).lineLimit(2)
                    } else {
                        Picker("Focus task", selection: $selection) {
                            Text("Open focus").tag(Int?.none)
                            ForEach(Order.agenda.sorted(library.book.items.values.filter(\.open))) { row in
                                Text(row.title).tag(Optional(row.id))
                            }
                        }.tint(.white)
                    }
                    dial(session)
                    if let session {
                        HStack(spacing: 14) {
                            Button(session.end == nil ? "Resume" : "Pause", action: toggleClock)
                                .buttonStyle(.borderedProminent).foregroundStyle(Color.ink)
                            Button("End session") { stop = true }.buttonStyle(.bordered)
                        }.controlSize(.large)
                    } else {
                        ViewThatFits(in: .horizontal) {
                            HStack(spacing: 20) { durationMenu; adjustment }.fixedSize(horizontal: true, vertical: false)
                            VStack(spacing: 8) { durationMenu; adjustment }
                        }
                        Button("Start focus", action: toggleClock)
                            .buttonStyle(.borderedProminent).foregroundStyle(Color.ink)
                            .controlSize(.large).accessibilityIdentifier("start-focus")
                    }
                    Button {
                        sound.toggleListening(desk.scene, mix: library.settings.mix)
                    } label: {
                        Label(sound.song != nil || sound.engaged ? sound.listeningTitle : "Play \(library.settings.mix.title(in: desk.scene))",
                              systemImage: sound.songLoading ? "stop.fill" : sound.listening ? "pause.fill" : "music.note")
                            .multilineTextAlignment(.center)
                    }.frame(minHeight: 44)
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 22) { SoundscapeLink(); MySongsLink() }.fixedSize(horizontal: true, vertical: false)
                        VStack(spacing: 4) { SoundscapeLink(); MySongsLink() }
                    }.font(.subheadline.weight(.medium))
                    let linked = session.map { $0.taskID != nil } ?? (selection != nil)
                    Text(linked
                         ? "Whole minutes go to the selected task. You can close this view while the clock runs."
                         : "Open focus minutes appear in Activity on this device. You can close this view while the clock runs.")
                        .font(.footnote).foregroundStyle(.white.opacity(0.83)).multilineTextAlignment(.center)
                }.padding(26).buttonBorderShape(.capsule)
            }.scrollBounceBehavior(.basedOnSize)
        }
        .navigationTitle("Focus").navigationBarTitleDisplayMode(.inline)
        .onAppear {
            guard !prepared else { return }
            prepared = true
            minutes = library.settings.focusMinutes
            selection = desk.selection.flatMap { library.book.items[$0]?.open == true ? $0 : nil }
            if !reduced { withAnimation(.easeInOut(duration: 4.5).repeatForever(autoreverses: true)) { breathe = true } }
        }
        .confirmationDialog("End this session?", isPresented: $stop, titleVisibility: .visible) {
            Button("Log whole minutes") { library.change { try $0.endFocus(record: true) } }
            Button("Discard time", role: .destructive) { library.change { try $0.endFocus(record: false) } }
        }
    }
}
