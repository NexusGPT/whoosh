import SwiftUI

/// The look of screens 16 and 17, taken from the accepted drawing's own rules (docs/design/boards/iphone-screens-s1/kit.css and brand.css; the owner of 20 Nov:
/// the accepted mock-up judges the phone's look). Each value cites the rule it comes from; checks/mailboxesphone-check.py `IP-mailboxes-src.look-from-drawing`
/// reads the css and fails when a value here differs from it. Sizes the phone scale or WhooshSpacing already has are used from there, not repeated.
enum MailboxesLook {
    // The group card and its row (`.gl`, `.gr`: corner, gap under the card, a line's insets, gap and minimum height) are the FRAME's names, shared by Labels, Settings
    // and People: PhoneMetrics.groupRadius, groupGap, groupRowMin, groupRowPadV, groupRowLead, groupRowTrail, groupRowGap, and PhoneType.groupRow (the row's 16.5).
    // This file keeps what is Mailboxes' own.
    // The tile, its sign, the chevron and the count are the frame's shared group styles (PhoneMetrics.groupTile, PhoneGroupSign, PhoneGroupChevron, PhoneGroupCount): no
    // sign size, chevron size or count style is typed in this folder.
    /// kit.css:5 `.tick{width:22px;height:22px;box-shadow:inset 0 0 0 1.6px var(--ink3)}` and `.tick svg{width:14px;height:14px;stroke-width:2.6}`.
    static let tick: CGFloat = 22
    static let tickRing: CGFloat = 1.6
    static let tickGlyph: CGFloat = 14
    /// kit.css:32 `.sh{padding:6px 30px 7px}`: a section caption's insets; kit.css:35 `.note{padding:0 30px 12px}`.
    static let captionTop: CGFloat = 6
    static let captionSide: CGFloat = 30
    static let captionBottom: CGFloat = 7
    static let noteBottom: CGFloat = 12
    /// kit.css:33 `.btn{height:52px;border-radius:16px;margin:0 22px 10px}`: "Show selected" (the height and the corner are the phone scale's barButton and s16 already).
    static let buttonSide: CGFloat = 22
    static let buttonBottom: CGFloat = 10
    /// kit.css:24 `.chips span{gap:6px;border-radius:17px;padding:6px 12px 6px 7px;box-shadow:inset 0 0 0 1px var(--line);background:var(--card)}`,
    /// `.chips .on{padding-left:12px}`, `.chips .add{padding-left:10px}`. The rule `.chips span` also matches the span that holds an emblem (`<span class="emw">`),
    /// so the drawing's emblem stands in a ringed pill of its own inside the chip (the chip is 44 tall, the pill 32): drawn as the accepted mock-up draws it.
    static let chipRadius: CGFloat = 17
    static let chipGap: CGFloat = 6
    static let chipPadVertical: CGFloat = 6
    static let chipPadTrailing: CGFloat = 12
    static let chipPadLeading: CGFloat = 7
    static let chipOnLeading: CGFloat = 12
    static let chipAddLeading: CGFloat = 10
    /// kit.css:24 `.chips{gap:8px;padding:2px 16px 10px}`: the row of chips.
    static let chipsTop: CGFloat = 2
    static let chipsBottom: CGFloat = 10
    /// The travel past which a finger is a drag, not a press: 10 points, the system's list rule (the lead's ask of 21 Nov, "the system's own rule for a list").
    static let pressTravel: CGFloat = 10
    /// kit.css:24 `.chips span{font-size:14px}`: the chip's word, a drawn style of its own (the phone scale has no 14); the line height is the system font's normal at 14.
    /// The drawn accounts line is 57.0 apart on the rendered board (measured on the separators, lead, 21 Nov; the board's css names no line height for the small line, so the
    /// number is the measure). With the frame's padding twice and the name's own line, the address line takes what is left: 13 on about 15.55.
    static var accountLineDrawn: CGFloat { CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT) }
    static var subText: TextStyleToken {
        TextStyleToken(size: 13, lineHeight: accountLineDrawn - 2 * PhoneMetrics.groupRowPadV - PhoneType.groupRow.lineHeight, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    }
    /// kit.css:24 `.chips span{font-size:14px}` (see below).
    static let chipText = TextStyleToken(size: 14, lineHeight: 17, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
}
