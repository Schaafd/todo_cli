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
    var shade: Color {
        if let solid { return solid }
        switch music {
        case .tide: return Color(red: 0.073, green: 0.053, blue: 0.137)
        case .grove: return Color(red: 0.025, green: 0.078, blue: 0.059)
        case .dune: return Color(red: 0.13, green: 0.058, blue: 0.055)
        default: return Color(red: 0.01, green: 0.073, blue: 0.104)
        }
    }
    var highlight: Color {
        switch music {
        case .grove: return Color(red: 0.84, green: 0.95, blue: 0.67)
        case .tide: return Color(red: 0.88, green: 0.81, blue: 1.0)
        case .dune: return Color(red: 1.0, green: 0.84, blue: 0.68)
        default: return Color(red: 0.7, green: 0.95, blue: 0.91)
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
            let drop = desk.previousScene == nil ? desk.pulse : nil
            let rect = geo.frame(in: .named("workspace"))
            let center = drop.map { $0.origin(in: rect) } ?? desk.sceneOrigin
            let backdrop = desk.previousScene != nil && desk.portalFrame == nil
            ZStack {
                if let old = desk.previousScene, desk.portalFrame == nil {
                    landscape(old, in: geo.size)
                }
                landscape(desk.scene, in: geo.size)
                    .mask {
                        if desk.previousScene == nil || desk.portalFrame != nil { Color.white }
                        else if desk.motion == .dissolve { Color.white.opacity(desk.reveal) }
                        else { Aperture(origin: desk.sceneOrigin, amount: desk.reveal) }
                    }
            }
            .modifier(PortalRefraction(style: drop == nil ? desk.motion : .ripple, origin: center,
                                       size: geo.size, outgoing: false, completion: drop != nil,
                                       amount: drop?.amount ?? (backdrop ? desk.reveal : 1)))
        }
        .accessibilityHidden(true).allowsHitTesting(false)
    }

    private func landscape(_ scene: Sanctuary, in size: CGSize) -> some View {
        let darken = library.settings.contrast || contrast == .increased || opaque
        let wide = size.width > 0.74 * size.height
        let bright = scene == .dune || scene == .grove || scene.premium
        let shade = darken && scene.solid != nil ? Color.black : scene.shade
        return SceneArt(scene: scene, panorama: wide)
            .frame(width: max(0, size.width), height: max(0, size.height), alignment: .center)
            .clipped()
            .overlay {
                LinearGradient(stops: [
                    .init(color: shade.opacity(darken ? 0.90 : bright ? 0.63 : 0.46), location: 0),
                    .init(color: shade.opacity(darken ? 0.86 : bright ? 0.61 : 0.43), location: 0.27),
                    .init(color: darken ? shade.opacity(0.76) : .clear, location: wide ? 0.4 : 0.36),
                    .init(color: darken ? shade.opacity(0.75) : .clear, location: wide ? 0.55 : 0.40),
                    .init(color: shade.opacity(darken ? 1 : 0.68), location: wide ? 0.72 : 0.52),
                    .init(color: shade.opacity(darken ? 1 : 0.87), location: wide ? 0.88 : 0.72),
                    .init(color: shade.opacity(0.97), location: 1)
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

extension Pulse {
    // Touches use workspace coordinates. The photograph extends under
    // the safe areas, so its local origin differs from the list's.
    func origin(in rect: CGRect) -> UnitPoint {
        guard point != .zero, rect.width > 0, rect.height > 0 else { return .center }
        return UnitPoint(x: min(1, max(0, (point.x - rect.minX) / rect.width)),
                         y: min(1, max(0, (point.y - rect.minY) / rect.height)))
    }
}

/// Animate only these highlights and the photograph beneath the list. A
/// completed row can disappear immediately without interrupting the water.
struct CompletionWave: View, Animatable {
    var pulse: Pulse
    var color: Color
    var animatableData: Double {
        get { pulse.amount }
        set { pulse.amount = newValue }
    }

    var body: some View {
        let t = min(1, max(0, pulse.amount))
        GeometryReader { proxy in
            let size = proxy.size
            let origin = pulse.origin(in: proxy.frame(in: .named("workspace")))
            let center = CGPoint(x: origin.x * size.width, y: origin.y * size.height)
            let reach = hypot(max(center.x, size.width - center.x), max(center.y, size.height - center.y))
            Canvas { context, _ in
                // A narrow sunlit edge with a darker hollow immediately behind it.
                let spacing = min(125, max(56, min(size.width, size.height) * 0.21))
                for i in 0..<3 {
                    let radius = 8 + t * reach - CGFloat(i) * spacing
                    guard radius > 0 else { continue }
                    let fade = (1 - t) * min(1, radius / 24) * pow(0.62, Double(i))
                    let diameter = radius * 2
                    let circle = Path(ellipseIn: CGRect(x: center.x - radius, y: center.y - radius,
                                                       width: diameter, height: diameter))
                    let gradient = Gradient(stops: [
                        .init(color: .clear, location: 0),
                        .init(color: .black.opacity(0.12 * fade), location: 0.45),
                        .init(color: color.opacity(0.22 * fade), location: 0.88),
                        .init(color: .white.opacity(0.52 * fade), location: 1)
                    ])
                    context.fill(circle, with: .radialGradient(gradient, center: center,
                                                              startRadius: max(0, radius - 26), endRadius: radius))
                    context.stroke(circle, with: .color(color.opacity(fade * 0.8)), lineWidth: 1.2)
                }
            }
            Image(systemName: "checkmark")
                .font(.system(size: 14, weight: .bold))
                .foregroundStyle(Color.ink).frame(width: 26, height: 26)
                .background(color, in: Circle())
                .scaleEffect(0.82 + 0.32 * min(1, t * 4))
                .opacity(min(1, max(0, (0.55 - t) * 5)))
                .position(center)
        }
        .transition(.identity)
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }
}

struct CircularPhoto: View {
    let scene: Sanctuary
    var size: CGFloat
    var active = false
    var body: some View {
        SceneArt(scene: scene, thumbnail: true)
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
            withAnimation(reduced ? nil : .easeOut(duration: 0.19)) { desk.quoteOffset += 1 }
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
