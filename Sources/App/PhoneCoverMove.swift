import SwiftUI

/// The reply's card at progress `p` (0: the field, 1: the stack's half), the stack behind it at the same `p`. Animatable: `p` changes in the
/// keyboard's own update (PhoneCoverHost reads the keyboard's inset), so every frame of the card, its words and the dim follow the keyboard's
/// duration and curve.
/// `nonisolated` (lead, 21 Nov, compile probe29: "conformance of 'PhoneCoverMove' to protocol 'Animatable' crosses into main actor-isolated code"):
/// the animation system reads `animatableData` off the main actor, as for RowExitEffect (InboxList/ListChrome.swift:167). The members that read the
/// frame's state and build the view say `@MainActor` themselves.
nonisolated struct PhoneCoverMove: ViewModifier, Animatable {
    var p: CGFloat
    let route: PhoneRoute?
    let closing: Bool
    let box: CGRect             // the layer: its origin in global points, its size in its own points
    let scale: CGFloat          // the space's scale (a test space larger than the device): global points over the layer's own
    /// The root stack's box (global), handed by the host, which re-reads it on every change (the lead, local42: the card at rest from 72, the
    /// stack from 62: read inside this animated modifier it was not re-read when the stack's box moved)
    let stack: CGRect
    let fade: Double            // Reduce Motion's fade
    @Environment(\.colorScheme) private var scheme

    var animatableData: CGFloat {
        get { p }
        // the spring's last drawn value stood at 0.996 at rest (the lead, local46: the card's top 65 for the stack's 62, cover_p 0.996): its last
        // hundredth is the rest itself
        set { p = newValue > 0.99 ? 1 : newValue }
    }

    @MainActor func body(content: Content) -> some View {
        content
            .scaleEffect(1 - (1 - PhoneCoverMetrics.behindScale) * p)
            .overlay { WhooshPalette.windowScrim.color(scheme).opacity(PhoneCoverMetrics.scrimShare * Double(p)).allowsHitTesting(false) }
            .overlay(alignment: .topLeading) {
                if route == nil { Color.clear.frame(width: 0, height: 0).onAppear { PhoneCover.drawnP = 0 } }   // no card: no progress served
                if let route { card(route).opacity(fade).accessibilityIdentifier("iphone-root.cover").onAppear { PhoneFrameState.shared.coverFirstFrame() } }
            }
    }

    /// The field's frame in the layer's points; none measured: a line at the layer's foot.
    @MainActor private var field: CGRect {
        let f = PhoneFrameState.shared.replySource
        let k = max(scale, 0.01)
        return f.height > 0 ? CGRect(x: (f.minX - box.minX) / k, y: (f.minY - box.minY) / k, width: f.width / k, height: f.height / k)
                            : CGRect(x: 0, y: box.height, width: box.width, height: 0)
    }

    /// The card's box at `p`: its bottom edge stays on the field until the keyboard reaches it, then is the keyboard's top; its top edge grows
    /// from the field's top to the half's top. THE WHOLE WIDTH from its first picture (the lead's ruling, 21 Nov, film motion-q6 of fcf3b6da7:
    /// "Reply" and "Cancel" cut at the card's left edge while it rose): a window rising over the page laid out at its final width.
    /// The stack's top in the layer's points (0 or less): where the card's top stands at rest.
    @MainActor private var rest: CGFloat {
        let top = stack.height > 0 ? min(0, (stack.minY - box.minY) / max(scale, 0.01)) : 0
        // THE OPENED DUO'S REPLY IS A PLAIN PANE (drawing O2; the owner on his Duo, 24 Nov: a card with large top corners under a grey band): at rest the reply's half is its ground from the SCREEN's top down, no band
        guard plainPane else { return top }
        let screen = PhoneFrameState.shared.screen
        return screen.height > 0 ? min(top, (screen.minY - box.minY) / max(scale, 0.01)) : top
    }

    /// The reply beside the mail on the opened Duo (the two panes, drawing O2): the right half is a plain pane on the mail pane's own ground, a
    /// hairline between the halves (the side pane's); no card, no band, no rounded corner but the screen's own. The phone and the closed Duo keep
    /// the card that grows from the field to the screen's corners.
    @MainActor private var plainPane: Bool { PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes }

    @MainActor private var cardBox: CGRect {
        let f = field
        // the card reaches down to the field's bottom on every frame: the keyboard, a window above the app, covers what is under its top, so
        // the edge seen IS the keyboard's top, in step with it (the lead, Cancel films q2: a strip of mail between a card edge of ours and
        // the keyboard while both moved)
        // and at rest it ends on the keyboard's top, the layer's own bottom (the lead, build 2da45e552: the raised field stands 8 above the
        // keyboard, so a card ending on the field left 538 to 546 of mail under it): the card's edge reaches the layer's bottom with `p`
        let bottom = f.maxY + max(0, box.height - f.maxY) * p
        // its top reaches the STACK's top at rest, never only this page's (the lead, local36: the card 73 to 832, the stack from 62: the
        // dimmed mail showed in the 11 between): `rest` is the stack's top in the layer's points, 0 or above
        let top = min(f.minY * (1 - p) + rest * p, bottom - f.height)
        return CGRect(x: 0, y: top, width: box.width, height: max(0, bottom - top))
    }

    /// The page's content: in from 20 % to 70 % of the opening; out from 100 % to 60 % of the way back; never gone on the first frame.
    @MainActor private var contentOpacity: Double {
        let m = PhoneCoverMetrics.self
        let v = closing ? (p - m.leaveTo) / (1 - m.leaveTo) : (p - m.contentFrom) / (m.contentTo - m.contentFrom)
        return Double(min(1, max(0, v)))
    }

    @MainActor private func card(_ route: PhoneRoute) -> some View {
        let c = cardBox
        if !closing { PhoneActClock.openingFrame(p: p, top: c.minY) }
        // the content's first drawn frame (its opacity above 0): the foot's keys may pass to the card from now on (PhoneFrameState.handFoot);
        // after this pass, never inside it (a state write in a body)
        if !closing, contentOpacity > 0, !PhoneFrameState.shared.coverContentDrawn {
            DispatchQueue.main.async { PhoneFrameState.shared.setCoverContentDrawn() }
        }
        PhoneCover.drawnP = p   // the progress last drawn, for the state row (`cover_p`): the dim is its share   // the opening on the frame's own clock (cover_press_*_ms, cover_tops)
        let r = field.height / 2
        // the top corners take the screen's own corner only as the card's top reaches the screen's top (where the glass rounds it too); lower,
        // they are the field's: a corner of 56 in the middle of the screen cut the page's first line at the left (film motion-q6)
        // the opened Duo's plain pane (O2): the field's capsule corners go to none as it grows, never to the screen's 56
        let corner = plainPane ? r * (1 - p) : r + (PhoneCoverMetrics.screenCorner - r) * max(0, 1 - c.minY / PhoneCoverMetrics.screenCorner)
        let shape = UnevenRoundedRectangle(topLeadingRadius: corner, bottomLeadingRadius: r * (1 - p), bottomTrailingRadius: r * (1 - p), topTrailingRadius: corner,
                                           style: .continuous)
        return ZStack(alignment: .topLeading) {
            // C3 (lead, m11): the card is the FIELD's shape on its way back (its ring and its shadow), never a bare white box over the mail
            shape.fill(PhoneFrameGrounds.ground(for: route.surfaceName).color)
                // the opened Duo's plain pane draws no ring of its own at rest (O2: the one hairline is the side pane's, between the halves)
                .overlay { shape.strokeBorder(WhooshGlass.hairline, lineWidth: WhooshMetrics.separator).opacity(plainPane ? Double(1 - p) : 1) }
                // its shadow goes as it grows (the lead, m13: at rest it drew a grey band under the page, 833 to 840)
                .shadow(color: WhooshGlass.shadow.color(scheme).opacity(Double(1 - p)), radius: swiftUIShadowRadius(cssBlur: PhoneMetrics.footShadowBlur), y: PhoneMetrics.footShadowY)
                .frame(width: c.width, height: c.height).offset(x: c.minX, y: c.minY)
            // the page rides with the card's top edge (never cut by it); its tools line is inside the mask, so it leaves with the card
            // ONE composited layer (the lead, phone film q1: the page's glass tools line and its glass "Cancel" stood at their final place over
            // the mail while the card was small): the page's glass is drawn inside the group, so the card's move, fade and mask take all of it
            PhoneRegistry.view(for: route)
                // R-O1, the parts at different speeds (the lead, film r1 of 678b98069: the title entering from beyond the left edge, the words'
                // line over the To line for 4 frames): the page is laid out at its place in the transaction that inserts it, never animated from
                // a first frame of its own; the card's progress alone moves it
                .transaction(value: route) { $0.animation = nil; $0.disablesAnimations = true }
                .environment(\.phonePageSurface, route.surfaceName)   // the cover's page, for its head (PhoneFrameState.topHead)
                .frame(width: box.width, height: box.height)
                // the page's own box as drawn, the card's offset in it (`cover_page_y`, `cover_page_h`): the lead, 21 Nov, the reply's head 7
                // higher while listening on the closed Duo; at rest the frame keeps the page's top on the layer's top in every state
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneCover.pageBox = $0 }
                .compositingGroup()
                .offset(y: max(0, c.minY - rest * p))   // the page itself stays at its place in the layer at rest; the card's ground covers the rest
                .opacity(contentOpacity)
                .allowsHitTesting(PhoneTouchRecord.open("reply-card-moving", p > 0.99 && !closing))
            // ONE HINT (the lead's ruling, film motion-q6: a darker copy of "Reply to …" travelled over the To line, two hints at once near the
            // end): the field's words leave with the foot; the page's own first line is the only hint, drawn by the page
            // the card's drawn box for the state row (`cover_card_y`, `cover_card_h`): a check reads it at rest against the keyboard's top
            Color.clear.frame(width: c.width, height: c.height)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setCoverCard($0) }
                .position(x: c.midX, y: c.midY).allowsHitTesting(false)
        }
        .frame(width: box.width, height: box.height, alignment: .topLeading)
        .mask(alignment: .topLeading) { shape.frame(width: c.width, height: c.height).offset(x: c.minX, y: c.minY) }
    }
}
