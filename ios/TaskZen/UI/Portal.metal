#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

// Every sample stays within the 108 point budget declared by PortalPass.
// The wave travels past the farthest corner, even for off-center project taps.
[[ stitchable ]] half4 zenPortal(float2 position, SwiftUI::Layer layer,
                                 float2 size, float2 center, float progress, float style) {
    constexpr float pi = 3.14159265f;
    float phase = saturate(progress);
    float2 vector = position - center;
    float distance = length(vector);
    float2 normal = vector / max(0.01f, distance);
    float extent = max(1.0f, length(max(center, size - center)));
    float radius = phase * extent;
    float width = clamp(min(size.x, size.y) * 0.16f, 43.0f, 98.0f);
    float d = (distance - radius) / width;
    float amplitude = sin(pi * phase);
    float wave = amplitude * exp(-d*d*0.68f);
    float core = smoothstep(0.0f, 35.0f, distance);
    float2 offset;
    float dispersion;
    if (style < 0.5f) {
        // Refraction on opposite sides of a curved lens.
        offset = normal * core * (wave * (40.0f - 65.0f * sin(d * 1.9f)) +
                                   amplitude * sin(pi * distance / extent) * 16.0f);
        dispersion = 7.0f;
    } else if (style < 1.5f) {
        float angle = (wave * 0.68f + amplitude * 0.28f) * (1.0f - 0.68f * saturate(distance/extent));
        float2 tangent = float2(-vector.y, vector.x);
        offset = vector * (cos(angle) - 1.0f) + tangent * sin(angle) - normal * wave * 26.0f;
        dispersion = 4.5f;
    } else {
        float trail = exp(-d*d*0.19f) * sin(d * 5.6f);
        offset = normal * amplitude * core * trail * 33.0f;
        dispersion = 2.8f;
    }
    // Ease into the maximum displacement to avoid a visible clipping seam.
    offset *= 98.0f / sqrt(98.0f * 98.0f + dot(offset, offset));
    float2 samplePoint = position + offset;
    float2 split = normal * dispersion * wave;
    half4 color = layer.sample(samplePoint);
    color.r = layer.sample(samplePoint + split).r;
    color.b = layer.sample(samplePoint - split).b;

    float hue = atan2(normal.y, normal.x) + phase * 4.0f - d * 1.8f;
    float3 spectrum = 0.5f + 0.5f * cos(hue + float3(0.0f, 2.1f, 4.2f));
    if (style > 1.5f) spectrum = mix(spectrum, float3(0.03f, 0.87f, 1.0f), 0.7f);
    float glow = wave * (0.30f + 0.68f * exp(-d*d*83.0f));
    color.rgb += half3(spectrum * glow) * color.a;
    return color;
}
