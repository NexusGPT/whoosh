import CoreGraphics

/// UNIT D1a (the lead's figures for the owner's words of 29 Nov 09:49; docs/design/boards/iphone-duo-drag-r1, "Flat"): the drag's pure rules,
/// numbers in and numbers out. Nothing here reads a store, a clock or a view.
enum DuoDragRule {
    /// The narrow rest: the narrowest list whose lines still read, the phone's own list minimum (PANE_LIST_MIN_PT).
    nonisolated static let narrow = CGFloat(WhooshConstants.PANE_LIST_MIN_PT)
    /// A flick's reach: the rest is counted from where the finger left the line plus this share of a second of its speed.
    nonisolated static let flick = CGFloat(WhooshConstants.DUO_DRAG_FLICK_MS) / 1000
    /// The settle to the rest place: 240 ms, no bounce (the figures' `ease`, a cubic ease-out).
    nonisolated static let settleSeconds = Double(WhooshConstants.DUO_DRAG_SETTLE_MS) / 1000
    /// The mail's content at most this wide, centred in its half (the figures' "The mail" row).
    nonisolated static let column = CGFloat(WhooshConstants.DUO_MAIL_COLUMN_PT)
    /// The grip's touch area across the line (14 points either side) and its pill.
    nonisolated static let grip = CGFloat(WhooshConstants.DUO_GRIP_PT)
    nonisolated static let gripHalf = grip / 2
    nonisolated static let pill = CGSize(width: WhooshConstants.DUO_GRIP_PILL_W_PT, height: WhooshConstants.DUO_GRIP_PILL_H_PT)
    /// A width or height within this of a rest place stands on it.
    nonisolated static let epsilon = CGFloat(WhooshConstants.DUO_DRAG_EPSILON_PT)

    /// The three rest places on a half of `half` points: the mail in full screen, the narrow list, the half (today's).
    nonisolated static func places(half: CGFloat) -> [CGFloat] { [0, min(narrow, half), half] }

    /// A width the finger asks, kept between nothing and the half.
    nonisolated static func clamp(_ w: CGFloat, half: CGFloat) -> CGFloat { min(half, max(0, w)) }

    /// The rest place nearest to where a flick would end: the place plus `flick` seconds of the finger's speed (points per second).
    nonisolated static func rest(at w: CGFloat, velocity: CGFloat, places: [CGFloat]) -> CGFloat {
        let aim = w + velocity * flick
        return places.min { abs($0 - aim) < abs($1 - aim) } ?? w
    }

    /// The list's own laid-out width for a pane `w` wide on a half of `half`: from the half to the narrow rest the list lays out at the pane's
    /// width; under it the list keeps the narrow width and slides out whole to the left (`slide`), cut by the pane: never squeezed, never faded.
    nonisolated static func inner(_ w: CGFloat, half: CGFloat) -> CGFloat { w < half - epsilon ? max(w, min(narrow, half)) : w }
    nonisolated static func slide(_ w: CGFloat, half: CGFloat) -> CGFloat { w - inner(w, half: half) }

    /// A move from `a` to `b` reached a rest place it did not start on (the one light tick).
    nonisolated static func crossed(_ a: CGFloat, _ b: CGFloat, places: [CGFloat]) -> Bool {
        a != b && places.contains { p in p != a && min(a, b) <= p && p <= max(a, b) }
    }

    /// The stack's width beside a list of `lead` points in a space `space` wide: at the half the stack keeps the closed screen's width `cap`
    /// past the rest's gap `gap` (PhoneSideLayout's stackMax); under the half the cap is lifted and only the hairline `line` stands between.
    nonisolated static func stack(lead: CGFloat, half: CGFloat, space: CGFloat, gap: CGFloat, line: CGFloat, cap: CGFloat) -> CGFloat {
        let atHalf = lead >= half - epsilon
        let w = max(0, space - lead - (lead > 0 ? (atHalf ? gap : line) : 0))
        return atHalf && lead > 0 ? min(w, cap) : w
    }
}
