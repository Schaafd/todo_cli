import SwiftUI
import Metal
import UIKit

/// Keep the UIKit-backed controls in the live tree. A layer effect applied
/// directly to a Menu, Picker or ScrollView can replace it with a warning
/// tile, even with the effect disabled. Only warp a disposable image.
@MainActor
final class PortalSurface {
    weak var anchor: UIView?

    func snapshot() -> UIImage? {
        guard let window = anchor?.window, window.windowScene?.activationState == .foregroundActive,
              let root = window.rootViewController, root.presentedViewController == nil,
              let view = root.viewIfLoaded, view.window === window, !view.bounds.isEmpty else { return nil }
        // Render just our root view. Never read other windows or save pixels
        // to disk. Limit the longest edge on unfolded and external displays.
        let bounds = view.bounds
        let format = UIGraphicsImageRendererFormat()
        format.scale = min(view.traitCollection.displayScale, 1760 / max(bounds.width, bounds.height))
        format.opaque = true
        format.preferredRange = .standard
        var complete = false
        let frame = UIGraphicsImageRenderer(size: bounds.size, format: format).image { _ in
            complete = view.drawHierarchy(in: CGRect(origin: .zero, size: bounds.size), afterScreenUpdates: false)
        }
        return complete ? frame : nil
    }
}

struct PortalAnchor: UIViewRepresentable {
    let surface: PortalSurface
    func makeUIView(context: Context) -> UIView {
        let marker = UIView()
        marker.isUserInteractionEnabled = false
        marker.accessibilityElementsHidden = true
        surface.anchor = marker
        return marker
    }
    func updateUIView(_ uiView: UIView, context: Context) {}
}

/// The new list stays interactive throughout the transition. Animate it
/// independently of the outgoing pixels, with the same moving focal point.
struct PortalPass: ViewModifier, Animatable {
    let style: PortalStyle
    let active: Bool
    let origin: UnitPoint
    let frame: UIImage?
    var amount: Double
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }

    func body(content: Content) -> some View {
        let warp = active && style.warps && amount < 1
        let lift = warp ? sin(amount * .pi) : 0
        content
            .scaleEffect(1 + lift * (style == .ripple ? 0.04 : 0.10), anchor: origin)
            .rotationEffect(.degrees(style == .vortex ? lift * -6 : 0), anchor: origin)
            .overlay {
                if warp {
                    GeometryReader { geo in
                        ZStack {
                            if let frame {
                                Image(uiImage: frame).resizable()
                                    .frame(width: geo.size.width, height: geo.size.height)
                                    .modifier(PortalRefraction(style: style, origin: origin, size: geo.size, amount: amount))
                                    .mask {
                                        Rectangle().overlay {
                                            Aperture(origin: origin, amount: amount).blendMode(.destinationOut)
                                        }.compositingGroup()
                                    }
                            }
                            PortalLight(style: style, origin: origin, amount: amount).opacity(lift)
                        }
                    }
                    .ignoresSafeArea()
                    .allowsHitTesting(false).accessibilityHidden(true)
                    .transition(.identity)
                }
            }
    }
}

/// Safe for static artwork or a single Image only. Never wrap live controls.
struct PortalRefraction: ViewModifier, Animatable {
    #if ZEN_PREVIEW
    private static let useShader = false
    #else
    private static let useShader = MTLCreateSystemDefaultDevice() != nil
    #endif
    let style: PortalStyle
    let origin: UnitPoint
    let size: CGSize
    var amount: Double
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }

    @ViewBuilder func body(content: Content) -> some View {
        if amount > 0 && amount < 1 && style.warps {
            if Self.useShader {
                let variant: Float = style == .vortex ? 1 : (style == .ripple ? 2 : 0)
                let shader = ShaderLibrary.zenPortal(
                    .float2(size), .float2(CGPoint(x: origin.x * size.width, y: origin.y * size.height)),
                    .float(Float(amount)), .float(variant))
                content.layerEffect(shader, maxSampleOffset: CGSize(width: 108, height: 108))
            } else {
                let lift = sin(amount * .pi)
                content.scaleEffect(1 + lift * 0.08, anchor: origin)
                    .rotationEffect(.degrees(style == .vortex ? lift * 7 : 0), anchor: origin)
            }
        } else {
            content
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
