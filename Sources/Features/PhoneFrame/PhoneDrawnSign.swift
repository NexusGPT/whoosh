import SwiftUI

/// The signs the board draws itself, by NAME: a key says `symbol: PhoneSigns.spark` and every place that draws a key's sign (the field's sign,
/// a sheet row) draws this shape instead of a system symbol. Neither icon set has an outlined four-point star (the system's `sparkle` and
/// `sparkles` are filled), so the board's own path (iphone-screens-s1 k.mjs:11 `spark`) lives here, ONCE, stroked as every drawn sign
/// (`.ph svg{fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}`). Moved from the open mail's
/// ThreadPhoneSpark.swift (lane/openmail aa661b0d4) on the lead's word, 20 Nov 15:5x.
enum PhoneSigns {
    /// The outlined four-point star (the reply's draft sign, the More list's Write a draft).
    static let spark = "whoosh.spark.outline"
    /// The top link's back chevron (k.mjs:9 `back`, `M14.5 5.5 8 12l6.5 6.5`): thin, as every drawn sign, not the system's heavy chevron.
    static let back = "whoosh.back.outline"

    /// The row's paperclip (k.mjs:10 `clip`): the board's thin clip, about 8 by 9 points of ink in its 14 point box, not the system's
    /// `paperclip` that fills the whole box (pair 001, 20 Nov: built about 13 points and light).
    static let clip = "whoosh.clip.outline"

    /// True when `symbol` names a drawn sign of this file, not a system symbol.
    static func isDrawn(_ symbol: String) -> Bool { symbol == spark || symbol == back || symbol == clip }
}

/// The drawn sparkle on its 24-point box.
struct PhoneSparkOutline: Shape {
    /// The drawn stroke on the 24-point box (`stroke-width:1.7`).
    static let stroke: CGFloat = 1.7

    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / 24
        let o = CGPoint(x: rect.midX - 12 * s, y: rect.midY - 12 * s)
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: o.x + x * s, y: o.y + y * s) }
        var path = Path()
        path.move(to: p(12, 4.5))
        path.addCurve(to: p(18, 10.5), control1: p(12.6, 8.1), control2: p(14.4, 9.9))
        path.addCurve(to: p(12, 16.5), control1: p(14.4, 11.1), control2: p(12.6, 12.9))
        path.addCurve(to: p(6, 10.5), control1: p(11.4, 12.9), control2: p(9.6, 11.1))
        path.addCurve(to: p(12, 4.5), control1: p(9.6, 9.9), control2: p(11.4, 8.1))
        path.closeSubpath()
        return path
    }
}

/// The drawn back chevron on its 24-point box: k.mjs:9 `back: p('<path d="M14.5 5.5 8 12l6.5 6.5"/>')`.
struct PhoneBackOutline: Shape {
    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / 24
        let o = CGPoint(x: rect.midX - 12 * s, y: rect.midY - 12 * s)
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: o.x + x * s, y: o.y + y * s) }
        var path = Path()
        path.move(to: p(14.5, 5.5))
        path.addLine(to: p(8, 12))
        path.addLine(to: p(14.5, 18.5))
        return path
    }
}

/// The drawn paperclip on its 24-point box: k.mjs:10 `clip: p('<path d="m19 11.5-7 7a4.2 4.2 0 0 1-6-6l7.2-7.2a2.8 2.8 0 0 1 4 4l-7 7a1.4 1.4 0
/// 0 1-2-2l6.3-6.3"/>')`. Each arc's radius is under half its chord, so SVG draws it as the half circle on that chord (centres 9,15.5 / 15.2,7.3 /
/// 9.2,15.3), with the sweep flag 1: the angle grows, which is clockwise on screen.
struct PhoneClipOutline: Shape {
    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / 24
        let o = CGPoint(x: rect.midX - 12 * s, y: rect.midY - 12 * s)
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: o.x + x * s, y: o.y + y * s) }
        func half(_ cx: CGFloat, _ cy: CGFloat, _ r: CGFloat, from a: Double, _ path: inout Path) {
            path.addArc(center: p(cx, cy), radius: r * s, startAngle: .degrees(a), endAngle: .degrees(a + 180), clockwise: false)
        }
        var path = Path()
        path.move(to: p(19, 11.5))
        path.addLine(to: p(12, 18.5))
        half(9, 15.5, 3 * 2.squareRoot(), from: 45, &path)            // to 6,12.5: the chord 6√2, the radius 3√2
        path.addLine(to: p(13.2, 5.3))
        half(15.2, 7.3, 2 * 2.squareRoot(), from: 225, &path)          // to 17.2,9.3: the radius 2√2
        path.addLine(to: p(10.2, 16.3))
        half(9.2, 15.3, 2.squareRoot(), from: 45, &path)               // to 8.2,14.3: the radius √2
        path.addLine(to: p(14.5, 8))
        return path
    }
}

/// A drawn sign by its name, in a `size` point box, its stroke scaled from the 24-point board (`stroke-width:1.7`, round caps and joins).
/// Colour: the caller's foreground style.
struct PhoneDrawnSign: View {
    let name: String
    let size: CGFloat

    private var style: StrokeStyle { StrokeStyle(lineWidth: PhoneSparkOutline.stroke * size / 24, lineCap: .round, lineJoin: .round) }

    var body: some View {
        Group {
            if name == PhoneSigns.back { PhoneBackOutline().stroke(style: style) }
            else if name == PhoneSigns.clip { PhoneClipOutline().stroke(style: style) }
            else { PhoneSparkOutline().stroke(style: style) }
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}
