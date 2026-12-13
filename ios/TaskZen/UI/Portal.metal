#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

static float sq(float v) { return v * v; }
static float bell(float v) { return exp(-v * v); }

static half4 sampleAt(SwiftUI::Layer layer, float2 p, float2 size) {
    return layer.sample(clamp(p, float2(0.5f), max(float2(0.5f), size - 0.5f)));
}

// A drop is a small convex lens. The sky inverts through the centre, the
// reflected light strengthens at grazing angles and pools at the lower pole.
static half4 droplet(half4 base, SwiftUI::Layer layer, float2 p, float2 size,
                     float2 center, float2 radii, float visibility) {
    float2 q = (p - center) / radii;
    if (any(abs(q) > 1.22f)) return base;
    q.x *= 1.0f - 0.15f * q.y;
    float d2 = dot(q, q);
    if (d2 >= 1.12f) return base;
    float z = sqrt(saturate(1.0f - d2));
    float3 normal = float3(q, z);
    float2 bend = (center - p) * (1.20f + 1.14f * z);
    bend.y -= radii.y * 0.21f * z;
    float3 color = float3(sampleAt(layer, p + clamp(bend, -34.0f, 34.0f), size).rgb);
    float rim = sq(1.0f - z);
    float key = saturate(dot(normal, float3(-0.39f, -0.55f, 0.739f)));
    float bounce = saturate(dot(normal, float3(0.28f, 0.80f, 0.531f)));
    float window = bell((q.x + 0.40f) * 8.0f) * bell((q.y + 0.42f) * 3.5f);
    color *= (0.82f + 0.18f * z) * (1.0f - 0.36f * saturate(q.y + 0.30f));
    color += float3(0.53f, 0.80f, 0.98f) * (0.065f + 0.28f * rim);
    float shine = 0.52f * pow(key, 24.0f) + 0.69f * window + 0.72f * pow(bounce, 16.0f);
    color = mix(color, float3(0.94f, 0.99f, 1.0f), saturate(shine));
    float edge = clamp(1.0f / radii.x, 0.055f, 0.68f);
    float coverage = visibility * (1.0f - smoothstep(1.0f - edge, 1.0f + edge, d2));
    return mix(base, half4(half3(saturate(color)), 1.0h), half(coverage));
}

// The wave is a height field. Sample its derivative rather than painting
// circles. The two faces of each swell catch the light on opposite sides.
static float slopeAt(float x) {
    float3 a = (x + float3(0.0f, 0.92f, 1.66f)) * float3(4.15f, 4.55f, 5.30f);
    return dot(a * exp(0.5f - 0.5f * a * a), float3(1.0f, 0.70f, 0.24f));
}

static half4 water(float2 p, SwiftUI::Layer layer, float2 size, float2 center,
                   float t, bool completion, bool outgoing) {
    // Linear time is important here. The bead accelerates until impact at
    // 0.44 s, then the waves propagate independently for another 2.71 s.
    constexpr float impact = 0.44f / 3.15f;
    float shortSide = min(size.x, size.y);
    float radius = clamp(0.024f * shortSide, 8.0f, 14.0f);
    float age = completion ? t : (t - impact) / (1.0f - impact);
    if (age < 0.0f) {
        float fall = t / impact;
        float2 radii = radius * float2(1.0f - 0.08f * fall, 1.15f + 0.43f * fall);
        float y = mix(-1.24f * radius, center.y - 0.48f * radius, sq(fall));
        return droplet(layer.sample(p), layer, p, size, float2(center.x, y), radii, 1.0f);
    }

    float2 v = p - center;
    float r = length(v);
    float2 n = v / max(0.01f, r);
    float reach = max(1.0f, length(max(center, size - center)));
    float upright = smoothstep(0.8f, 1.8f, size.y / max(1.0f, size.x));
    float dispersion = 0.50f + 0.50f * smoothstep(0.02f, 0.34f, age);
    float spacing = clamp(shortSide * (0.19f + 0.048f * upright), 42.0f, 155.0f) * dispersion;
    float front = reach * (1.055f * age + 0.105f * (1.0f - exp(-13.0f * age)));
    float x = (r - front) / spacing;
    float tail = 1.0f - smoothstep(0.72f, 1.0f, age);
    if (x < -2.45f) return outgoing ? half4(0.0h) : layer.sample(p);
    if (x > 1.1f) return layer.sample(p) * half(outgoing ? tail : 1.0f);

    // The first hollow rebounds. Small deviations in height dissipate as
    // the water travels. Work in points to keep the wave round on a fold.
    float rise = smoothstep(0.0f, 0.046f, age);
    float2 harmonic = float2(sq(n.x) - sq(n.y), 2.0f * n.x * n.y);
    float wobble = dot(harmonic, float2(n.y, n.x)) * cos(age * 9.0f) + harmonic.x * harmonic.y;
    x += (0.025f + 0.045f * exp(-8.0f * age)) * wobble * rise;
    float slope = slopeAt(x) * smoothstep(0.0f, 0.28f * spacing, r);
    float crater = (r / radius) * bell(0.52f * r / radius) * sin(38.0f * age) * exp(-12.0f * age);
    float strength = rise * (1.0f - 0.34f * age) * tail;
    slope = slope * strength + 0.95f * crater;
    float cover = outgoing ? tail * smoothstep(-1.76f, -0.79f, x) : 1.0f;
    float bend = completion ? 0.10f : mix(0.148f, 0.086f, upright);
    float refraction = min(completion ? 9.5f : 21.0f, spacing * bend) * smoothstep(0.56f, 0.98f, cover);
    float limit = completion ? 10.5f : 26.0f;
    float2 offset = n * clamp(refraction * slope, -limit, limit);
    // Ease the bend at the physical edges instead of stretching a row of
    // edge texels when a crest leaves the display.
    offset *= smoothstep(float2(0.0f), float2(25.0f), min(p, size - p));

    // A broad softbox and a smaller reflected window in opposite quadrants.
    // Both are reflected directions, so the highlights break and re-form
    // on the back face instead of tracking the whole circumference.
    float3 normal = normalize(float3(n * slope * 0.8f, 1.0f));
    float azimuth = 0.41f + upright * (0.33f + 0.77f * smoothstep(0.15f, 0.82f, age));
    azimuth += 0.21f * sin(age * 6.0f - 1.4f * x);
    float2 sun = -float2(cos(azimuth), sin(azimuth));
    float2 ray = 2.0f * normal.xy * normal.z;
    float sunward = dot(ray, sun);
    float tangent = dot(ray, float2(sun.y, -sun.x));
    float sky = bell(3.75f * (sunward - 0.87f)) * bell(1.72f * tangent);
    float glint = bell(8.0f * (sunward - 0.93f)) * bell(3.6f * (tangent + 0.12f));
    float fill = bell(4.5f * (sunward + 0.70f)) * bell(2.5f * (tangent - 0.27f));
    float energy = saturate(abs(slope));
    float shade = energy * (0.21f - 0.11f * sunward);
    float reflection = (0.035f + 0.39f * sky + 0.33f * glint + 0.11f * fill) * sqrt(energy);
    reflection *= (1.0f - smoothstep(0.47f, 0.99f, age)) * (completion ? 0.70f : 1.0f);
    half4 color = sampleAt(layer, p + offset, size);
    color.rgb *= half(1.0f - shade);
    half4 result = color * half(cover);
    half3 light = mix(half3(0.60h, 0.84h, 0.95h), half3(1.0h, 0.99h, 0.96h), half(glint));
    result = mix(result, half4(light, 1.0h), half(reflection));

    if (!completion && age < 0.165f && r < radius * 5.2f) {
        // Flatten the falling bead on contact and let a few droplets follow
        // independent ballistic arcs back into the surface.
        if (age < 0.026f) {
            float k = age / 0.026f;
            result = droplet(result, layer, p, size, center - float2(0.0f, radius * 0.48f * (1.0f - k)),
                             radius * float2(0.92f + k, 1.58f - 1.30f * k), 1.0f - k);
        }
        float jump = saturate((age - 0.032f) / 0.122f);
        float rebound = 4.0f * jump * (1.0f - jump);
        if (rebound > 0.0f) {
            result = droplet(result, layer, p, size, center - float2(radius * jump * 0.28f, radius * 1.4f * rebound),
                             radius * float2(0.34f, 0.44f), 0.92f * rebound);
        }
        constexpr float3 jets[] = { float3(-3.1f, 2.3f, 0.139f), float3(0.64f, 3.55f, 0.172f),
                                  float3(2.3f, 2.6f, 0.10f), float3(-1.6f, 2.9f, 0.08f),
                                  float3(3.2f, 1.45f, 0.08f) };
        for (uint i = 0; i < 5; ++i) {
            float3 jet = jets[i];
            float u = saturate((age - 0.003f * float(i)) / (0.095f + 0.012f * jet.y));
            float2 point = center + radius * float2(jet.x * u, -4.0f * jet.y * u * (1.0f - u));
            float opacity = smoothstep(0.0f, 0.10f, u) * (1.0f - smoothstep(0.66f, 1.0f, u));
            result = droplet(result, layer, p, size, point, radius * jet.z * float2(1.47f, 1.71f), opacity);
        }
    }
    return result;
}

// A broad cut-glass lens for Prism, a rotating hollow for Vortex. Use a
// separate wavefront for each so they don't just recolour the same ripple.
static half4 glass(float2 p, SwiftUI::Layer layer, float2 size, float2 center,
                   float t, bool vortex, bool outgoing) {
    constexpr float pi = 3.14159265f;
    float end = smoothstep(0.80f, 1.0f, t);
    float lift = sin(pi * t);
    float span = max(1.0f, min(size.x, size.y));
    float2 v = p - center;
    float cover, shine, shadow, split, movement;
    float2 offset;
    float3 light;

    if (vortex) {
        // A bounded vortex curls the current surface inward. The two lobes
        // rotate with the fluid, then unwind as they approach the edge.
        float reach = max(1.0f, length(max(center, size - center)));
        float r = length(v);
        float u = r / reach;
        float2 n = v / max(0.01f, r);
        float turn = 3.4f * t - u * 5.3f;
        float2 basis = float2(cos(turn), sin(turn));
        float2 angular = float2(dot(n, basis), dot(n, float2(-basis.y, basis.x)));
        float swirl = (sq(angular.x) - sq(angular.y)) * smoothstep(0.0f, 0.19f, u);
        float d = u - (1.16f * t - 0.09f) - 0.02f * lift + lift * (0.115f * swirl + 0.04f * angular.x);
        float lens = bell(d * 3.5f) * lift;
        float angle = (0.24f * lift + 0.27f * lens) * sq(1.0f - saturate(0.93f * u));
        offset = v * (cos(angle) - 1.0f) + float2(-v.y, v.x) * sin(angle)
               - n * (0.032f * span) * lens * smoothstep(0.0f, 0.24f, u);
        cover = smoothstep(-0.25f, -0.04f, d);
        movement = smoothstep(-0.07f, 0.23f, d);
        float eddy = smoothstep(0.01f, 0.28f, u) * lens;
        float soft = bell((d + 0.05f) * 4.1f);
        float pool = sq(sq(angular.y));
        shine = eddy * (0.05f + 0.47f * pool * soft + 0.15f * bell(angular.x * 6.0f));
        shadow = eddy * (0.26f + 0.16f * angular.x);
        light = mix(float3(0.53f, 0.93f, 0.96f), float3(0.72f, 0.59f, 0.99f), saturate(0.5f + angular.y * 0.70f));
        split = eddy * 0.80f;
    } else {
        // Two sloping facets disperse a little spectrum through the image.
        // Keep the broad caustic independent of the actual RGB sampling gap.
        float2 axis = normalize(float2(0.81f, 0.58f));
        float2 tangent = float2(-axis.y, axis.x);
        float across = dot(v, tangent) / span;
        float distance = dot(p, axis) - dot(size, axis) * (t * 1.28f - 0.14f);
        float phase = across * 2.45f - 3.4f * t;
        float x = distance / span + lift * (-0.17f + 0.14f * sin(phase) - 0.08f * across);
        float lens = bell(x * 3.3f) * lift;
        float face = tanh(6.0f * x);
        float2 normal = normalize(axis + tangent * (0.34f * cos(phase) - 0.08f));
        offset = span * lens * (normal * (0.021f - 0.084f * face) + tangent * (0.018f * sin(phase)));
        float hue = 6.2f * x - 2.9f * across - t * 5.2f - 0.55f;
        float3 rainbow = 0.56f + 0.44f * cos(hue + float3(0.0f, 2.1f, 4.2f));
        float flare = bell(7.0f * (x - 0.042f * cos(phase))) * (0.58f + 0.42f * sin(across * 5.0f + t));
        light = mix(rainbow, float3(1.0f), flare * 0.58f);
        shine = lens * (0.16f + 0.37f * flare);
        shadow = lens * (0.21f + 0.12f * face);
        split = (0.95f + flare) * lens;
        cover = smoothstep(-0.4f, -0.13f, x);
        movement = smoothstep(-0.16f, 0.11f, x);
    }

    cover = outgoing ? (1.0f - end) * cover : 1.0f;
    if (cover == 0.0f && shine < 0.001f) return half4(0.0h);
    // Settle the image before blending to the live controls so type
    // never has two outlines crossing the seam.
    offset *= movement * (1.0f - end);
    offset *= 48.0f * rsqrt(48.0f * 48.0f + dot(offset, offset));
    offset *= smoothstep(float2(0.0f), float2(52.0f), min(p, size - p));
    float2 point = p + offset;
    half4 color = sampleAt(layer, point, size);
    if (movement > 0.04f && split > 0.18f) {
        float2 gap = offset * (split * rsqrt(1.0f + dot(offset, offset)));
        color.r = sampleAt(layer, point + gap, size).r;
        color.b = sampleAt(layer, point - gap, size).b;
    }
    color.rgb *= half(1.0f - shadow);
    return mix(color * half(cover), half4(half3(light), 1.0h), half(shine));
}

[[ stitchable ]] half4 zenPortal(float2 position, SwiftUI::Layer layer,
                                float2 size, float2 center, float progress,
                                float style, float outgoing) {
    if (progress <= 0.0f || any(size < 1.0f)) return layer.sample(position);
    if (progress >= 1.0f) return outgoing > 0.5f ? half4(0.0h) : layer.sample(position);
    if (style > 1.5f) {
        return water(position, layer, size, center, progress, style > 2.5f, outgoing > 0.5f);
    }
    return glass(position, layer, size, center, progress, style > 0.5f, outgoing > 0.5f);
}
