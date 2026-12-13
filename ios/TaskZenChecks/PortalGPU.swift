import Foundation
import Metal
import simd

// Optional macOS GPU test. The iOS build links SwiftUI's real sampler. Here,
// the same functions sample a coordinate ramp with a fixed red channel so we
// can distinguish a moving reflection from the texture underneath it.
let sourceURL = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
    .appendingPathComponent("../TaskZen/UI/Portal.metal")
let source = try String(contentsOf: sourceURL, encoding: .utf8)
let testLayer = """
namespace SwiftUI {
using namespace metal;
struct Layer {
    float2 position, size;
    float limit;
    thread bool *bad;
    half4 sample(float2 p) const {
        if (!all(metal::isfinite(p)) || any(p < 0) || any(p > size) ||
            any(metal::abs(position - p) > limit)) *bad = true;
        return half4(0.125h, half2(p / size), 1.0h);
    }
};
}
"""
let probe = """
kernel void checkPortal(device float4 *pixels [[buffer(0)]], constant float4 &frame [[buffer(1)]],
                        uint2 xy [[thread_position_in_grid]], uint2 size [[threads_per_grid]]) {
    bool bad = false;
    float2 p = float2(xy) + 0.5f;
    float t = frame.x, style = frame.y;
    SwiftUI::Layer layer { p, float2(size), style == 3.0f ? 12.0f : style == 2.0f ? 36.0f : 52.0f, &bad };
    float4 c = float4(zenPortal(p, layer, float2(size), float2(size) * frame.zw, t, style,
                               style == 3.0f ? 0.0f : 1.0f));
    if (any(c < 0.0f) || any(c.rgb > c.a + 0.002f) || c.a > 1.001f || !all(isfinite(c))) bad = true;
    if (t == 0.0f || (t == 1.0f && style == 3.0f)) bad |= any(c != float4(layer.sample(p)));
    if (t == 1.0f && style != 3.0f) bad |= any(c != 0.0f);
    pixels[xy.y * size.x + xy.x] = bad ? float4(-1.0f) : c;
}
"""
let code = source.replacingOccurrences(of: "#include <SwiftUI/SwiftUI_Metal.h>", with: testLayer)
    .replacingOccurrences(of: "[[ stitchable ]]", with: "static")
guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
    fatalError("Use a Mac with Metal to run the portal checks.")
}
let library = try device.makeLibrary(source: code + "\n" + probe, options: nil)
let pipeline = try device.makeComputePipelineState(function: library.makeFunction(name: "checkPortal")!)

struct Highlights {
    var count = 0
    var y = 0.0
    var radius = 0.0
    var directions = Set<Int>()
    var meanY: Double { y / Double(count) }
    var meanRadius: Double { radius / Double(count) }
}

func check(width: Int, height: Int, x: Float = 0.5, y: Float = 0.46) throws -> Int {
    let size = MTLSize(width: width, height: height, depth: 1)
    let group = MTLSize(width: pipeline.threadExecutionWidth, height: 4, depth: 1)
    let count = width * height
    let output = device.makeBuffer(length: count * MemoryLayout<SIMD4<Float>>.stride, options: .storageModeShared)!
    let pixels = output.contents().bindMemory(to: SIMD4<Float>.self, capacity: count)
    var total = 0
    func render(_ style: Int, _ time: Float) throws -> Highlights {
        var frame = SIMD4<Float>(time, Float(style), x, y)
        let buffer = queue.makeCommandBuffer()!
        let encoder = buffer.makeComputeCommandEncoder()!
        encoder.setComputePipelineState(pipeline)
        encoder.setBuffer(output, offset: 0, index: 0)
        encoder.setBytes(&frame, length: MemoryLayout.size(ofValue: frame), index: 1)
        encoder.dispatchThreads(size, threadsPerThreadgroup: group)
        encoder.endEncoding()
        buffer.commit()
        buffer.waitUntilCompleted()
        if let error = buffer.error { throw error }
        var stats = Highlights()
        for i in 0..<count {
            let c = pixels[i]
            precondition(c.w >= 0, "Invalid sample, color or endpoint at \(i % width),\(i / width), style \(style), t=\(time)")
            if c.x - 0.125 * c.w > 0.11 {
                stats.count += 1
                let py = Double(i / width) + 0.5
                stats.y += py / Double(height)
                let dx = Double(i % width) + 0.5 - Double(x) * Double(width)
                let dy = py - Double(y) * Double(height)
                stats.radius += hypot(dx, dy)
                if c.x - 0.125 * c.w > 0.20 {
                    stats.directions.insert(Int(floor(atan2(dy, dx) * 12 / .pi)))
                }
            }
        }
        total += 1
        return stats
    }
    for style in 0...3 {
        var peak = 0
        for i in 0...40 {
            let result = try render(style, Float(i) / 40)
            peak = max(peak, result.count)
        }
        precondition(peak > 30, "Effect \(style) never caught the light")
    }
    let fall = try [0.05, 0.085, 0.12].map { try render(2, Float($0)) }
    precondition(fall.allSatisfy { $0.count > 1 && $0.count < count / 200 })
    let a = fall[0].meanY, b = fall[1].meanY, c = fall[2].meanY
    precondition(a < b && c < Double(y) && c - b > b - a, "The bead should accelerate downward before impact")
    let wave = try [0.20, 0.32, 0.47].map { try render(2, Float($0)) }
    precondition(wave[0].meanRadius < wave[1].meanRadius && wave[1].meanRadius < wave[2].meanRadius,
                 "The strongest reflections must travel outward")
    precondition((2...18).contains(wave[1].directions.count), "Highlights should not form a solid outline")
    return total
}

let frames = try check(width: 320, height: 694) + check(width: 712, height: 500)
    + check(width: 430, height: 928, x: 0.17, y: 0.65)
print("Verified \(frames) Metal frames across portrait, unfolded and off-centre transitions.")
