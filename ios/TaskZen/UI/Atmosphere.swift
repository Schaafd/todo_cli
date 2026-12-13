import SwiftUI

extension Color {
    static let ink = Color(red: 0.026, green: 0.075, blue: 0.103)
    static let cream = Color(red: 1, green: 0.967, blue: 0.89)
    static let sun = Color(red: 1, green: 0.75, blue: 0.53)
    static let jade = Color(red: 0.54, green: 0.96, blue: 0.83)
    static let sky = Color(red: 0.55, green: 0.82, blue: 1)
    static let lilac = Color(red: 0.8, green: 0.73, blue: 1)
    static let coral = Color(red: 1, green: 0.63, blue: 0.61)
    static let console = Color(red: 0.043, green: 0.061, blue: 0.104)
    static let dim = Color(red: 0.68, green: 0.74, blue: 0.81)
}

extension Sanctuary {
    var panorama: Image { Image(uiImage: UIImage(named: rawValue + "Wide.jpg") ?? UIImage()) }
    var art: Image { Image(uiImage: UIImage(named: rawValue + ".jpg") ?? UIImage()) }
    var shade: Color {
        switch self {
        case .tarn: return Color(red: 0.01, green: 0.073, blue: 0.104)
        case .tide: return Color(red: 0.073, green: 0.053, blue: 0.137)
        case .grove: return Color(red: 0.025, green: 0.078, blue: 0.059)
        case .dune: return Color(red: 0.13, green: 0.058, blue: 0.055)
        }
    }
    var highlight: Color {
        switch self {
        case .tarn: return Color(red: 0.7, green: 0.95, blue: 0.91)
        case .grove: return Color(red: 0.84, green: 0.95, blue: 0.67)
        case .tide: return Color(red: 0.88, green: 0.81, blue: 1.0)
        case .dune: return Color(red: 1.0, green: 0.84, blue: 0.68)
        }
    }
}

extension Priority {
    var tint: Color {
        switch self {
        case .critical: return .coral
        case .high: return .sun
        case .medium: return .sky
        case .low: return .lilac
        }
    }
}

struct Mark: View {
    var size: CGFloat = 28
    var body: some View {
        ZStack {
            Circle().trim(from: 0.015, to: 0.90)
                .stroke(Color.cream, style: StrokeStyle(lineWidth: size * 0.091, lineCap: .round))
                .rotationEffect(.degrees(-10))
            Image(systemName: "checkmark")
                .font(.system(size: size * 0.6, weight: .semibold, design: .rounded))
                .foregroundStyle(Color.cream).offset(x: size * 0.095, y: -size * 0.01)
            Circle().fill(Color.sun).frame(width: size * 0.17, height: size * 0.17)
                .offset(x: -size * 0.104, y: -size * 0.135)
        }.frame(width: size, height: size).accessibilityHidden(true)
    }
}

struct SurfaceButton: View {
    var symbol: String
    var title: String
    var tint: Color = .white
    var filled = false
    var action: () -> Void
    var body: some View {
        Button(action: action) {
            Image(systemName: symbol)
                .font(.system(size: 17, weight: .medium)).foregroundStyle(tint)
                .frame(width: 44, height: 44)
                .background(.white.opacity(filled ? 0.18 : 0.055), in: Circle())
                .overlay(Circle().strokeBorder(.white.opacity(0.18), lineWidth: 0.7))
                .contentShape(Circle())
        }.buttonStyle(.plain).accessibilityLabel(title)
    }
}

struct Scenery: View {
    @EnvironmentObject private var desk: Desk
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        GeometryReader { geo in
            ZStack {
                if let old = desk.previousScene {
                    landscape(old, in: geo.size)
                        .overlay(old.shade.opacity(0.26))
                }
                landscape(desk.scene, in: geo.size)
                    .mask {
                        if desk.previousScene == nil { Color.white }
                        else { Aperture(origin: desk.sceneOrigin, amount: desk.reveal) }
                    }
                if desk.previousScene != nil {
                    Aperture(origin: desk.sceneOrigin, amount: desk.reveal)
                        .stroke(desk.scene.highlight, lineWidth: 1.2)
                        .opacity(0.75 * (1 - desk.reveal))
                        .shadow(color: desk.scene.highlight, radius: 9)
                }
            }
        }
        .accessibilityHidden(true).allowsHitTesting(false)
    }

    private func landscape(_ scene: Sanctuary, in size: CGSize) -> some View {
        let darken = library.settings.contrast || contrast == .increased || opaque
        let wide = size.width > 0.74 * size.height
        let bright = scene == .dune || scene == .grove
        return (wide ? scene.panorama : scene.art).resizable().scaledToFill()
            .frame(width: max(0, size.width), height: max(0, size.height), alignment: .center)
            .clipped()
            .overlay {
                LinearGradient(stops: [
                    .init(color: scene.shade.opacity(darken ? 0.90 : 0.46), location: 0),
                    .init(color: scene.shade.opacity(darken ? 0.86 : bright ? 0.55 : 0.43), location: 0.27),
                    .init(color: darken ? scene.shade.opacity(0.40) : .clear, location: wide ? 0.4 : 0.36),
                    .init(color: .clear, location: wide ? 0.55 : 0.40),
                    .init(color: scene.shade.opacity(darken ? 1 : 0.68), location: wide ? 0.72 : 0.52),
                    .init(color: scene.shade.opacity(darken ? 1 : 0.87), location: wide ? 0.88 : 0.72),
                    .init(color: scene.shade.opacity(0.97), location: 1)
                ], startPoint: .top, endPoint: .bottom)
            }
    }
}

struct Aperture: Shape {
    let origin: UnitPoint
    var amount: Double
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }
    func path(in rect: CGRect) -> Path {
        let radius = hypot(rect.width * max(origin.x, 1-origin.x), rect.height * max(origin.y, 1-origin.y)) * amount
        return Path(ellipseIn: CGRect(x: origin.x * rect.width - radius, y: origin.y * rect.height - radius,
                                      width: radius * 2, height: radius * 2))
    }
}

/// The overlay lives outside the list so a task can leave the current view
/// immediately. SwiftUI interpolates three rings, with no per-frame app timer.
struct CompletionWave: View {
    var pulse: Pulse
    var color: Color

    var body: some View {
        GeometryReader { proxy in
            let size = proxy.size
            let point = pulse.point == .zero ? CGPoint(x: size.width / 2, y: size.height / 2) : pulse.point
            let extent = max(180, hypot(max(point.x, size.width - point.x), max(point.y, size.height - point.y)))
            TimelineView(.animation(minimumInterval: 1.0 / 60)) { frame in
                Wavefronts(phase: max(0, frame.date.timeIntervalSince(pulse.start)),
                           extent: extent, color: color)
                    .position(point)
            }
        }
        .transition(.identity)
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }
}

private struct Wavefronts: View {
    let phase: Double
    let extent: CGFloat
    let color: Color

    var body: some View {
        ZStack {
            ForEach(0..<3, id: \.self) { index in
                let t = min(1, max(0, (phase - Double(index) * 0.10) / 1.04))
                let radius = 12 + (1 - pow(1 - t, 1.55)) * extent
                let tint = color.opacity((1 - t) * (index == 0 ? 0.86 : 0.40))
                Circle()
                    .fill(RadialGradient(
                        colors: [.clear, tint.opacity(index == 0 ? 0.18 : 0.08)],
                        center: .center, startRadius: radius * 0.73, endRadius: radius))
                    .overlay(Circle().stroke(tint, lineWidth: 1.9 - t))
                    .frame(width: radius * 2, height: radius * 2)
            }
            Image(systemName: "checkmark")
                .font(.system(size: 14, weight: .bold))
                .foregroundStyle(Color.ink).frame(width: 26, height: 26)
                .background(color, in: Circle())
                .scaleEffect(0.9 + 0.26 * min(1, phase * 7))
                .opacity(min(1, max(0, 1.25 - phase * 8)))
        }
    }
}

struct CircularPhoto: View {
    let scene: Sanctuary
    var size: CGFloat
    var active = false
    var body: some View {
        scene.art
            .resizable().scaledToFill()
            .frame(width: size, height: size)
            .clipShape(Circle())
            .overlay(Circle().strokeBorder(.white.opacity(0.46), lineWidth: 0.7))
            .padding(4)
            .overlay(Circle().strokeBorder(active ? scene.highlight : Color.white.opacity(0.17),
                                           lineWidth: active ? 2 : 0.8))
            .accessibilityHidden(true)
    }
}

struct QuoteLine: View {
    @EnvironmentObject private var desk: Desk
    @Environment(\.accessibilityReduceMotion) private var reduced
    private static let lines = [
        "Give one thing your whole attention.", "There is room to begin again.",
        "Small steps still make a path.", "Let the rest wait its turn.",
        "Start where your feet are.", "Leave a little sky in your day.",
        "A quiet minute belongs to you.", "Make time for the unhurried things.",
        "Begin with what matters.", "Even a river takes the long way.",
        "One breath. Then one small thing.", "There is still time to go slowly.",
        "The next step can be a small one.", "There’s no hurry in a growing tree."
    ]
    var body: some View {
        let day = Day.calendar.ordinality(of: .day, in: .year, for: desk.date) ?? 1
        let quote = Self.lines[(day + desk.quoteOffset) % Self.lines.count]
        Button {
            withAnimation(reduced ? nil : .easeInOut(duration: 0.48)) { desk.quoteOffset += 1 }
        } label: {
            Text(quote).font(.subheadline).multilineTextAlignment(.center).foregroundStyle(.white.opacity(0.93))
                .id(quote).transition(.opacity).frame(minHeight: 44)
                .shadow(color: .black.opacity(0.90), radius: 3, y: 1)
                .background(Capsule().fill(.black.opacity(0.16)).blur(radius: 13))
        }.buttonStyle(.plain).accessibilityHint("Show another reflection")
    }
}

struct ErrorPresenter: ViewModifier {
    @ObservedObject var library: Library
    func body(content: Content) -> some View {
        content.alert("Task Zen", isPresented: Binding(get: { library.error != nil }, set: { if !$0 { library.error = nil } })) {
            Button("OK", role: .cancel) { library.error = nil }
        } message: { Text(library.error ?? "") }
    }
}
