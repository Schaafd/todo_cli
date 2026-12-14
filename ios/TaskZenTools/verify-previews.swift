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
struct Preview {
    let rowText: Int
    let warmth: Double
}

func check(_ url: URL) throws -> Preview {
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
    var yellow = 0, red = 0, light = 0, rowText = 0, redMinusBlue = 0
    for i in 0..<count {
        let r = pixels[4 * i], g = pixels[4 * i + 1], b = pixels[4 * i + 2]
        redMinusBlue += Int(r) - Int(b)
        if r > 239 && g > 167 && b < 46 { yellow += 1 }
        // Amber dunes also has a bright yellow sun. Count the red in
        // warning stripes separately from its surrounding orange glow.
        if r > 225 && g < 84 && b < 120 { red += 1 }
        let y = i / w
        if y > h * 29 / 100 && y < h * 80 / 100 && min(r, g, b) > 148 { light += 1 }
        // In Terminal the left side of the task text is clear of the
        // falling bead, tabs, inspector and clock. Integrate light above
        // the dark row color to allow for antialiasing in the snapshot.
        if y > h * 32 / 100 && y < h * 81 / 100 && i % w < w * 44 / 100 {
            rowText += max(0, Int(g) - 48)
        }
    }
    if yellow > 30 && red > 12 {
        throw PreviewProblem.placeholder
    }
    if light * 1_000 < count {
        throw PreviewProblem.missingText
    }
    return Preview(rowText: rowText, warmth: Double(redMinusBlue) / Double(count))
}

let files = CommandLine.arguments.dropFirst()
guard !files.isEmpty else { exit(2) }
var failures = 0
var ink = [String: Preview]()
for file in files {
    let url = URL(fileURLWithPath: file)
    do { ink[url.deletingPathExtension().lastPathComponent] = try check(url) }
    catch {
        let reason = (error as? PreviewProblem)?.rawValue ?? error.localizedDescription
        print("\(URL(fileURLWithPath: file).lastPathComponent) failed — \(reason)")
        failures += 1
    }
}
// The sample has four Today rows and seven open rows. Compare the first
// visible frame of each switch with the corresponding settled destination.
// An accessibility query alone cannot detect transparent or lingering rows.
for (arrival, settled) in [("Terminal-ToOpen", "Terminal-Open"), ("Terminal-ToToday", "Terminal")] {
    guard let actual = ink["iPhone 17-" + arrival]?.rowText else { continue }
    guard let expected = ink["iPhone 17-" + settled]?.rowText, expected > 0,
          abs(actual - expected) * 5 < expected else {
        print("\(arrival) failed — task text during the drop differs from \(settled).")
        failures += 1
        continue
    }
}
// At the same crest only Flow should expose the amber landscape. After
// must still be blue and then match the settled destination at its end.
for prefix in ["iPhone 17-", "iPhone Duo-Inner-"] {
    guard let wave = ink[prefix + "Wave"]?.warmth else { continue }
    guard let after = ink[prefix + "After"]?.warmth, let destination = ink[prefix + "AllOpen"]?.warmth,
          let arrived = ink[prefix + "Arrived"]?.warmth, let first = ink[prefix + "Calm"]?.warmth,
          destination - first > 12, wave - after > 4,
          abs(destination - arrived) < 5, abs(first - after) < abs(first - destination) / 2 else {
        print("\(prefix)Background reveal did not distinguish the two timings or reach All open.")
        failures += 1
        continue
    }
    print("\(prefix)Verified early and late background reveals.")
}
print("Checked \(files.count) simulator previews, \(failures) failures.")
if failures > 0 { exit(1) }
