import SwiftUI
#if canImport(UIKit)
import UIKit
#elseif canImport(AppKit)
import AppKit
#endif

/// iPhone inbox geometry, read off the picked boards: layout iphone-layout-3/mail-26 (boxes) and style
/// iphone-style/glass-light (CSS `.rb` `.bbar` `.spill` `.r` `.tile` `.track` `.undo` `.edgeB`). 1 CSS px = 1 pt.
/// Finding for the root: these belong in a phone extension file under Sources/Design (frozen for this lane).
enum PhoneMetrics {
    static let gutter = WhooshSpacing.s16
    static let roundButton: CGFloat = 44          // `.rb`, Apple's 44 pt target
    static let selectWidth: CGFloat = 86          // `.pb` Select / Edit
    static let barButton: CGFloat = 52            // `.bbar .rb`
    static let barGap = WhooshSpacing.s8          // 16 + 52 + 8 = the pill's left edge, 76
    static let searchPill: CGFloat = 250          // `.spill` width at rest
    static let searchPillOpen: CGFloat = 310      // `.qpill` width docked over the keyboard
    static let mic: CGFloat = 36
    static let tile: CGFloat = 56                 // `.tile`
    static let tileSmall: CGFloat = 40            // `.tile.s40` on the Mailboxes screen
    static let tileRadius: CGFloat = 14
    static let tileRadiusSmall: CGFloat = 10
    static let currentRowRadius: CGFloat = 12     // duo.css `.row.cur{border-radius:12px}`, the opened Duo's current row
    static let currentQuiet = 0.84                // duo.css `.row.cur .r3,.tc,.mk{color:rgba(255,255,255,.84)}`
    static let tileStroke: CGFloat = 2
    static let tileStrokeSmall: CGFloat = 1.5
    static let tileGlyph: CGFloat = 27
    static let tileGlyphSmall: CGFloat = 20
    static let tileBadge: CGFloat = 10            // `.tile.bad::after`
    static let rowLeading: CGFloat = 90           // `.r .in` padding-left: tile 22 + 56 + 12
    static let tileX: CGFloat = 22
    static let tileY: CGFloat = 12
    // a mail line as its source DRAWS it (look S1, index.html:40 `.row{padding:var(--rp) 16px var(--rp) 10px;border-bottom:1px solid var(--line)}`,
    // index.html:88 `.s1{--rp:10px}`; index.html:44-45 `.r2`, `.r3` `margin-top:1px`; index.html:22 `.ph{font:15px/1.3}`). The drawing's page
    // engine lays each line box on a WHOLE point (the 1.3 line's fraction dropped: 16 → 20, 15 → 19, 14 → 18), so the drawn line is
    // 10 + 20 + 1 + 19 + 1 + 18 + 10 + the 1 of its border = 80 points (the lead's reading of pair 001, local8: drawn 241, 321, 402, 482, 563,
    // 643, 723; the subject 21 under the name, the preview 19.5 under the subject). The hairline is drawn over the row's last point, so the
    // border's point (rowBorder) is added under the padding by the mail line; the search's rows keep the padding alone (their own lines).
    static let rowTop: CGFloat = 10
    static let rowBottom: CGFloat = 10
    static let rowBorder: CGFloat = 1
    static let rowLineGap: CGFloat = 1
    static let rowLineHeight: CGFloat = 1.3       // `.ph` line-height, times each line's own size
    /// A line box of the board's 1.3 line, as its page engine draws it: whole points, the fraction dropped.
    static func boardLine(_ size: CGFloat) -> CGFloat { (size * rowLineHeight).rounded(.down) }
    static let unreadDot: CGFloat = 10            // `.r .ud`
    static let unreadX: CGFloat = 7
    static let unreadY: CGFloat = 20
    static let swipeWidth: CGFloat = 110          // `.r .sw`: the word sits inside it; release past it commits
    static let previewLines = 3
    static let trackHeight: CGFloat = 36          // `.track`
    static let segmentHeight: CGFloat = 32
    static let segmentPad: CGFloat = 13
    static let undoWidth: CGFloat = 270           // LEAVING: an `.undo` capsule takes `.frame(maxWidth: .infinity)`, its ground, then `.phoneUndoSides()` (PhoneCapsule.swift); kept until its four callers move
    // look S1 (index.html): `.top{height:44px}` then `.ttl{height:52px;padding:2px 18px 0}` and `.tabs{height:40px;gap:18px;padding:0 18px}`:
    // under the 62 pt safe area the title block runs 106 to 158 (its words from 108), the tabs 158 to 198, the list's hairline at 198
    static let titleTop: CGFloat = 44
    static let titleBlock: CGFloat = 52
    static let titleBlockTop: CGFloat = 2
    static let titleSide: CGFloat = 18
    static let tabsHeight: CGFloat = 40
    static let tabsGap: CGFloat = 18
    static let tabLine: CGFloat = 2               // `.tabs .on::after{height:2px;border-radius:2px}`, laid on the list's hairline
    static let edgeFade: CGFloat = 150            // `.edgeB` scroll-edge fade to paper; look S1 `.fade`, the ground under the foot keys
    static let groupRow: CGFloat = 52             // `.gr`
    static let accountRow: CGFloat = 56           // `.ar`
    static let mailboxRow: CGFloat = 44           // `.mr`
    static let cardRadius: CGFloat = 24           // `.cardL`
    static let tick: CGFloat = 24                 // `.tick`
    static let personMark: CGFloat = 38           // look S1 `.pp i`: a person's round initials mark in a list
    static let personMarkLarge: CGFloat = 76      // look S1: the same mark on the person's page
    static let listBottomRoom: CGFloat = 120      // the last row clears the bar and the undo capsule
    static let keyTarget = CGFloat(WhooshConstants.PHONE_KEY_TARGET_PT)   // a frame key's tap height
    static let keyWidth = CGFloat(WhooshConstants.PHONE_KEY_WIDTH_PT)    // a foot key's tap width (red 1, F1)
    static let columnKeyTrail = CGFloat(WhooshConstants.DUO_COLUMN_KEY_TRAIL_PT) // `own`: from a key circle's outer side to the screen's edge, as the system's own
    static let columnWidth = CGFloat(WhooshConstants.DUO_COLUMN_PT)   // `own`: the closed Duo's column of keys, from the screen's edge
    /// `own`: every column key's frame, ONE width (lead, 20 Nov, the owner's Duo picture: three sizes and three x places when a word widened its
    /// key): centred on the circle's axis and as wide as the column allows on both sides of it, 2 x (84 - 24 - 26) = 68. Its word wraps inside it.
    static var columnKeyWidth: CGFloat { 2 * (columnWidth - columnKeyTrail - barButton / 2) }
    /// The room between a column key's frame and the screen's edge that puts its circle's outer side at columnKeyTrail (the circle centred in it).
    static var columnKeyEdgePad: CGFloat { max(0, columnKeyTrail - (columnKeyWidth - barButton) / 2) }
    static let undoOutline = CGFloat(WhooshConstants.UNDO_OUTLINE_PT)      // the undo capsule's outline (SPEC A112b)
    /// E2.1 (the lead, 28 Nov; the owner, 27 Nov): no sign, word, field or key of the frame
    /// nearer than this to a side of the screen (SIDE_AIR_PT 16). The frame's side numbers below read it; the drawings' rules follow (E2.2).
    static let sideAir = CGFloat(WhooshConstants.SIDE_AIR_PT)
    static let footInset: CGFloat = sideAir      // look S1 `.bar{left:16px;right:16px}` (E2.1, 28 Nov; was the drawn 10)
    static let footGap: CGFloat = 8              // `.bar{gap:8px}`; the field's inner padding 10 and 8, its phrase gap 4 (E2.4): the phrase whole at 402
    static let duoFieldOuter: CGFloat = sideAir  // duo.css `.fld.dfld{left:16px;right:4px}` (`.half.l`: mirrored; E2.1, was 12): the closed Duo's field, 16 from the
    static let duoFieldHeight: CGFloat = 54      // `.fld.dfld{height:54px}` (the real Duo, 15:48: drawn 52.5 inside a 60 row, its bottom 38 from the edge)
    static let duoFieldInner: CGFloat = 4        // app's outer side, 4 from the side of the system's column (the real Duo, 15:48: drawn 6 from the edge)
    static let fieldMic = CGFloat(WhooshConstants.PHONE_FIELD_MIC_PT)     // the field's microphone sign (board `.fi svg`)
    static let micReach = max(0, (keyTarget - fieldMic) / 2)              // each side's touch past the drawn sign: the key's touch is keyTarget wide
}

/// The phone's type roles: each is the iOS Dynamic Type default (Large) for the Mac role it twins
/// (glass-light board "Type scale": Mac 13 body = phone 17 body).
enum PhoneType {
    /// `.ttl h3{font:700 34px/1.15;letter-spacing:-.022em}` (look S1): 34 on a 39.1 line, tracking -0.022 em.
    static let largeTitle = TextStyleToken(size: 34, lineHeight: 34 * 1.15, weight: .bold, emphasis: .bold, tracking: -0.022 * 34, monospaced: false)
    static let title3 = TextStyleToken(size: 20, lineHeight: 25, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// An empty state's title (kit.css `.empty b{font:700 22px/1.2}`: the sign in its circle, this title, its text): 22 on a 26.4 line, bold.
    static let emptyTitle = TextStyleToken(size: 22, lineHeight: 22 * 1.2, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)
    static let headline = TextStyleToken(size: 17, lineHeight: 22, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    static let body = TextStyleToken(size: 17, lineHeight: 22, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let callout = TextStyleToken(size: 16, lineHeight: 21, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let subhead = TextStyleToken(size: 15, lineHeight: 20, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let footnote = TextStyleToken(size: 13, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// A mail line's three lines (look S1 `.from` 16, `.r2` 15, `.r3` 14), each 1.3 times its size tall (`.ph{font:15px/1.3}`). Weights as the
    /// drawing (lead, 20 Nov: the mock-up judges the phone's look, over the Mac's semibold): `.s1{--fw:500;--fwu:700}`, `.from{font-weight:var(--fw)}`,
    /// `.un .from{font-weight:var(--fwu)}`, `.un .r2{font-weight:500}`: the sender 500, unread 700; the subject regular, unread 500.
    static let rowSender = TextStyleToken(size: 16, lineHeight: PhoneMetrics.boardLine(16), weight: .medium, emphasis: .bold, tracking: 0, monospaced: false)
    static let rowSubject = TextStyleToken(size: 15, lineHeight: PhoneMetrics.boardLine(15), weight: .regular, emphasis: .medium, tracking: 0, monospaced: false)
    /// A column key's word and note, duo.css `.k{font:500 10.5px/12px;color:var(--ink2)}`: the key's pitch is the drawn 78 (`margin-top:10`, the
    /// 52 circle, `gap:4`, the 12 line); at the 11/16 caption it was 82 and the real Duo's last tool word came within 9 of More (15:48).
    static let columnWord = TextStyleToken(size: 10.5, lineHeight: 12, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)
    static let rowPreview = TextStyleToken(size: 14, lineHeight: PhoneMetrics.boardLine(14), weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// A line's tag (index.html:43 `.tag{font-size:11px;font-weight:600}` on the 1.3 line: 14): shorter than the sender's line, so it adds no
    /// height to its line; its ground reaches past it by the drawn padding (PhoneRowTag).
    static let rowTag = TextStyleToken(size: 11, lineHeight: PhoneMetrics.boardLine(11), weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
}

/// The phone's grounds. iOS: the system's own semantic colours, which are the board's values (white / system black list,
/// F2F2F7 / black grouped, the 12 % tertiary fill). The Mac-hosted preview falls back to the nearest Whoosh token.
/// Finding for the root: a phone ground token belongs in Sources/Design.
enum PhoneGround {
    static var list: Color {
        #if canImport(UIKit)
        Color(uiColor: .systemBackground)
        #else
        Color(nsColor: NSColor(name: nil) { $0.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? .black : .white })
        #endif
    }
    /// The list ground resolved for one scheme (gradients resolve their stops once, so they take this form).
    static func list(_ scheme: ColorScheme) -> Color {
        #if canImport(UIKit)
        Color(uiColor: UIColor.systemBackground.resolvedColor(with: UITraitCollection(userInterfaceStyle: scheme == .dark ? .dark : .light)))
        #else
        scheme == .dark ? Color(nsColor: .black) : WhooshPalette.background.color(.light)
        #endif
    }
    static var grouped: Color {
        #if canImport(UIKit)
        Color(uiColor: .systemGroupedBackground)
        #else
        Color(nsColor: NSColor(name: nil) { $0.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? .black : .windowBackgroundColor })
        #endif
    }
    static var card: Color {
        #if canImport(UIKit)
        Color(uiColor: .secondarySystemGroupedBackground)
        #else
        Color(nsColor: .controlBackgroundColor)
        #endif
    }
    static var trackFill: Color {
        #if canImport(UIKit)
        Color(uiColor: .tertiarySystemFill)
        #else
        Color(nsColor: .quaternaryLabelColor)
        #endif
    }
    /// `--snz` graphite, the same in both schemes: the Whoosh key-cap dark value.
    static let snooze = ThemeColor(light: WhooshPalette.keyCap.dark, dark: WhooshPalette.keyCap.dark)
}

/// THE TYPE SIZES once in a file that draws no view (the lead's ruling of 22 Nov, seams cell IP-seams-brand.size): moved here unchanged from
/// PhoneGroupMetrics.swift, PhoneTitleLine.swift and PhoneFootTools.swift, the files that draw their views.
extension PhoneType {
    /// `.gr{font-size:16.5px}` on the board's 1.3 line (`.ph{font:15px/1.3}`, PhoneMetrics.rowLineHeight).
    static let groupRow = TextStyleToken(size: 16.5, lineHeight: 16.5 * PhoneMetrics.rowLineHeight, weight: .regular, emphasis: .semibold, tracking: 0,
                                         monospaced: false)
}

extension PhoneType {
    /// kit.css `.gv{color:var(--ink3);font-size:15.5px;white-space:nowrap}` on the board's 1.3 line: a group line's count or value.
    static let groupCount = TextStyleToken(size: 15.5, lineHeight: 15.5 * PhoneMetrics.rowLineHeight, weight: .regular, emphasis: .semibold,
                                           tracking: 0, monospaced: false)
}

extension PhoneType {
    /// `.dhead h3{font:700 30px/1.15;letter-spacing:-.022em}` (and the opened Duo's list pane, `.dpl .ttl h3{font-size:30px}`).
    static let duoTitle = TextStyleToken(size: 30, lineHeight: 30 * 1.15, weight: .bold, emphasis: .bold, tracking: -0.022 * 30, monospaced: false)
    /// `.dhead small{font-size:14px}` on the board's 1.3 line.
    static let duoHeadSmall = TextStyleToken(size: 14, lineHeight: 14 * PhoneMetrics.rowLineHeight, weight: .regular, emphasis: .semibold, tracking: 0,
                                             monospaced: false)
}

extension PhoneType {
    /// `.rbar .rw{font-size:16px;font-weight:500}` on the board's 1.3 line.
    static let footToolWord = TextStyleToken(size: 16, lineHeight: 16 * PhoneMetrics.rowLineHeight, weight: .medium, emphasis: .semibold, tracking: 0,
                                             monospaced: false)
}
