/// The send shockwave's Metal source: ONE stitchable layer effect drawing the post's six layers over the pane's
/// snapshot. This string is the source of truth; `SendWaveShaderLibrary.swift` holds the metallib compiled from it
/// (`python3 checks/parity/par-sendwave.py --compile-shader`), and par-sendwave goes red when the two drift.
/// SwiftPM's command line compiles no .metal file and Package.swift is frozen, so the library ships as bytes.
enum SendWaveShaderSource {
    static let function = "sendWave"
    /// The cyber wave (lead design 20 Nov 2026, docs/design/boards/sendwave-cyber-r1/wave_ref.py): the send wave on the Mac, the iPhone and the Duo.
    /// `sendWave` above stays for the landing (AuroraLanding), unchanged.
    static let cyberFunction = "sendWaveCyber"
    static let text = #"""
#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

// Uniforms (points, the layer's own space):
//   size, origin      the pane and the send button's centre
//   t                 0..1 over SENDWAVE_MS
//   reach             distance from the origin to the farthest pane corner
//   dark              1 in dark mode (screen blend, subtler highlights), 0 in light (tint)
//   c0..c3            the scheme's rings, leading edge first
//   chan              red / blue offset as a share of green's (SENDWAVE_CHANNEL_OFFSET)
//   lens              lens displacement at its peak, points
//   band              one ring's width as a share of the reach
//   strength          ring opacity at its peak (light tint or dark screen)
//   edge              edge-highlight gain
//   hole              the send button's frame (x, y, w, h): left out, so the button draws live
//   fadeFrom          the share of the run after which the halo fades (send wave 0.8, landing 0.6)
static half luma(half4 c) { return dot(c.rgb, half3(0.299h, 0.587h, 0.114h)); }

// A sample pushed past the pane's edge is mirrored back inside: clamping would smear the edge row (a hairline)
// into a band.
static float2 inside(float2 p, float2 size) {
    float2 m = abs(p);
    m = size - abs(size - m);
    return clamp(m, float2(0.0), size);
}

[[ stitchable ]] half4 sendWave(float2 pos, SwiftUI::Layer layer, float2 size, float2 origin, float t,
                                float reach, float dark, half4 c0, half4 c1, half4 c2, half4 c3,
                                float chan, float lens, float band, float strength, float edge, float4 hole, float fadeFrom) {
    float2 d = pos - origin;
    float dist = length(d);
    float2 dir = dist > 0.001 ? d / dist : float2(0.0);

    // Pace (lead ruling, 2026-11-08): the front's speed is scaled to the reach so it arrives at the farthest corner
    // at the END of the run; it leaves fast and settles (ease-out quadratic, gentler than cubic so the whole window
    // is crossed over the whole run, not its first half); the halo fades over the last 20 %.
    float spread = 1.0 - (1.0 - t) * (1.0 - t);
    float front = spread * reach;
    float fade = 1.0 - smoothstep(fadeFrom, 1.0, t);
    float w = max(band * reach, 1.0);

    // (2) lens: just outside the front samples toward the origin (stretch), just inside away from it (compress).
    float x = (dist - front) / w;
    float lensProfile = 2.33 * x * exp(-x * x);
    float2 offset = -dir * lens * lensProfile * fade;

    // (5) edge refraction: as the front reaches a pane edge, content there stretches toward it. Samples stay
    // inside the pane, so the window frame never moves.
    float2 toEdge = float2(pos.x < size.x * 0.5 ? -1.0 : 1.0, pos.y < size.y * 0.5 ? -1.0 : 1.0);
    float2 edgeDist = float2(min(pos.x, size.x - pos.x), min(pos.y, size.y - pos.y));
    float2 nearEdge = exp(-edgeDist / max(w * 0.6, 1.0));
    float arrive = exp(-x * x * 0.35);
    offset -= toEdge * nearEdge * lens * 0.6 * arrive * fade;

    // (3) channel separation: red and blue ride +chan / -chan of green's offset; small, so text stays sharp.
    float2 pg = inside(pos + offset, size);
    float2 pr = inside(pos + offset * (1.0 + chan), size);
    float2 pb = inside(pos + offset * (1.0 - chan), size);
    half4 g = layer.sample(pg);                       // (1) the snapshot is the base
    half4 col = half4(layer.sample(pr).r, g.g, layer.sample(pb).b, g.a);

    // (4) four rings behind the front, leading edge first, fading as they expand.
    half4 rings[4] = { c0, c1, c2, c3 };
    half3 ringCol = half3(0.0h);
    float ringA = 0.0;
    for (int i = 0; i < 4; i++) {
        float ri = front - float(i) * w * 0.9;
        float xi = (dist - ri) / (w * 0.75);
        float a = exp(-xi * xi) * (1.0 - float(i) * 0.08) * (ri > 0.0 ? 1.0 : 0.0);
        ringCol += rings[i].rgb * half(a);
        ringA += a;
    }
    ringCol = ringA > 0.001 ? ringCol / half(ringA) : ringCol;
    float a = clamp(ringA, 0.0, 1.0) * strength * fade * (1.0 - 0.35 * spread);

    // (6) edge highlights: a divider or border is a gradient that continues 4 pt along itself (text strokes
    // rarely do); it brightens while a ring crosses it.
    float2 sx = float2(1.0, 0.0), sy = float2(0.0, 1.0), run = float2(4.0, 0.0), rise = float2(0.0, 4.0);
    half gyL = abs(luma(layer.sample(pos - run + sy)) - luma(layer.sample(pos - run - sy)));
    half gyC = abs(luma(layer.sample(pos + sy)) - luma(layer.sample(pos - sy)));
    half gyR = abs(luma(layer.sample(pos + run + sy)) - luma(layer.sample(pos + run - sy)));
    half gxT = abs(luma(layer.sample(pos - rise + sx)) - luma(layer.sample(pos - rise - sx)));
    half gxC = abs(luma(layer.sample(pos + sx)) - luma(layer.sample(pos - sx)));
    half gxB = abs(luma(layer.sample(pos + rise + sx)) - luma(layer.sample(pos + rise - sx)));
    float line = float(max(min(gyL, min(gyC, gyR)), min(gxT, min(gxC, gxB))));
    float glow = clamp(line * 6.0, 0.0, 1.0) * clamp(ringA, 0.0, 1.0) * edge * fade;

    half3 rgb = col.rgb;
    if (dark > 0.5) {
        rgb = 1.0h - (1.0h - rgb) * (1.0h - ringCol * half(a));          // screen
        rgb += ringCol * half(glow * 0.55);                                // subtler in dark
    } else {
        rgb = rgb * mix(half3(1.0h), ringCol, half(a));                    // tint: white takes the ring's hue, text stays dark
        rgb = mix(rgb, min(ringCol * 1.25h, half3(1.0h)), half(glow));
    }
    // Where nothing bends, tints or glows, the pixel is left transparent so the LIVE pane shows through: the
    // snapshot only stands in under the halo, so a control that changes during the run (the undo bar rising, a
    // button's fade) is never frozen elsewhere, and the hand-back at the end is seamless.
    float influence = max(clamp(ringA, 0.0, 1.0), max(abs(lensProfile), arrive * max(nearEdge.x, nearEdge.y)));
    influence = clamp(influence * 3.0, 0.0, 1.0) * fade;
    // The send button is never drawn from the picture: a capsule the size of its frame, feathered 1.5 pt.
    if (hole.z > 0.0 && hole.w > 0.0) {
        float r = 0.5 * min(hole.z, hole.w);
        float2 c = hole.xy + 0.5 * hole.zw;
        float2 q = abs(pos - c) - (0.5 * hole.zw - r);
        float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
        influence *= smoothstep(-0.5, 1.0, sd);
    }
    return half4(clamp(rgb, 0.0h, 1.0h) * col.a, col.a) * half(influence);
}

// ---- THE CYBER WAVE AS A REVEAL (lead design 21 Nov 2026, after the films of the real sends; checks/sendwave_ref.py is the reference maths, every number comes in as a uniform) ----
// The layer is the picture of the screen AS IT STOOD AT THE PRESS, over the live screen (which already shows the new state). A hole grows from the origin: behind the front the picture is
// transparent and the LIVE screen shows, clean. Ahead of the band the picture is at rest, sharp, undisplaced. The bend (push along the ray), the colour fringe, the slices, the line of
// light, the four hues and the dot grid live only in the band at the front: a pulse with zero displacement on both sides of it. Nothing fades: when the front has left the farthest corner
// (travel = reach + 2.5 bands) the layer is empty and the stage removes it in that frame.
// p0 = (ampShare, ampMin, ampMax, ringGain: unused, the ringing is gone)   p1 = (bulge: unused, chroma, slip, tint)   p2 = (rim, band, dots, fadeFrom: unused)
// p3 = (sliceHeight, sliceMs, dotPitch, runMs)   p4 = (rimWidth, ringSpacing: unused, ringFall: unused, dotRadius)   p5 = (sliceThreshold, shade: unused, restLayer 0 or 1, 0)
static float hash1(float a) { return fract(sin(a * 127.1) * 43758.5453); }

[[ stitchable ]] half4 sendWaveCyber(float2 pos, SwiftUI::Layer layer, float2 size, float2 origin, float t, float reach, float dark,
                                     half4 c0, half4 c1, half4 c2, half4 c3,
                                     float4 p0, float4 p1, float4 p2, float4 p3, float4 p4, float4 p5, float4 hole) {
    float2 d = pos - origin;
    float dist = length(d);
    float2 dir = dist > 0.001 ? d / dist : float2(0.0);
    float amp = clamp(p0.x * reach, p0.y, p0.z);
    float wd = max(p2.y * reach, 1.0);
    float travel = reach + 2.5 * wd;
    float spread = t;                      // an even pace: the front takes the wave's whole time to leave the farthest corner (an ease-out quad had it two thirds across in two frames)
    float front = spread * travel;
    float x = (dist - front) / wd;
    // the band: nothing moves outside |x| = 2.5
    float win = 1.0 - smoothstep(1.5, 2.5, abs(x));
    float crest = 2.33 * x * exp(-x * x) * win;
    float bandG = exp(-x * x * 0.7) * win;
    float2 off = -dir * (amp * crest);
    // The slips: a row's sideways slip is a smooth function of y (the hash at the slice's two edges, blended by a smoothstep), never one hard-edged slab per slice: slabs 8 pt high stepped the
    // key's round picture into square blocks and tore text into dark stripes (wave-w7). The slip stays at most p1.z, on the same slice height, rhythm and share of rows.
    float sly = pos.y / p3.x;
    float sli = floor(sly);
    float slf = sly - sli;
    float st = floor(t * p3.w / p3.y);
    float g = (mix(hash1(sli * 13.7 + st * 71.3), hash1((sli + 1.0) * 13.7 + st * 71.3), slf * slf * (3.0 - 2.0 * slf)) - 0.5) * 2.0;
    off.x += g * p1.z * bandG * smoothstep(p5.x, p5.x + 0.3, abs(g));
    float2 ch = dir * (p1.y * abs(crest) * amp * 0.35);
    float2 pg = pos + off;
    half4 gs = layer.sample(inside(pg, size));
    half4 col = half4(layer.sample(inside(pg + ch, size)).r, gs.g, layer.sample(inside(pg - ch, size)).b, gs.a);
    // the hole: transparent behind the front, the picture at rest ahead of it
    // With a rest layer (the system's own snapshot of the screen, p5.z = 1) the picture exists ONLY in the band: alpha 0 on both sides of it; without one (the Mac) it also covers the rest ahead.
    float picA = smoothstep(-0.7, 0.0, x) * (p5.z > 0.5 ? 1.0 - smoothstep(1.5, 2.5, x) : 1.0);
    half3 pr = col.rgb * half(picA);
    float pa = float(col.a) * picA;
    // the four hues across the band, leading edge first
    half4 rings4[4] = { c0, c1, c2, c3 };
    float sidx = clamp((0.4 - x) / 1.2, 0.0, 1.0) * 3.0;
    int hi = min(int(floor(sidx)), 2);
    half3 hue = mix(rings4[hi].rgb, rings4[hi + 1].rgb, half(sidx - float(hi)));
    float at = exp(-x * x) * p1.w * win;
    if (dark > 0.5) {
        pr = 1.0h - (1.0h - pr) * (1.0h - hue * half(at * picA));
    } else {
        pr = pr * (1.0h - half(at) * (1.0h - hue));
    }
    // light on the band, drawn over the live screen too: the dot grid and the line of light just inside the front
    float2 gq = abs(fract(pos / p3.z) - 0.5);
    float dots = (length(gq) < p4.w ? 1.0 : 0.0) * bandG * p2.z;
    float rim = exp(-pow((dist - front + 0.35 * wd) / p4.x, 2.0)) * p2.x;
    half lightA = half(clamp(dots + rim, 0.0, 1.0));
    pr = pr * (1.0h - lightA) + hue * lightA;
    float outA = pa + float(lightA) * (1.0 - pa);
    // the send key is never drawn from the picture: a capsule the size of its frame, feathered 1.5 pt
    float keyMask = 1.0;
    if (hole.z > 0.0 && hole.w > 0.0) {
        float r = 0.5 * min(hole.z, hole.w);
        float2 c = hole.xy + 0.5 * hole.zw;
        float2 q = abs(pos - c) - (0.5 * hole.zw - r);
        float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
        keyMask = smoothstep(-0.5, 1.0, sd);
    }
    return half4(clamp(pr, 0.0h, 1.0h), half(clamp(outA, 0.0, 1.0))) * half(keyMask);
}
"""#
}