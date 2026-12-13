import SwiftUI
import ImageIO

/// The gallery and portal circles share small decoded images. Only the
/// background itself needs a full-resolution photo.
@MainActor
private enum SceneThumbnails {
    static let cache: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.totalCostLimit = 14 * 1024 * 1024
        return cache
    }()

    static func load(_ asset: String) -> UIImage? {
        if let image = cache.object(forKey: asset as NSString) { return image }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceThumbnailMaxPixelSize: 512,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true
        ]
        guard let file = Bundle.main.url(forResource: asset, withExtension: "jpg"),
              let source = CGImageSourceCreateWithURL(file as CFURL, nil),
              let preview = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        let image = UIImage(cgImage: preview)
        cache.setObject(image, forKey: asset as NSString, cost: preview.bytesPerRow * preview.height)
        return image
    }
}

struct SceneArt: View {
    let scene: Sanctuary
    var panorama = false
    var thumbnail = false

    private var image: UIImage? {
        let asset = scene.rawValue + (panorama && !scene.premium ? "Wide" : "")
        if thumbnail, let small = SceneThumbnails.load(asset) { return small }
        return UIImage(named: asset + ".jpg")
    }

    var body: some View {
        Group {
            if scene.photo, let photo = image {
                GeometryReader { frame in
                    Image(uiImage: photo).resizable().scaledToFill()
                        .frame(width: frame.size.width, height: frame.size.height)
                        .clipped()
                }
            } else if let color = scene.solid {
                color
            } else {
                Canvas(opaque: true) { context, size in
                    guard size.width > 0 && size.height > 0 else { return }
                    scene.paint(&context, size: size)
                }
            }
        }.accessibilityHidden(true).allowsHitTesting(false)
    }
}

private extension Color {
    static func rgb(_ value: UInt32) -> Color {
        Color(red: Double(value >> 16) / 255, green: Double((value >> 8) & 255) / 255,
              blue: Double(value & 255) / 255)
    }
}

extension Sanctuary {
    var solid: Color? {
        switch self {
        case .black: return .black
        case .denim: return .rgb(0x1F4162)
        case .plum: return .rgb(0x593B5B)
        case .cedar: return .rgb(0x204D3B)
        case .ochre: return .rgb(0x914732)
        case .peacock: return .rgb(0x075065)
        default: return nil
        }
    }

    private var palette: [UInt32] {
        switch self {
        case .nebula: return [0x211853, 0x9159BD, 0xF47F90, 0xCC7248, 0x392D62]
        case .lagoon: return [0x054B52, 0x168881, 0xAEF4CF, 0x418F96, 0x203C64]
        case .peach: return [0x814263, 0xEB806C, 0xFFD28F, 0xCF4970, 0x473055]
        case .rain: return [0x333D60, 0x796D95, 0xCFC1DB, 0x8B99B9, 0x324266]
        case .glacier: return [0x102765, 0x3B82BE, 0x93EBEC, 0x7583CE, 0x272655]
        case .wave: return [0x101D48, 0x254A7B, 0x0B2849]
        case .linen: return [0x996463, 0xE0A583, 0xA75863]
        case .contour: return [0x123432, 0x2B646C, 0x0D3143]
        case .orbit: return [0x19132F, 0x463256, 0x120D2B]
        case .studio: return [0xF4E6C9, 0xF1CF9B]
        case .solstice: return [0x582557, 0xEB746A, 0xF9AF65, 0x432357]
        default: return [0x07212C, 0x142F38]
        }
    }

    /// Draw at the destination aspect ratio so circles stay round on a narrow
    /// phone, an unfolded screen, and the little project buttons.
    fileprivate func paint(_ context: inout GraphicsContext, size: CGSize) {
        let w = size.width, h = size.height, unit = min(w, h)
        let bounds = CGRect(origin: .zero, size: size)
        context.fill(Path(bounds), with: .linearGradient(Gradient(colors: palette.map(Color.rgb)),
            startPoint: CGPoint(x: w * 0.22, y: 0), endPoint: CGPoint(x: w * 0.7, y: h)))
        let center = CGPoint(x: w * 0.5, y: h * 0.36)
        func disk(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat) -> Path {
            Path(ellipseIn: CGRect(x: x-r, y: y-r, width: r*2, height: r*2))
        }
        switch self {
        case .wave:
            let r = unit / 8
            for row in -1...Int(ceil(h / r)) {
                for col in -1...Int(ceil(w / (r * 2))) {
                    let x = CGFloat(col * 2 + row % 2) * r, y = CGFloat(row) * r
                    context.fill(disk(x, y, r), with: .color(.rgb(row.isMultiple(of: 2) ? 0x142F56 : 0x1C4069)))
                    for band in 1...5 {
                        context.stroke(disk(x, y, r * CGFloat(band) / 5),
                                       with: .color(Color.cream.opacity(0.45)), lineWidth: r * 0.025)
                    }
                }
            }
        case .linen:
            let step = unit / 6
            for i in 0...Int(max(w, h) / step) {
                for j in [0.0, 0.21, 0.67] {
                    let location = (CGFloat(i) + j) * step, width = (j == 0 ? 0.16 : 0.026) * step
                    let ink = GraphicsContext.Shading.color(j == 0.67 ? .cream.opacity(0.6) : .rgb(0x45233D).opacity(0.46))
                    context.fill(Path(CGRect(x: location, y: 0, width: width, height: h)), with: ink)
                    context.fill(Path(CGRect(x: 0, y: location, width: w, height: width)), with: ink)
                }
            }
        case .contour:
            let step = unit * 0.03
            for i in -12...(Int(h / step) + 12) {
                var path = Path()
                let t = CGFloat(i) * step
                for j in 0...80 {
                    let x = CGFloat(j) / 80
                    let y = t + unit * (0.12 * sin(x * 6 + t / unit * 4) + 0.07 * cos(x * 7 - t / unit * 3))
                    let point = CGPoint(x: w * x, y: y)
                    if j == 0 { path.move(to: point) } else { path.addLine(to: point) }
                }
                context.stroke(path, with: .color(Color.jade.opacity(i.isMultiple(of: 6) ? 0.77 : 0.31)),
                               lineWidth: unit * 0.0026)
            }
        case .orbit:
            context.translateBy(x: center.x, y: center.y)
            for i in 0..<21 {
                let orbit = CGRect(x: -unit * 0.56, y: -unit * 0.18, width: unit * 1.12, height: unit * 0.36)
                context.stroke(Path(ellipseIn: orbit), with: .color(Color.sun.opacity(0.78)), lineWidth: unit * 0.002)
                if i % 7 == 0 { context.fill(disk(unit * 0.545, 0, unit * 0.018), with: .color(.cream)) }
                context.rotate(by: .degrees(360 / 21))
            }
            context.fill(disk(0, 0, unit * 0.115), with: .linearGradient(Gradient(colors: [.cream, .sun, .coral]),
                startPoint: CGPoint(x: 0, y: -unit * 0.12), endPoint: CGPoint(x: 0, y: unit * 0.12)))
        case .studio:
            context.fill(Path(CGRect(x: 0, y: 0, width: w * 0.5, height: h)), with: .color(.rgb(0x225982)))
            let r = unit * 0.38
            context.fill(disk(center.x, center.y, r), with: .color(.rgb(0xE15232)))
            context.fill(disk(center.x, center.y, r * 0.46), with: .color(.rgb(0xF8C34A)))
            context.fill(Path(CGRect(x: center.x, y: center.y, width: w / 2, height: h)),
                         with: .color(.rgb(0x112B38)))
            for line in 0...8 {
                let y = center.y + unit * (0.02 + CGFloat(line) * 0.04)
                context.fill(Path(CGRect(x: center.x, y: y, width: w / 2, height: unit * 0.012)),
                             with: .color(.cream))
            }
        case .solstice:
            var sun = context
            let r = unit * 0.27
            sun.clip(to: disk(center.x, center.y, r))
            for i in 0...14 {
                let y = center.y - r + CGFloat(i) * r / 7
                sun.fill(Path(CGRect(x: 0, y: y, width: w, height: r * (0.143 - CGFloat(i) * 0.006))),
                         with: .color(.rgb(0xFFE5A2)))
            }
            for i in 0...3 {
                let y = center.y + unit * CGFloat(0.07 + 0.055 * Double(i))
                let x = w * (i.isMultiple(of: 2) ? 0.14 : 0.91)
                let color = Color.rgb([0x82437A, 0x49336D, 0x30285D, 0x241B47][i])
                context.fill(disk(x, y + w, w), with: .color(color))
            }
        default:
            context.fill(Path(bounds), with: .radialGradient(Gradient(colors: [.cream.opacity(0.32), .clear]),
                center: CGPoint(x: w * 0.8, y: h * 0.34), startRadius: 0, endRadius: unit * 0.8))
        }
    }
}
