import SwiftUI

/// Keep navigation and floating actions separate from the task surface.
/// Each group shares a renderer. Buttons retain their own accessibility
/// elements and hit areas even when their backgrounds flow together.
extension View {
    func zenGlass<S: InsettableShape>(_ shape: S, tint: Color? = nil,
                                      prominent: Bool = false, interactive: Bool = true) -> some View {
        modifier(Chrome(shape: shape, tint: tint, prominent: prominent, interactive: interactive))
    }

    @ViewBuilder func zenGlassGroup(spacing: CGFloat = 4) -> some View {
        if #available(iOS 26, macCatalyst 26, *) {
            GlassEffectContainer(spacing: spacing) { self }
        } else {
            self
        }
    }

    @ViewBuilder func zenSheet() -> some View {
        if #available(iOS 26, macCatalyst 26, *) {
            self
        } else {
            presentationBackground(.regularMaterial)
        }
    }
}

private struct Chrome<S: InsettableShape>: ViewModifier {
    let shape: S
    let tint: Color?
    let prominent: Bool
    let interactive: Bool
    @EnvironmentObject private var library: Library
    @Environment(\.accessibilityReduceTransparency) private var opaque
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.colorSchemeContrast) private var contrast

    @ViewBuilder func body(content: Content) -> some View {
        if opaque || contrast == .increased || library.settings.contrast {
            content
                .background(prominent ? (tint ?? .cream) : .ink, in: shape)
                .overlay(shape.strokeBorder(.white.opacity(0.55), lineWidth: 1))
        } else if #available(iOS 26, macCatalyst 26, *) {
            content.glassEffect(.regular.tint(tint).interactive(interactive && !reduced), in: shape)
        } else {
            content
                .background(tint ?? .clear, in: shape)
                .background(.thinMaterial, in: shape)
                .overlay(shape.strokeBorder(.white.opacity(prominent ? 0.45 : 0.2), lineWidth: 0.8))
        }
    }
}
