import Foundation
import CoreGraphics
import ImageIO

enum PreviewProblem: String, Error {
    case placeholder = "SwiftUI unsupported-view warning"
    case missingText = "No visible sample rows"
}

// A successful build and accessibility tree don't guarantee visible pixels.
// Reject SwiftUI's yellow/red unsupported-view placeholder, and make sure
// the middle of each sample list contains bright text, not just wallpaper.
func check(_ url: URL) throws {
    let options: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceThumbnailMaxPixelSize: 500
    ]
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary),
          let rgb = CGColorSpace(name: CGColorSpace.sRGB),
          let context = CGContext(data: nil, width: image.width, height: image.height,
                                  bitsPerComponent: 8, bytesPerRow: image.width * 4,
                                  space: rgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
          let data = context.data else { throw CocoaError(.fileReadCorruptFile) }
    let w = image.width, h = image.height, count = w * h
    context.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
    let pixels = data.bindMemory(to: UInt8.self, capacity: count * 4)
    var yellow = 0, red = 0, light = 0
    for i in 0..<count {
        let r = pixels[4 * i], g = pixels[4 * i + 1], b = pixels[4 * i + 2]
        if r > 239 && g > 167 && b < 46 { yellow += 1 }
        if r > 225 && g < 110 && b < 120 { red += 1 }
        let y = i / w
        if y > h * 29 / 100 && y < h * 80 / 100 && min(r, g, b) > 148 { light += 1 }
    }
    if yellow > 30 && red > 12 {
        throw PreviewProblem.placeholder
    }
    if light * 1_000 < count {
        throw PreviewProblem.missingText
    }
}

let files = CommandLine.arguments.dropFirst()
guard !files.isEmpty else { exit(2) }
var failures = 0
for file in files {
    do { try check(URL(fileURLWithPath: file)) }
    catch {
        let reason = (error as? PreviewProblem)?.rawValue ?? error.localizedDescription
        print("\(URL(fileURLWithPath: file).lastPathComponent) failed — \(reason)")
        failures += 1
    }
}
print("Checked \(files.count) simulator previews, \(failures) failures.")
if failures > 0 { exit(1) }
