import SwiftUI

/// The grouped list's numbers, from the phone board (docs/design/boards/iphone-screens-s1/kit.css), for every grouped page (Settings, Labels,
/// People, Notes, Mailboxes): the card and its rows. The group parts (LabelsPhone/PhoneGroupParts.swift) read them; none is typed in a caller.
/// The second `.gr` rule of kit.css (`min-height:42px;padding-top:7px;padding-bottom:7px`) is `.ios .gr`, the board's own iOS Settings frame
/// (g5.mjs screen 73): no app group takes it.
extension PhoneMetrics {
    static let groupRadius: CGFloat = 14     // `.gl{margin:0 16px 14px;border-radius:14px;background:var(--card);overflow:hidden}`
    static let groupGap: CGFloat = 14        // `.gl{margin:0 16px 14px}`: 14 under a card, before the next
    static let groupRowMin: CGFloat = 46     // `.gr{min-height:46px}`
    static let groupRowPadV: CGFloat = 10    // `.gr{padding:10px 12px 10px 14px}`: 10 above and 10 below the row's content
    static let groupRowLead: CGFloat = 14    // `.gr{padding:10px 12px 10px 14px}`: 14 on the leading side
    static let groupRowTrail: CGFloat = 12   // `.gr{padding:10px 12px 10px 14px}`: 12 on the trailing side
    static let groupRowGap: CGFloat = 12     // `.gr{gap:12px}`: between the row's tile, words and trailing part
}

/// THE SIGNS OF A GROUP CARD, named once for every screen that draws one (Mailboxes, Settings, AI settings, Labels, People). Lead, 20 Nov
/// (pairs 020 and 091, build f5d01f4c8): on two screens the tile's sign filled about 20 of the 29 point tile, drawn about 13 with a thin
/// stroke; each screen sized its own. The board draws every sign in a 24 point viewBox (k.mjs:3 `p = d => <svg viewBox="0 0 24 24">`) with
/// `.ph svg{stroke-width:1.7}`, and most signs keep 4 of the 24 empty on each side (k.mjs `tray` starts at 4), so a sign's INK is its box's
/// 16 / 24. A system symbol is sized to that ink (its font size is about its ink), at a light weight for the 1.7 stroke.
extension PhoneMetrics {
    static let groupTile: CGFloat = 29          // kit.css `.gi{width:29px;height:29px;border-radius:8px}`
    static let groupTileRadius: CGFloat = 8     // `.gi{border-radius:8px}`
    static let groupSignBox: CGFloat = 19       // `.gi svg{width:19px;height:19px}`
    static let signViewBox: CGFloat = 24        // k.mjs:3, every drawn sign
    static let signMargin: CGFloat = 4          // k.mjs `tray` `M4 13.5`: 4 of the 24 empty each side
    /// The tile sign's ink, 19 x 16 / 24 = 12.7 points (the mailboxes helper's measure of the drawing, 708e2aaf1).
    static var groupSignInk: CGFloat { groupSignBox * (signViewBox - 2 * signMargin) / signViewBox }
    /// `.ph svg{stroke-width:1.7}` at 19 of 24: a 1.35 point line on a 12.7 point sign. The lead's reading of 20 Nov (Mailboxes beside drawings
    /// 16 and 17, build 98df41cfb): the light weight drew a hairline, fainter than the drawing; medium is the system weight nearest that line.
    static let groupSignWeight: Font.Weight = .medium
    /// kit.css `.chev svg{width:15px;height:15px;stroke-width:2.2}`: the box and the line on the 24 box (1.375 points at 15); the ledger's
    /// GROUP_CHEVRON_BOX_PT and GROUP_CHEVRON_STROKE (docs/CONSTANTS.md, lane/integ89 0dc6ac254).
    static let groupChevronBox = CGFloat(WhooshConstants.GROUP_CHEVRON_BOX_PT)
    static let groupChevronStroke = CGFloat(WhooshConstants.GROUP_CHEVRON_STROKE)
}

/// The sign inside a group tile (`.gi svg`): a system symbol at the drawn ink and weight, in the tile's ink (`.gi{color:var(--ink2)}`; a
/// coloured tile, `.gi.t-*{color:#fff}`, passes white). Every group card draws its tile's sign with this; no screen types a size for it.
struct PhoneGroupSign: View {
    let symbol: String
    var ink: ThemeColor = WhooshPalette.secondaryLabel

    var body: some View {
        Image(systemName: symbol).font(.system(size: PhoneMetrics.groupSignInk, weight: PhoneMetrics.groupSignWeight))
            .foregroundStyle(ink).accessibilityHidden(true)
    }
}

/// The chevron at a group line's end (`.chev`, brand.css `.s1 .chev{color:var(--glyph3);opacity:1}`, b.mjs `--glyph3` = tertiaryLabel): the
/// board's own path, k.mjs `fwd` `M9.5 5.5 16 12l-6.5 6.5` (the back chevron mirrored), stroked 2.2 of 24 in its 15 point box, so its centre
/// stands 12 + 7.5 = 19.5 from the card's edge and the count ends 15 + 12 further in (lead, 20 Nov: the system chevron drew smaller and
/// lighter, its centre 15 from the edge).
struct PhoneGroupChevron: View {
    var body: some View {
        PhoneBackOutline()
            .stroke(style: StrokeStyle(lineWidth: PhoneMetrics.groupChevronStroke * PhoneMetrics.groupChevronBox / PhoneMetrics.signViewBox,
                                       lineCap: .round, lineJoin: .round))
            .scaleEffect(x: -1, y: 1)
            .frame(width: PhoneMetrics.groupChevronBox, height: PhoneMetrics.groupChevronBox)
            .foregroundStyle(WhooshPalette.tertiaryLabel).accessibilityHidden(true)
    }
}

/// A group line's count or value (`.gv{color:var(--ink3)}`; b.mjs's S1 look gives `--ink3` = secondaryLabel): 15.5 in the second ink, on one
/// line (lead, 20 Nov: the third ink drew it fainter than drawn; the owner's rule: no faded text).
struct PhoneGroupCount: View {
    let words: String

    var body: some View {
        Text(words).phoneText(PhoneType.groupCount).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
    }
}
