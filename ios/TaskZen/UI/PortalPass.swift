import SwiftUI
import Metal

/// Animate the entire workspace, including the task rows and bottom controls.
/// No display link, shader sampling or offscreen rendering is needed at rest.
struct PortalPass: ViewModifier, Animatable {
    #if ZEN_PREVIEW
    private static let useShader = false
    #else
    private static let useShader = MTLCreateSystemDefaultDevice() != nil
    #endif
    let style: PortalStyle
    let active: Bool
    let origin: UnitPoint
    let size: CGSize
    var amount: Double
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }

    private var warp: Bool { active && style.warps && amount > 0 && amount < 1 }
    private var lift: Double { warp ? sin(amount * .pi) : 0 }

    func body(content: Content) -> some View {
        refract(content)
            .overlay {
                if warp {
                    PortalLight(style: style, origin: origin, amount: amount)
                        .opacity(lift).allowsHitTesting(false).accessibilityHidden(true)
                }
            }
    }

    @ViewBuilder private func refract(_ content: Content) -> some View {
        if !Self.useShader {
            // The command-line preview and some virtual displays have no Metal pipeline.
            content.scaleEffect(1 + lift * 0.08, anchor: origin)
                .rotationEffect(.degrees(style == .vortex ? lift * 7 : 0), anchor: origin)
        } else {
            let variant: Float = style == .vortex ? 1 : (style == .ripple ? 2 : 0)
            let shader = ShaderLibrary.zenPortal(
                .float2(size), .float2(CGPoint(x: origin.x * size.width, y: origin.y * size.height)),
                .float(Float(amount)), .float(variant))
            content.layerEffect(shader, maxSampleOffset: CGSize(width: 108, height: 108), isEnabled: warp)
        }
    }
}

private struct PortalLight: View {
    let style: PortalStyle
    let origin: UnitPoint
    let amount: Double

    var body: some View {
        let colors: [Color] = style == .ripple
            ? [.sky, .jade, .cyan, .white, .blue, .sky]
            : [.cyan, .mint, .yellow, .orange, .pink, .purple, .blue, .cyan]
        let spectrum = AngularGradient(colors: colors, center: origin,
                                       angle: .degrees((style == .vortex ? -280 : 120) * amount))
        ZStack {
            Aperture(origin: origin, amount: amount)
                .stroke(spectrum, lineWidth: 48)
                .blur(radius: 25).opacity(0.6)
            ForEach(0..<3, id: \.self) { band in
                let progress = max(0, amount - Double(band) * (style == .ripple ? 0.052 : 0.018))
                Aperture(origin: origin, amount: progress)
                    .stroke(spectrum, lineWidth: band == 0 ? 3 : 1.3)
                    .opacity(band == 0 ? 0.97 : 0.53)
            }
        }.blendMode(.screen)
    }
}
