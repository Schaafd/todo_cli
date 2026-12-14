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
        format.scale = min(view.traitCollection.displayScale, 2.25, 1800 / max(bounds.width, bounds.height))
        format.opaque = true
        format.preferredRange = .standard
        var complete = false
        let frame = UIGraphicsImageRenderer(size: bounds.size, format: format).image { _ in
            complete = view.drawHierarchy(in: CGRect(origin: .zero, size: bounds.size), afterScreenUpdates: true)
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

extension PortalStyle {
    func animation(at pace: PortalPace, reveal: PortalReveal = .flow) -> Animation {
        let time = duration(at: pace, reveal: reveal)
        // The physics in Metal uses elapsed time, including the acceleration
        // of the falling drop. A second easing curve would speed up the fall.
        return self == .dissolve ? .easeInOut(duration: time) : .linear(duration: time)
    }

    func focalPoint(_ origin: UnitPoint) -> UnitPoint {
        guard self == .ripple else { return origin }
        // Land a little above the task rows. On a project thumbnail, keep
        // the chosen side but leave room for the drop above the impact.
        return UnitPoint(x: min(0.83, max(0.17, origin.x)),
                         y: min(0.65, max(0.32, origin.y - 0.04)))
    }
}

struct PortalPass: ViewModifier, Animatable {
    let style: PortalStyle
    let active: Bool
    let origin: UnitPoint
    let frame: UIImage?
    var amount: Double
    var reveal: PortalReveal = .flow
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }

    func body(content: Content) -> some View {
        content.overlay {
            if active, let frame, amount < 1 {
                GeometryReader { geo in
                    Image(uiImage: frame).resizable()
                        .frame(width: geo.size.width, height: geo.size.height)
                        .modifier(PortalRefraction(style: style, origin: origin, size: geo.size,
                                                   outgoing: true, completion: false, amount: amount, reveal: reveal))
                }
                .ignoresSafeArea()
                .allowsHitTesting(false).accessibilityHidden(true)
                .transition(.identity)
            }
        }
    }
}

/// Only apply this to an image or scenery. UIKit-backed controls stay in
/// the unfiltered layer so scrolling, drag and drop and VoiceOver stay live.
struct PortalRefraction: ViewModifier, Animatable {
    static let useShader = MTLCreateSystemDefaultDevice() != nil &&
        Bundle.main.url(forResource: "default", withExtension: "metallib") != nil

    /// All four effects have the same function signature. Warm the pipeline
    /// in the background to reduce the risk of missing the first few frames.
    static func prepare() async {
        guard #available(iOS 18, macCatalyst 18, *), useShader else { return }
        let sample = Self(style: .ripple, origin: .center, size: CGSize(width: 1, height: 1),
                          outgoing: true, completion: false, amount: 0)
        // iOS can still compile on demand if this optional warmup is cancelled.
        try? await sample.shader.compile(as: .layerEffect)
    }

    let style: PortalStyle
    let origin: UnitPoint
    let size: CGSize
    let outgoing: Bool
    let completion: Bool
    var amount: Double
    var reveal: PortalReveal = .flow
    var animatableData: Double {
        get { amount }
        set { amount = newValue }
    }

    private var shader: Shader {
        let variant: Float = completion ? 3 : (style == .vortex ? 1 : (style == .ripple ? 2 : 0))
        let phase = reveal.phases(at: amount, style: style)
        return ShaderLibrary.zenPortal(
            .float2(size), .float2(CGPoint(x: origin.x * size.width, y: origin.y * size.height)),
            .float(Float(phase.motion)), .float(variant), .float(outgoing && reveal == .flow ? 1.0 : 0.0))
    }

    @ViewBuilder func body(content: Content) -> some View {
        let phase = reveal.phases(at: amount, style: style)
        if phase.motion > 0 && phase.motion < 1 && style.warps && Self.useShader {
            // Includes the bead's inverted image and Prism's spectral split.
            let padding: CGFloat = completion ? 12 : (style == .ripple ? 36 : 52)
            content.layerEffect(shader, maxSampleOffset: CGSize(width: padding, height: padding))
                .transition(.identity)
        } else {
            // Without Metal, dissolve over the full interval so a user
            // never has to wait on a still image for the waves to pass.
            let opacity = Self.useShader ? phase.opacity : 1 - min(1, max(0, amount))
            content.opacity(outgoing ? opacity : 1)
                .transition(.identity)
        }
    }
}
