import SwiftUI

/// RULING E1.5 (the lead, 26 Nov; sessions s247 and s248 on c143dec80: a tap on the closed Duo's search field's last 4 points raised no keyboard,
/// and a tap there or under the field opened a result line standing unseen under the foot, 8 of 8). The foot is bar content and its host takes
/// touches on its LAID box only (s16, s247, s248), which ends at the safe edge. This band is the frame's own view (not bar content), laid by
/// layout from the safe edge to the screen's bottom, CLEAR (it draws nothing). It stands only at rest of the closed Duo's own foot (PhoneFrame
/// places it, and the band asks `stands` in its own body). A tap in it inside a drawn control of the foot's row does that control's own act by its existing path; any other tap
/// does nothing and passes nothing to the page under the foot. Boxes are read at the tap only; no timer, nothing per frame. A pane's foot can
/// use it by one call: `.overlay(alignment: .bottom) { PhoneFootBand(keys: keys) }` on the pane.
///
/// UNIT E2 (the lead's order, 26 Nov; s292 on 322a472c2, the opened Duo: the list half's y 637, 2 under the foot's box, did nothing): with two
/// panes the frame's ONE band lies across both halves, so its tap asks which half it falls in. Over the list pane's bar (its served box,
/// PhonePaneFootBox, x only) it gives THAT foot's controls from its own key set (the surface the pane foot names, `listSurface`) and its own
/// boxes (`paneGive`); elsewhere the frame's own foot as in E1. The upright split's list part has no frame band under it: it takes its own
/// (`pane`, PhonePaneFoot's one call). Served: `foot_band_taps`, `foot_band_given`, `foot_band_half`.
struct PhoneFootBand: View {
    let keys: PhoneKeySet
    /// A pane foot's own band (the upright split's list part): its keys only; it serves no `foot_touch_bottom` (that is the frame foot's).
    var pane = false

    var body: some View {
        // RULING E1.6 (round 2): whether the band stands is asked HERE, in the band's own body, so a keyboard notice or a focus change draws
        // this small body again, never the frame's. Not standing: no view, no touch area (the band's onDisappear puts laidBottom back to 0)
        if Self.stands(keys) {
            // a line of no height at the safe edge (the overlay's bottom); its background reaches the screen's bottom by layout (ignoring the
            // container's bottom safe area), no inset read or kept
            Color.clear.frame(height: 0).frame(maxWidth: .infinity)
                .background(alignment: .top) {
                    Color.clear
                        .contentShape(Rectangle())
                        .onTapGesture(coordinateSpace: .global) { p in Self.tap(keys, at: p, pane: pane) }
                        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { if !pane { Self.laidBottom = $0 } }
                        .onDisappear { if !pane { Self.laidBottom = 0 } }
                        .ignoresSafeArea(.container, edges: .bottom)
                        .accessibilityHidden(true)
                }
        }
    }

    /// The band stands: the closed Duo's own foot shown at rest (not raised, the keyboard down, its field holding no focus).
    @MainActor static func stands(_ keys: PhoneKeySet) -> Bool {
        let s = PhoneFrameState.shared
        let focused = s.findFocus.map { $0.surface == keys.surface && $0.focus } ?? false
        return s.keyboardHeight == 0 && !keys.findRaised && !focused
    }

    /// The band's laid bottom in global points while it stands, else 0 (served `foot_touch_bottom`). Plain: no view reads it.
    @MainActor static var laidBottom: CGFloat = 0
    /// Taps the band took since the launch, and what the last one gave ("field", a key's id, or "" for nothing). Plain: no view reads them.
    @MainActor static var taps = 0
    @MainActor static var given = ""
    /// E2.4: the half the last tap fell in ("stack" or "list"). E2.1: the list pane's foot's surface, named by that foot while it draws.
    @MainActor static var half = ""
    @MainActor static var listSurface = ""

    /// The tap, at the tap: the drawn boxes as the frame holds them now (the field key's served box, the find field's drawn box, the row's drawn box).
    @MainActor static func tap(_ keys: PhoneKeySet, at p: CGPoint, pane: Bool = false) {
        taps &+= 1; defer { if !given.isEmpty { PhoneTouchRecord.acted() } }
        // E2.1: over the list half the list pane's own foot gives, from its own keys and boxes, at its own rest; else nothing
        if !pane, inListHalf(p) { half = "list"; given = PhoneFrameKeys.keys(for: listSurface).map { stands($0) ? paneGive($0, at: p) : "" } ?? ""; return }
        half = pane ? "list" : "stack"
        if pane { given = paneGive(keys, at: p); return }
        let s = PhoneFrameState.shared
        if let key = keys.fieldKey, let box = PhoneKeyLive.box(key.id), box.contains(p) {   // unit K1: the box of the frame now
            given = key.id; key.press()                                  // the field key's own act (PhoneFrameKeyButton presses it)
        } else if let find = keys.find, s.findField.contains(p) {
            given = "field"; PhoneFindTaps.field &+= 1; find.focused.wrappedValue = true   // the find field's own tap: counted, the screen's flag up
        } else if keys.find == nil, let field = keys.field, s.footDrawn.contains(p) {
            given = field.id; field.action()                             // the button form's own act (PhoneFootField's Button)
        } else {
            given = ""                                                   // nothing, and nothing passes to the page under the foot
        }
    }

    /// E2.1: two panes and the tap under the list pane's bar (its served box across its width; the band lies under it, so x only).
    @MainActor static func inListHalf(_ p: CGPoint) -> Bool {
        let box = PhonePaneFootBox.box
        return PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes && !listSurface.isEmpty && box.width > 0
            && p.x >= box.minX && p.x < box.maxX
    }

    /// E2.1: a pane foot's controls at the tap, by their drawn boxes as the frame holds them: a key's own box (way out, field key), the find
    /// field's drawn box, else the bar's box for the button field (the keys' boxes are asked first). Returns what it gave ("" for nothing).
    @MainActor static func paneGive(_ keys: PhoneKeySet, at p: CGPoint) -> String {
        let s = PhoneFrameState.shared
        if let key = keys.foot.first(where: { $0.slot != .field && (PhoneKeyLive.box($0.id)?.contains(p) ?? false) }) { key.press(); return key.id }
        if let find = keys.find, s.findField.contains(p) { PhoneFindTaps.field &+= 1; find.focused.wrappedValue = true; return "field" }
        if keys.find == nil, let field = keys.field, PhonePaneFootBox.box.contains(p) { field.action(); return field.id }
        return ""
    }
}
