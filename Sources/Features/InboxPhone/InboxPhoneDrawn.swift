import SwiftUI

/// The inbox's drawn sizes that no shared token holds, each quoted from the phone board (docs/design/boards/iphone-screens-s1: index.html,
/// kit.css, g1.mjs, g0.mjs; points of the 402 x 874 phone, its status bar 62 tall). The look follows the mock-up (lead's rule of 20 Nov).
/// Rows for docs/CONSTANTS.md, named in docs/lanes/inbox.md (round 29).
enum InboxDrawn {
    /// kit.css `.cm svg{width:20px;height:20px;color:var(--ink2)}` with the board's 1.7 stroke on a 24 grid: the sign fills about 15 of its 20.
    static let menuSign: CGFloat = 20
    static let menuSignFont: CGFloat = 15
    /// g1.mjs screen 11: `<div class="peek" style="top:96px">` and `cm(..., "left:14px;top:312px;width:262px")`, from the phone's top;
    /// here from under the 62 tall status bar.
    static let peekTop: CGFloat = 34
    static let peekMenuTop: CGFloat = 250
    static let peekSide: CGFloat = 14
    /// kit.css `.empty .big{width:72px;height:72px;border-radius:50%;background:var(--tint);color:var(--accent)}`, `.big svg{width:34px}`.
    static let emptyBadge: CGFloat = 72
    static let emptySignFont: CGFloat = 26          // the 34 point svg box at the board's 24 grid: the sign about 26
    /// kit.css `.peek h6{margin:0 0 4px;font:700 18px/1.25 -apple-system}`: the long-press card's subject.
    static let peekTitle = TextStyleToken(size: 18, lineHeight: 22.5, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)
    /// kit.css `.sel5{left:10px;right:10px;height:60px;border-radius:30px}`.
    static let selectBarHeight: CGFloat = 60
    static let selectBarSide: CGFloat = 10
    static let selectBarInset: CGFloat = 8          // `.sel5{padding:0 8px}`
    /// kit.css `.sel5{bottom:42px}`: from the phone's bottom edge (the screen's foot sits on the safe area, 34 above it).
    static let selectBarBottom: CGFloat = 42
    /// k.mjs `filter`: `M5 7.5h14M8 12h8M10.5 16.5h3` in a 24 grid, drawn in kit.css `.ic svg{width:23px}`: the widest line 14/24 of 23,
    /// about 14 points (the sign set at 20 drew it about 20 wide and heavy; the 17:21 picture of f5d01f4c8, 001).
    static let topFilterSign: CGFloat = 14
    /// kit.css `.pop{right:12px}` (drawing 13's filter menu); `.fchip{margin:0 18px 6px}` (its chip).
    static let popRight: CGFloat = 12
    static let chipSide: CGFloat = 18
    /// kit.css `.fchip{margin:0 18px 6px;padding:5px 8px 5px 11px}`: the chip sits right under the tabs, 6 above the list's top line; its
    /// pill 5 above and below the words, 11 before and 8 after (local8 pair 008: 9 lower and the list 12 lower, from a 44 tall layout box).
    static let chipBottom: CGFloat = 6
    static let chipPadV: CGFloat = 5
    static let chipPadLeading: CGFloat = 11
    /// kit.css `.peek{padding:16px 18px}`, `h6` 22.5, `small` 13, two `p` of 15/1.45 with 10 above each: the drawn card is 180 tall
    /// (g1.mjs screen 11 at top 96, its foot at 276), so it covers the pressed line (local8 pair 006: 35 shorter, the line read under it).
    static let peekCardHeight: CGFloat = 180
    /// The drawn body's lines ("Hi Assem," and three lines of the paragraph).
    static let peekLines = 4
    /// One point of room the frame's title line keeps beyond "+N" and its 8, so the frame stacks the count before the closed Duo's head line
    /// finds no room for "+N" (local8 Duo, French: the two equal widths rounded apart and "+N" went).
    static let headFitSlack: CGFloat = 1
}

/// The board's signs where the inbox draws a sign the board names otherwise (g1.mjs screen 11 `cm([... ["Mark unread", "eye"], ["Why here?",
/// "spark"], ... ["Junk", "alert", ...]])`; screen 12 `.sel5` `${I.eye}Unread`), as SF Symbols.
enum InboxDrawnSigns {
    static let read = "eye"
    static let why = "sparkle"
    static let junk = "exclamationmark.circle"
}

extension InboxPhoneProbe {
    /// The same account as a mail line's emblem: never the sign-in mark (no board draws it on a mail line: k.mjs `row` draws `em(m.acc)`; the
    /// mark `em(..., "warn")` is drawn on the accounts pages only, g4.mjs 53 and g0.mjs 6b).
    static func rowMark(_ a: PhoneAccount) -> PhoneAccount {
        PhoneAccount(id: a.id, name: a.name, address: a.address, colour: a.colour, group: a.group, iconId: a.iconId, needsAttention: false)
    }
}
