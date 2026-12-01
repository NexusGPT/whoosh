import SwiftUI

/// Unit M1 (DuoPanesLineOpen.swift): the line's shapes, the mail page's opening, Back's cover and the published line's anchor.

/// The transaction's mark the open's pass carries: the side column's key set changes in this animation for the line's open (PhoneDuoColumn's
/// key stack reads it; nil in every other transaction).
struct DuoLineOpenKeysFade: TransactionKey {
    static let defaultValue: Animation? = nil
}

/// The list pane's clip, lifted while the line's act runs: the pane, or the whole drawing (never animated: no animatable data).
struct DuoLineLiftedClip: Shape {
    let lifted: Bool
    func path(in rect: CGRect) -> Path { Path(lifted ? rect.insetBy(dx: -4000, dy: -4000) : rect) }
}

/// The mail's clip: from the line's box (local points, radius `r0`) to the whole page (radius 0) as its own copy `p` goes from `gen - 1` to
/// `gen`; or, during the finger's swipe, at the swipe's share.
struct DuoLineClip: Shape {
    var p: Double
    let gen: Int
    let from: CGRect
    let r0: CGFloat
    var share: CGFloat? = nil
    var animatableData: Double {
        get { p }
        set { p = newValue }
    }
    func path(in rect: CGRect) -> Path {
        let k = share ?? CGFloat(min(1, max(0, p - Double(gen - 1))))
        // open (and at rest): no clip at all, so what the page draws past its bounds (its grounds into the safe areas) stays drawn
        if k >= 1 || from.isNull { return Path(rect.insetBy(dx: -4000, dy: -4000)) }   // no line's box: no clip
        let box = CGRect(x: from.minX + (rect.minX - from.minX) * k, y: from.minY + (rect.minY - from.minY) * k,
                         width: from.width + (rect.width - from.width) * k, height: from.height + (rect.height - from.height) * k)
        return Path(roundedRect: box, cornerRadius: r0 * (1 - k), style: .continuous)
    }
}

/// An opacity that follows its own copy `p` from `gen - 1` to `gen` (each layer animates with its own time).
/// `nonisolated` (the lead's compile check, 29 Nov): the animation system reads `animatableData` off the main actor; plain numbers only.
nonisolated struct DuoLineFade: ViewModifier, Animatable {
    var p: Double
    let gen: Int
    let rising: Bool
    var animatableData: Double {
        get { p }
        set { p = newValue }
    }
    func body(content: Content) -> some View {
        let k = min(1, max(0, p - Double(gen - 1)))
        return content.opacity(rising ? k : 1 - k)
    }
}

/// The mail page in the right half (PhoneRootStack's thread route): the page laid out whole from the open's pass, seen through the clip, its
/// selection ground under it turning to paper, its content showing. Every other page, and the page outside an act, draws as before.
struct DuoLineOpenPage: ViewModifier {
    let route: PhoneRoute
    @State private var clip = DuoLineOpenPage.start
    @State private var wash = DuoLineOpenPage.start
    @State private var shown = DuoLineOpenPage.start
    @State private var origin: CGPoint = .zero
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    /// A page made by the open starts one step before the open's number: its first frame is the line's box.
    private static var start: Int { DuoPanesLineOpen.shared.openGen - (DuoPanesLineOpen.shared.act == .open || DuoPanesLineOpen.shared.act == .fade ? 1 : 0) }   // M2: the stack's fade too

    func body(content: Content) -> some View {
        let s = DuoPanesLineOpen.shared, gen = s.openGen
        if route.isThread {
            content
                .modifier(DuoLineFade(p: Double(shown), gen: gen, rising: true))
                .background {
                    ZStack {
                        PhoneGround.list
                        Rectangle().fill(WhooshPalette.selection).modifier(DuoLineFade(p: Double(wash), gen: gen, rising: false))
                    }
                    .opacity(reduceMotion || s.openFrom.isNull ? 0 : 1)
                }
                .clipShape(DuoLineClip(p: reduceMotion ? Double(gen) : Double(clip), gen: gen, from: (s.act == .swipe ? s.lineInRight() : s.openFrom).offsetBy(dx: -origin.x, dy: -origin.y),
                                       r0: PhoneMetrics.currentRowRadius, share: s.act == .swipe ? s.travel : nil))
                .onGeometryChange(for: CGPoint.self) { $0.frame(in: .global).origin } action: { origin = $0 }
                .onChange(of: gen, initial: true) { _, g in reveal(g) }
                .onChange(of: route, initial: true) { _, _ in DuoPanesLineOpen.shared.plainOpen() }   // a mail shown with no line: the content alone
        } else {
            content
        }
    }

    private func reveal(_ g: Int) {
        let s = DuoPanesLineOpen.shared
        guard clip != g else { return }
        let t = s.token
        if reduceMotion { clip = g; wash = g; shown = g; DuoPanesLineOpen.shared.settle(t); return }   // Reduce Motion: a cut (the lead, 03:47)
        if s.openFrom.isNull { wash = g }   // no line: no wash
        withAnimation(reduceMotion ? nil : DuoPanesLineOpen.clipCurve(DuoPanesLineOpen.clipMs).delay(DuoPanesLineOpen.clipDelay)) { clip = g } completion: { DuoPanesLineOpen.shared.settle(t) }
        withAnimation(reduceMotion ? nil : .linear(duration: Double(WhooshConstants.LINE_OPEN_WASH_MS) / 1000).delay(DuoPanesLineOpen.clipDelay)) { wash = g }
        withAnimation(reduceMotion ? nil : .easeOut(duration: Double(WhooshConstants.LINE_OPEN_CONTENT_MS) / 1000).delay(Double(WhooshConstants.LINE_OPEN_CONTENT_DELAY_MS) / 1000)) { shown = g }
    }
}

/// Back's ONE cover over the right half (drawn by the list pane, over the stack and under the travelling list): the thread page's opaque
/// ground, from the pane (radius 0) into the line's box (radius PhoneMetrics.currentRowRadius) in LINE_CLOSE_MS on the clip's curve; over its
/// last half its fill turns to the selection ground. Nothing at rest.
struct DuoLineCover: View {
    // made one step before the cover's number: its first frame is its start box (the pane, or the swipe's clip)
    @State private var seen = DuoPanesLineOpen.shared.coverGen - 1
    @State private var lit = DuoPanesLineOpen.shared.coverGen - 1
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let s = DuoPanesLineOpen.shared
        if s.coverOn {
            GeometryReader { g in
                let o = g.frame(in: .global).origin, gen = s.coverGen
                ZStack {
                    PhoneGround.list
                    Rectangle().fill(WhooshPalette.selection).modifier(DuoLineFade(p: Double(lit), gen: gen, rising: true))
                }
                .clipShape(DuoLineCoverShape(p: Double(seen), gen: gen, from: s.coverFrom.offsetBy(dx: -o.x, dy: -o.y), to: s.coverTo.offsetBy(dx: -o.x, dy: -o.y)))
                .onChange(of: gen, initial: true) { _, now in close(now) }
            }
            .allowsHitTesting(false).accessibilityHidden(true)
        }
    }

    private func close(_ g: Int) {
        let s = DuoPanesLineOpen.shared
        guard s.coverReady, seen != g else { return }   // the closing starts once its target box is known
        let t = s.token, ms = DuoPanesLineOpen.closeMs
        if reduceMotion { seen = g; DuoPanesLineOpen.shared.settle(t); return }   // Reduce Motion: a cut, the cover goes at once
        withAnimation(reduceMotion ? nil : DuoPanesLineOpen.clipCurve(ms)) { seen = g } completion: { DuoPanesLineOpen.shared.settle(t) }
        withAnimation(reduceMotion ? nil : .linear(duration: DuoPanesLineOpen.closeHalf).delay(DuoPanesLineOpen.closeHalf)) { lit = g }
    }
}

/// The cover's box: from `from` (radius 0) to `to` (radius PhoneMetrics.currentRowRadius) as its copy `p` goes from `gen - 1` to `gen`.
struct DuoLineCoverShape: Shape {
    var p: Double
    let gen: Int
    let from: CGRect
    let to: CGRect
    var animatableData: Double {
        get { p }
        set { p = newValue }
    }
    func path(in rect: CGRect) -> Path {
        let k = CGFloat(min(1, max(0, p - Double(gen - 1))))
        let box = CGRect(x: from.minX + (to.minX - from.minX) * k, y: from.minY + (to.minY - from.minY) * k,
                         width: from.width + (to.width - from.width) * k, height: from.height + (to.height - from.height) * k)
        return Path(roundedRect: box, cornerRadius: PhoneMetrics.currentRowRadius * k, style: .continuous)
    }
}

/// The line being opened (or the current line Back asks) publishes its drawn box; the list resolves it once (InboxPhoneScreen).
struct DuoLineAnchor: PreferenceKey {
    static let defaultValue: Anchor<CGRect>? = nil
    static func reduce(value: inout Anchor<CGRect>?, nextValue: () -> Anchor<CGRect>?) { value = value ?? nextValue() }
}

/// The list's resolver of a published line: an overlay that holds a reader only while a line is published or a close asks for one.
struct DuoLineAnchorReader: View {
    let anchor: Anchor<CGRect>?
    let pane: String?

    var body: some View {
        let s = DuoPanesLineOpen.shared, ask = s.lineAsk
        if anchor != nil || s.wantsLine {
            GeometryReader { p in
                let o = p.frame(in: .global).origin
                let box = anchor.map { p[$0].offsetBy(dx: o.x, dy: o.y) }
                Color.clear
                    .onChange(of: box, initial: true) { _, b in DuoPanesLineOpen.shared.lineSeen(b, pane: pane) }
                    .onChange(of: ask) { _, _ in DuoPanesLineOpen.shared.lineSeen(box, pane: pane) }
            }
            .allowsHitTesting(false).accessibilityHidden(true)
        }
    }
}
