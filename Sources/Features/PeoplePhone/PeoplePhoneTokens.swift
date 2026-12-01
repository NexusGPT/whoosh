import SwiftUI

/// The people part's tokens: its drawn styles and metrics, each named once with the drawing's rule beside it. The views are in PeoplePhoneParts.swift.
/// Drawn styles no shared token holds, each with its rule quoted (the inbox does the same: `InboxDrawn.peekTitle`).
enum PeoplePhoneDrawn {
    /// The list's count: index.html:252 `.pp .cntp{color:var(--ink3);font-size:14px}`.
    static let count = TextStyleToken(size: 14, lineHeight: 18, weight: .regular, emphasis: .regular, tracking: 0, monospaced: false)
    /// The person head's name: index.html:253 `.chead b{font:700 23px -apple-system,sans-serif}`.
    static let headName = TextStyleToken(size: 23, lineHeight: 28, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)
}

enum PeoplePhoneMetrics {
    static let vipStar: CGFloat = 10                                        // the star after a name reads 11 across on the drawing (`.vip svg`, index.html:252), 15 at the footnote size: measured on pair 054
    static let headGapMark: CGFloat = 6                                     // mark to name: 6 puts the name at 213 with the mark 2 higher (circle centre 160; build c102811fb read 162 and the name 210)
    static let headGapName: CGFloat = 1                                     // name to address: the address stood 3 further low (243 against 237)
    static let actionRow: CGFloat = 49                                      // a card row's pitch: 49 on the drawing (VIP 282, Always notify 331, Block 380), built 45 (pair 055, build c102811fb)
    static let headGapCard: CGFloat = 2                                     // address to the first card: 262 against 258 once the two above are taken
    /// The head mark's gradient, kit.css:141 `.chead i{background:linear-gradient(160deg,#c9d8f5,#8fb0ea)}`: the two ends as strengths of the accent token over the drawing's
    /// ground (#c9d8f5 and #8fb0ea are about 35 % and 65 % of the accent on white). The board has no dark rule for `.chead i`, so dark draws the same two.
    static let headGradientFrom = 0.35
    static let headGradientTo = 0.65
    static let titleHeight: CGFloat = 52                                   // the large title's box (`.ttl{height:52px;padding:2px 18px 0}`, index.html:36)
    static let headMark: CGFloat = 64                                      // the person page's mark (`.chead i`, index.html:253)
    static let actionTile: CGFloat = 29                                    // a card row's tile (`.gi`, index.html:139)
    static let actionTileRadius: CGFloat = 8
    static let noteIcon: CGFloat = 30                                       // a note row's square (board `.nrow .ni`)
    static let noteIconRadius: CGFloat = 9
    static let noteIconGlyph: CGFloat = 18
    static let dueFill: Double = 0.16                                       // the due square's amber, as the board's 16 percent mix
}
