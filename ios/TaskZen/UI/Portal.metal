#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

// The slope on either side of a crest bends the view in opposite directions.
// Independent crests leave quiet water between them, even on wide displays.
static float3 water(float x) {
    float3 u = float3(x, x + 1.0f, x + 2.0f);
    float3 strength = float3(1.0f, 0.65f, 0.38f);
    float3 lens = strength * exp(-u * u * 14.0f);
    float slope = dot(8.0f * u, lens);
    float crest = dot(strength, exp(-u * u * 520.0f));
    float hollow = dot(strength, exp(-(u + 0.14f) * (u + 0.14f) * 62.0f));
    return float3(slope, crest, hollow);
}

// Warp the outgoing surface once. The shader also cuts the aperture and
// paints its rim, avoiding a full-screen mask and separate blurred layers.
// Variant 3 only refracts the photograph behind a completed task.
[[ stitchable ]] half4 zenPortal(float2 position, SwiftUI::Layer layer,
                                float2 size, float2 center, float progress,
                                float style, float outgoing) {
    constexpr float pi = 3.14159265f;
    float t = saturate(progress);
    if (t <= 0.0f) return layer.sample(position);
    float2 v = position - center;
    float r = length(v);
    float2 n = v / max(0.01f, r);
    float extent = max(1.0f, length(max(center, size - center)));
    float shortSide = min(size.x, size.y);
    float spacing = clamp(shortSide * 0.21f, 56.0f, 125.0f);
    float delta = r - t * extent;
    float lift = sin(t * pi);
    float strength = lift * smoothstep(0.0f, 24.0f, r);
    float2 edge = max(float2(0.5f), size - 0.5f);
    bool drop = style > 2.5f;
    bool tide = style > 1.5f;
    // Skip empty pixels and most of the unaffected photo. Avoid black
    // edges by clamping texture coordinates at the safe sampling inset.
    if (delta < (tide ? -2.65f * spacing : -1.55f * spacing)) {
        if (outgoing > 0.5f) return half4(0.0h);
        return layer.sample(position);
    }
    if (tide && delta > spacing * 0.72f) return layer.sample(position);
    float side = dot(n, float2(-0.52f, -0.85f));
    float2 shift;
    float split;
    float highlight;
    float shadow;
    float alpha;
    float3 tint;
    if (tide) {
        // Two small angular harmonics, without a polar-coordinate seam.
        float2 n2 = float2(n.x*n.x - n.y*n.y, 2.0f*n.x*n.y);
        float drift = (n2.x*n.y + n2.y*n.x) * sin(t * 7.5f) + n2.x*n2.y * cos(t * 9.0f);
        float x = delta / spacing + 0.053f * drift * strength;
        float3 wave = water(x);
        // Bound refraction by the wavelength so a narrow display doesn't
        // fold the foreground lettering back on itself at a trough.
        shift = n * (drop ? 11.0f : min(20.0f, 0.235f * spacing)) * strength * wave.x;
        if (drop) return layer.sample(clamp(position + shift, float2(0.5f), edge));
        float sheen = strength * (0.81f + 0.18f * side);
        highlight = sheen * (wave.y * 0.88f + abs(wave.x) * 0.23f);
        shadow = wave.z * strength * 0.37f;
        tint = mix(float3(0.10f, 0.62f, 1.0f), float3(0.53f, 1.0f, 0.90f), saturate(0.5f + side * 0.5f - x * 0.10f));
        alpha = smoothstep(-0.54f, 0.26f, x) + abs(wave.x) * strength * 0.23f;
        split = 1.25f * wave.x * strength;
    } else {
        bool vortex = style > 0.5f;
        float d = delta / (spacing * 0.85f);
        float curl = 0.5f * (3.0f * n.x * n.x * n.y - n.y * n.y * n.y) + n.x * n.y;
        d += strength * curl * (vortex ? 0.32f : 0.11f);
        float ring = strength * exp(-d*d*1.25f);
        float bend = sin(pi * saturate(r / extent)) * strength;
        if (vortex) {
            float angle = (ring * 0.68f + strength * 0.19f) * (1.0f - 0.65f * saturate(r / extent));
            shift = v * (cos(angle) - 1.0f) + float2(-v.y, v.x) * sin(angle) - n * ring * 34.0f;
        } else {
            shift = n * (ring * (32.0f - 64.0f * sin(2.1f * d)) + bend * 12.0f);
        }
        // Soft limit at 76 points plus at most 6 points of dispersion.
        shift *= 76.0f * rsqrt(76.0f * 76.0f + dot(shift, shift));
        split = (vortex ? 3.0f : 4.5f) * ring;
        float hue = atan2(n.y, n.x) + (vortex ? -6.0f : 3.8f) * t - d * (vortex ? 2.1f : 1.2f);
        tint = 0.56f + 0.44f * cos(hue + float3(0.0f, 2.1f, 4.2f));
        highlight = ring * (0.39f + 0.62f * exp(-d*d*172.0f));
        shadow = 0.28f * ring * exp(-20.0f * (d + 0.28f) * (d + 0.28f));
        alpha = smoothstep(-0.44f, 0.32f, d);
    }
    float2 sampleAt = position + shift;
    half4 pixel = layer.sample(clamp(sampleAt, float2(0.5f), edge));
    if (abs(split) > 0.18f) {
        pixel.r = layer.sample(clamp(sampleAt + n * split, float2(0.5f), edge)).r;
        pixel.b = layer.sample(clamp(sampleAt - n * split, float2(0.5f), edge)).b;
    }
    float3 lit = mix(tint, float3(1.0f), saturate(highlight - 0.42f));
    // Keep highlights visible over the new, still-interactive workspace.
    float coverage = outgoing > 0.5f ? saturate(alpha) * (1.0f - smoothstep(0.85f, 1.0f, t)) : 1.0f;
    half4 result = pixel * half(coverage);
    result.rgb *= half(1.0f - shadow);
    result = mix(result, half4(0.015h, 0.10h, 0.15h, 1.0h), half(shadow * (1.0f - coverage)));
    return mix(result, half4(half3(lit), 1.0h), half(saturate(highlight)));
}
