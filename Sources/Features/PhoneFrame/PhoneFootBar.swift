import SwiftUI

/// The phone's foot bar: the way out, the field, the field's key (layout D). Glass on what floats, paper under it (look S1). The field takes
/// every point the two keys leave, so its phrase shows whole at the phone's width (red 1, F1).
struct PhoneFootBar: View {
    let keys: PhoneKeySet
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var served: CGRect = .zero   // the foot box this bar served last (it takes back only its own)
    @State private var epochs = PhoneKeyEpochs()   // a place that went and comes back is a new view (PhoneKeyEpochs)
    /// The opened Duo's list pane (duo.css `.dpl .bar{left:12px;right:12px;height:54px}`, `.bb` and `.fld` 54): its own sides and heights.
    var pane = false

    var body: some View {
        let _ = PhoneBodies.ran(.foot)   // unit R2.2: this body's runs in the turn
        HStack(spacing: PhoneMetrics.footGap) {
            // one place per SLOT, not per key: on a push the field's box stays and each key keeps its circle while its sign and words change
            // (the lead's design of 17:3x on the film a1: the foot cut to the mail's keys seven frames before the page arrived)
            ForEach(Array(zip(epochs.ids(keys.foot.map(place)), keys.foot)), id: \.0) { _, key in
                if key.slot == .field, let find = keys.find {   // the typing form (PhoneFootFind.swift); raised, it holds the way-out as its last word
                    PhoneFootFindField(surface: keys.surface, field: key, find: find, mic: keys.fieldAccessory, sign: keys.fieldSign,
                                       wayOut: PhoneFrameState.shared.context.columnEdge != nil && PhoneFrameState.shared.context.columnPlace == .own ? nil : keys.keys(in: .wayOut).first, side: pane ? PhoneMetrics.paneBarHeight : nil).layoutPriority(1)
                        .offset(y: keys.findRaised && !pane ? -PhoneFrameState.shared.footLift : 0)   // the frame's own lift; a pane's bar sits on the keyboard by its own inset
                } else if key.slot == .field {
                    PhoneFootField(field: key, mic: keys.fieldAccessory, sign: keys.fieldSign, side: pane ? PhoneMetrics.paneBarHeight : nil).layoutPriority(1)
                } else if !keys.findRaised {   // raised (the keyboard up), the field is alone across the foot: no side key (frames 18, 19)
                    PhoneFrameKeyButton(key: key, side: pane ? PhoneMetrics.paneBarHeight : nil)
                        .phoneKeyArrives(key.id).transition(PhoneFrameMotion.keyComesOrGoes)   // a key of one screen only: a small scale with the fade
                }
            }
        }
        .animation(reduceMotion || PhoneSendCut.now || PhoneSwipeCut.now ? nil : DuoLineOpenStack.keysFade ?? PhoneFrameMotion.push, value: keys.surface)   // the whole foot changes WITH the push, never before it
        // the list pane's row as tall as its field and circles (duo.css `.dpl .bar{height:54px}`): the keys' 60 tap areas reach past it, so the
        // field and the keys stand on the mail foot's line (both 54, both bottoms at the arrangement's drop)
        .frame(height: pane ? PhoneFramePaneFoot.barHeight(keys) : nil)   // raised: the field and its offers' line, whole (PhoneFramePaneFoot)
        .padding(.horizontal, pane ? PhoneMetrics.paneBarSide : PhoneMetrics.footInset)
        // the bar's own box, before any lift (the lift is an offset of the field inside it): the lift is computed from this box, never from the
        // field's lifted one, so it cannot feed back on itself
        // ONE WRITER of the frame's foot box: the stack's own foot; a pane's bar serves its box under its own name (`pane_foot_box`)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if pane { PhonePaneFootBox.box = $0 } else { PhoneFrameState.shared.setFootBox($0); served = $0 } }
        .onDisappear { if pane { PhonePaneFootBox.box = .zero } else { PhoneFrameState.shared.clearFootBox(if: served) } }   // no bar drawn, no bar served (its own box only)
        .whooshAx("iphone-frame.foot")
        // looks.css `.bar{bottom:42px}` on the 874 screen: 8 above the home area's line, inside the bar's own placement (no inset read); the
        // keyboard's lift is computed from the box above, so a raised field still meets the keyboard's top
        .padding(.bottom, pane ? 0 : PhoneMetrics.footAboveSafe)
    }

    /// A slot and the form drawn in it (the body's three branches; a side key under a raised field draws nothing), for its identity.
    private func place(_ key: PhoneKey) -> String {
        let form = key.slot == .field ? (keys.find != nil ? "find" : "field") : (keys.findRaised ? "none" : "key")
        return key.slot.rawValue + "." + form
    }
}

/// The ground under the foot keys: the PAGE'S OWN ground (the screen's declared ground, PhoneFrameGrounds: paper on list pages, the grouped
/// ground on grouped pages, black in dark), OPAQUE, over the foot bar's own box down to the screen's bottom edge. The owner, 20 Nov 13:19 (his
/// rule of 8 Nov: no faded text, nothing read through a card) and the lead's decision, which overrides the drawings' `.fade`: no gradient, so
/// no line is ever faded above the foot or read through the field. The page ends its last line above it: the foot is bar content, so the
/// page's bottom inset is the bar's height. The keys float on this clean ground. Takes no touch.
struct PhoneFootGround: View {
    let ground: Color
    /// The frame's own foot serves its box (`ground_y`); a pane's foot does not (the lead's pair tool, 0c64ab835: the opened Duo's `ground_y`
    /// 579 was the list pane's ground, last to write).
    var serves = true
    /// The closed Duo's column edge: the ground stops at it (the lead, s18: the ground drawn over the column's strip cut its third key), so it
    /// reaches only the other horizontal edge and the bottom.
    var column: HorizontalEdge? = nil
    /// A pane's foot serves its own ground by its pane's name instead (PhonePanes.grounds, `pane_grounds`).
    @Environment(\.phonePane) private var pane

    var body: some View {
        ground
            .phoneFootEdge()   // E2.3: the hairline along its top edge (PhoneFootEdge)
            .ignoresSafeArea(.container, edges: Edge.Set([.bottom, .horizontal]).subtracting(column?.phoneEdgeSet ?? []))
            .allowsHitTesting(false)
            // red 3.1: the socket's `measure` served no frame for this layer on the phone; the frame keeps its box and the state row serves it
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in
                if serves { PhoneFrameState.shared.setGround(box) } else if let pane { PhonePanes.shared.setGround(pane, box) }
            }
            .onDisappear { if !serves, let pane { PhonePanes.shared.setGround(pane, nil) } }
    }
}

/// RULING E2.3 (the lead, 28 Nov; pictures s439 p1 and s431 o1 of build 87fa16f6d: a list's last line cut through its letters where the
/// foot's opaque ground begins, an edge the eye cannot read). A hairline along the top of a foot's ground, drawn with the inbox list's own row
/// separator (PhoneRow: WhooshPalette.separator, WhooshMetrics.separator / 2), on every ground it stands on (paper and grouped). No gradient, no
/// shadow, no blur; it takes no touch and lies over the ground's own box, so no served box moves (`ground_y`).
struct PhoneFootEdge: View {
    /// The edge it is laid on: the top of a foot's ground; the bottom of a top band (E2.8, PhoneTopEdge).
    var edge: VerticalEdge = .top
    var body: some View {
        Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
            .frame(maxHeight: .infinity, alignment: edge == .top ? .top : .bottom).allowsHitTesting(false).accessibilityHidden(true)
    }
}

extension View {
    /// The foot's edge on a ground: the frame's foot and each pane's foot (PhoneFootGround), the search's own bar ground.
    func phoneFootEdge() -> some View { overlay { PhoneFootEdge() } }
}

/// The foot is bar content (docs/lanes/duo-skill-read.md statement 6): `safeAreaBar(edge:)` from iOS 26, `safeAreaInset(edge:)` on iOS 18 to
/// 25. Always attached (empty when the screen has no keys), so a change of keys never changes the identity of the app it wraps.
extension View {
    @ViewBuilder
    func phoneFootBarPlacement<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        let bar = content()
        if #available(iOS 26.0, macOS 26.0, *) {
            safeAreaBar(edge: .bottom, spacing: 0) { bar }
        } else {
            safeAreaInset(edge: .bottom, spacing: 0) { bar }
        }
    }
}
