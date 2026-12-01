import SwiftUI

/// Where a drag has reached: nothing yet, inside the short act's word, or past it into the long act.
enum SwipeZone: Equatable, Sendable { case rest, short, long }

/// The swipe row's geometry, read off the accepted drawing (docs/design/boards/iphone-screens-s1: kit.css `.swr` and brand.css `.swx .smp`
/// shift the line 128 pt; 1 CSS px = 1 pt). Rows to add to docs/CONSTANTS.md, named in docs/lanes/swipes.md:
/// SWIPE_SHORT_PT, SWIPE_LONG_PT, SWIPE_EDGE_GUARD_PT, SWIPE_COACH_COUNT, SWIPE_PAST_LONG_FOLLOW, SWIPE_SHADOW_PT.
enum SwipeMetrics {
    /// The short act's word sits inside this width; a release past it runs the short act.
    static let short: CGFloat = 128
    /// A release past this width runs the long act.
    static let long: CGFloat = 256
    /// A rightward drag that starts nearer than this to the screen's left edge belongs to the system's back swipe, never to the row.
    static let edgeGuard: CGFloat = 20
    /// The first swipes that carry the coach line (journeys row 12: "the first three swipes show one coach line").
    static let coachSwipes = 3
    /// Past the long width the row follows the finger at this share (a soft stop).
    static let pastLongFollow: CGFloat = 0.3
    /// The Snooze sheet's title: 20 pt bold, the drawn rule of every sheet title (kit.css `.sheet h5{font:700 20px/1.2 ...; letter-spacing:-.01em}`);
    /// the open mail's sheets draw the same (ThreadMetrics.sheetTitle, ThreadPhoneMetrics.swift:21). The frame serves no shared sheet title.
    static let sheetTitle = TextStyleToken(size: 20, lineHeight: 24, weight: .bold, emphasis: .bold, tracking: -0.2, monospaced: false)
    /// The strip's side padding: the word and the sign stand 24 pt from the screen's edge (kit.css `.swa{padding:0 24px 0 0}` and `.swrt .swa{padding:0 0 0 24px}`).
    static let stripSide: CGFloat = 24
    /// The Snooze sheet's rows (kit.css `.sr{padding:12px 22px;gap:14px;font-size:17px}`, `.sr em{font-size:15px}`): side 22, row 47 tall.
    static let sheetSide: CGFloat = 22
    static let sheetRow: CGFloat = 47
    /// The coach line's type: the board's small caption of an act, 11.5 pt (brand.css `.caps span small{font-size:11.5px}`), line height 14.
    static let coachLinePt: CGFloat = 14
    static let coachType = TextStyleToken(size: 11.5, lineHeight: 14, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// The coach line is at most this many lines, broken where the two halves are most even (English: "Pull further" / "for Mark unread"); never cut, never scaled:
    /// a language where two lines of this size do not fit the strip shows no coach line (SwipeStrip, ViewThatFits).
    static let coachLines = 2
    /// The shifted row's shadow radius (the drawing's 22 px blur).
    static let shadowRadius: CGFloat = 11

    static func zone(_ dx: CGFloat) -> SwipeZone {
        let d = abs(dx)
        return d >= long ? .long : (d >= short ? .short : .rest)
    }

    /// The zone a release commits: where the row is, or the short act for a fast flick that was already half way.
    static func released(dx: CGFloat, predicted: CGFloat) -> SwipeZone {
        let z = zone(dx)
        if z == .rest && abs(dx) >= short / 2 && abs(predicted) >= short * 2 { return .short }
        return z
    }

    /// The row's offset for a finger translation: 1:1 up to the long width, then the soft stop.
    static func follow(_ translation: CGFloat) -> CGFloat {
        let a = abs(translation)
        if a <= long { return translation }
        let sign: CGFloat = translation < 0 ? -1 : 1
        return sign * (long + (a - long) * pastLongFollow)
    }

    /// The offset a test door holds a row at, for a slot: exactly its zone's width.
    static func offset(_ slot: SwipeSlot) -> CGFloat {
        let w = slot.isLong ? long : short
        return slot.rightward ? w : -w
    }
}
