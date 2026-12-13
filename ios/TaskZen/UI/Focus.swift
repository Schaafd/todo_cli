import SwiftUI

struct FocusView: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @EnvironmentObject private var sound: Sound
    @State private var minutes = 25
    @State private var selection: Int?
    @State private var stop = false
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var breathe = false

    var body: some View {
        ZStack {
            Scenery().ignoresSafeArea()
            Color.black.opacity(0.26).ignoresSafeArea()
            ScrollView {
                VStack(spacing: 26) {
                    let session = library.vault.session
                    if let session {
                        Text(session.taskID.flatMap { library.book.items[$0]?.title } ?? "Open focus")
                            .font(.system(.title2, design: .serif)).multilineTextAlignment(.center)
                    } else {
                        Picker("Focus task", selection: $selection) {
                            Text("Open focus").tag(Int?.none)
                            ForEach(library.book.items.values.filter(\.open).sorted(by: Order.agenda.precedes)) { row in
                                Text(row.title).tag(Optional(row.id))
                            }
                        }.tint(.white).accessibilityLabel("Choose a task to focus on")
                    }
                    TimelineView(.periodic(from: .now, by: 1)) { frame in
                        let seconds = Int(ceil(session?.left(at: frame.date) ?? Double(minutes * 60)))
                        let total = session?.planned ?? minutes * 60
                        ZStack {
                            Circle().fill(.black.opacity(0.24)).overlay(Circle().stroke(.white.opacity(0.38)))
                            Circle().inset(by: 8).stroke(.white.opacity(0.5), lineWidth: 0.7)
                                .scaleEffect(!reduced && breathe && session?.end != nil ? 0.91 : 1)
                            Circle().trim(from: 0, to: 1-Double(seconds)/Double(max(total, 1)))
                                .stroke(desk.scene.highlight, style: StrokeStyle(lineWidth: 3.5, lineCap: .round))
                                .rotationEffect(.degrees(-90))
                            VStack(spacing: 10) {
                                Text(String(format: "%02d:%02d", seconds/60, seconds%60))
                                    .font(.system(size: 56, weight: .light, design: .rounded)).monospacedDigit()
                                    .minimumScaleFactor(0.75)
                                Text(session == nil ? "READY" : session?.end == nil ? "PAUSED" : "FOCUS")
                                    .font(.caption).tracking(3)
                            }
                        }.frame(maxWidth: 270).aspectRatio(1, contentMode: .fit).padding(.horizontal, 14)
                    }
                    if let session {
                        HStack(spacing: 14) {
                            Button(session.end == nil ? "Resume" : "Pause") {
                                library.change { $0.session?.toggle() }
                            }.buttonStyle(.borderedProminent).foregroundStyle(Color.ink)
                            Button("End session") { stop = true }.buttonStyle(.bordered)
                        }.controlSize(.large)
                    } else {
                        Stepper("\(minutes) minutes", value: $minutes, in: 1...120).frame(maxWidth: 250)
                        Button("Start focus") {
                            library.change {
                                $0.session = FocusSession(minutes: minutes, task: selection.flatMap { library.book.items[$0] })
                            }
                        }.buttonStyle(.borderedProminent).foregroundStyle(Color.ink)
                            .controlSize(.large).accessibilityIdentifier("start-focus")
                    }
                    Button {
                        sound.toggle(desk.scene, volume: library.settings.volume)
                    } label: {
                        Label(sound.playing ? "Pause music" : "Play \(desk.scene.score)", systemImage: sound.playing ? "pause.fill" : "music.note")
                    }.frame(minHeight: 44)
                    Text("Whole minutes go to the selected task. You can close this view while the clock runs.")
                        .font(.footnote).foregroundStyle(.white.opacity(0.83)).multilineTextAlignment(.center)
                }.padding(26).buttonBorderShape(.capsule)
            }.scrollBounceBehavior(.basedOnSize)
        }
        .navigationTitle("Focus").navigationBarTitleDisplayMode(.inline)
        .onAppear {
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
