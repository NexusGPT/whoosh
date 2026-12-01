import SwiftUI

/// The open mail's geometry, read off the accepted drawing (docs/design/boards/iphone-screens-s1, g2.mjs screens 23 to 32, kit `.subj`, `.mh`,
/// `.msg p`, `.fold`, `.kv`, `.more3`, `.file`, `.sheet`, `.sr`). It reuses the phone's metrics (`PhoneMetrics`) and adds only what a mail
/// needs. Each number is private to this screen and is listed in docs/lanes/openmail.md for the constants ledger.
enum ThreadMetrics {
    /// `.subj h4`: 23 pt bold, line 1.2.
    static let subject = TextStyleToken(size: 23, lineHeight: 27.6, weight: .bold, emphasis: .bold, tracking: -0.28, monospaced: false)
    /// iphone-duo-s1 duo.css:15 `.mailm .subj h4{font-size:22px}`: the title on the Duo's mail (beside the column, and the upright split's top
    /// half, `.dtp .mailm`), 22 pt on the same 1.2 line and tracking.
    static let subjectDuo = TextStyleToken(size: 22, lineHeight: 26.4, weight: .bold, emphasis: .bold, tracking: -0.264, monospaced: false)
    /// `.msg p`: the READING size of the accepted drawing, 16 pt on a 1.46 line. A written mail's text is drawn at this size; the check
    /// IP-openmail-body-reading-size reads it back and goes red below it (the lead measured about 5 pt of ink on the phone before).
    static let reading = TextStyleToken(size: 16, lineHeight: 23, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.mh b`: the sender's name, 16 pt semibold; `.mh small`: 13 pt.
    static let sender = TextStyleToken(size: 16, lineHeight: 21, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.fold div`: one line per earlier message, 13.5 pt.
    static let strip = TextStyleToken(size: 13.5, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.kv`: the opened header, 14 pt.
    static let header = TextStyleToken(size: 14, lineHeight: 18, weight: .regular, emphasis: .medium, tracking: 0, monospaced: false)
    /// `.chip`: the label chip, 12 pt semibold.
    static let chip = TextStyleToken(size: 12, lineHeight: 15, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.sheet h5`: a sheet's title, 20 pt bold.
    static let sheetTitle = TextStyleToken(size: 20, lineHeight: 24, weight: .bold, emphasis: .bold, tracking: -0.2, monospaced: false)
    /// One step under the sheet title (the phone's headline, 17 bold): a Block title tries it on one line before it breaks an address.
    static let sheetTitleSmaller = TextStyleToken(size: 17, lineHeight: 22, weight: .bold, emphasis: .bold, tracking: -0.2, monospaced: false)
    /// The code in the pill: one step up from the body, semibold, tabular figures (whooshText sets them).
    static let code = TextStyleToken(size: 20, lineHeight: 25, weight: .semibold, emphasis: .semibold, tracking: 1.5, monospaced: false)

    /// `.msg` and `.subj` side padding.
    static let side: CGFloat = 18
    /// `.fold div{padding:9px 18px}` (iphone-screens-s1 index.html): a folded earlier mail's line, above and below its words.
    static let foldPad: CGFloat = 9
    /// `.btn.t{height:40px}` (index.html): a sheet's text button, no ground.
    static let textButton: CGFloat = 40
    /// iphone-duo-s1 duo.css:15 `.mailm .subj{padding-top:22px}` (C2: the title 22 under the closed Duo's top, the column drawing the top line)
    /// and duo.css:65 `.dtp .mailm .subj{padding-top:4px}` (the upright split's top half).
    /// UNIT E1.1: this page sets its own top, so it reads the frame's ONE Duo top air (44, DUO_TOP_AIR_PT) in place of the drawing's 22.
    static let subjectTopInColumn: CGFloat = PhoneMetrics.duoTopAir
    static let subjectTopUpright: CGFloat = 4
    /// `.subj{padding:6px 18px 12px}`: the room under the title block (the label line) before the Summary card or the first folded line.
    static let subjectBottom: CGFloat = 12
    /// The answered message's accent mark on its row's leading edge.
    static let answeredMark: CGFloat = 3
    /// The sender line's own height (the name 21 over "to me · …" 18): its touch reach is measured from it.
    static var senderRow: CGFloat { sender.lineHeight + PhoneType.footnote.lineHeight }
    /// index.html `.tr{gap:10px}` and `.ic{width:28px;height:28px}`: the top line's right group (the counter, up, down); each arrow's box is
    /// 28, its touch reaches 44 (Apple's target) without taking room: half the difference each side.
    static let topRightGap: CGFloat = 10
    static let topSignBox: CGFloat = 28
    static var topSignReach: CGFloat { (PhoneMetrics.roundButton - topSignBox) / 2 }
    /// `.gl{margin:0 16px;border-radius:14px}`, `.gr{min-height:46px;font-size:16.5px}`, `.gi{width:29px;border-radius:8px}` with its 19 px glyph,
    /// `.tick{width:22px}`, `.inp{height:50px}` (iphone-screens-s1 index.html, kit.css): a sheet's group card, its rows and its field.
    static let groupSide: CGFloat = 16
    static let groupRadius: CGFloat = 14
    static let groupRowMin: CGFloat = 46
    static let groupWord = TextStyleToken(size: 16.5, lineHeight: 21, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let tile: CGFloat = 29
    static let tileRadius: CGFloat = 8
    static let tileGlyph: CGFloat = 15
    static let tick: CGFloat = 22
    /// A nested label's indent per level in the label sheet (the Mac's menu indents by depth, PickerRow `indent`).
    static let labelIndent: CGFloat = 16
    static let fieldHeight: CGFloat = 50
    /// `.pline{padding:9px 12px}` (kit.css): the pictures line's height around its words.
    static let pictureLinePad: CGFloat = 9
    /// `.sumc` (index.html): `margin:0 16px 4px; padding:11px 13px; font-size:14.5px; line-height:1.4`; `.sumc small`: 12.5px, 600, 3px under it.
    static let summarySide: CGFloat = 16
    static let summaryPadV: CGFloat = 11
    static let summaryPadH: CGFloat = 13
    static let summaryLabelGap: CGFloat = 3
    static let summaryText = TextStyleToken(size: 14.5, lineHeight: 20.3, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let summaryLabel = TextStyleToken(size: 12.5, lineHeight: 16, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.kv b`: the header's key column.
    static let headerKey: CGFloat = 54
    /// `.kv div` rows and `.whyc div` rows: vertical padding.
    static let headerRowPad: CGFloat = 8
    /// `.lchip{padding:2px 8px}`: the chip's line is 15 + 2 + 2 = 19 (OM5 of local27: the chip line stood 22 and pushed the page 3 down).
    static let chipPadV: CGFloat = 2
    /// `.more3`: the three-dot pill, 38 x 20, fully round; its tap target is the phone's 44 pt.
    static let dotsWidth: CGFloat = 38
    static let dotsHeight: CGFloat = 20
    /// `.file i`: the file's kind tile, 34 x 40.
    static let fileTileW: CGFloat = 34
    static let fileTileH: CGFloat = 40
    /// `.file i` radius 7 and its 9 pt bold kind word; `.file` radius 13.
    static let fileTileRadius: CGFloat = 7
    static let fileChipRadius: CGFloat = 13
    static let fileTag = TextStyleToken(size: 9, lineHeight: 11, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)
    /// `.sr`: a sheet row's glyph and its vertical padding.
    static let sheetGlyph: CGFloat = 23
    static let sheetRowPad: CGFloat = 12
    /// `.sr` rows of a sheet, 47 pt apart as frame 28 draws them (12 above and below 17 pt words on a 23 pt line).
    static let sheetRowPitch: CGFloat = 47
    /// `.whyc{margin:4px 18px 12px}` (frame 31): the steps card 18 from the sheet's sides; 12 under it, 8 of them the sheet's own spacing.
    static let whyCardSide: CGFloat = 18
    static let whyCardBelow: CGFloat = 4
    /// `.sheet` side padding (`.sr` 22 pt).
    static let sheetSide: CGFloat = 22
    /// `.whyc b`: the step number's disc.
    static let stepDisc: CGFloat = 22
    /// `.ta`: the note's text box minimum height.
    static let noteHeight: CGFloat = 92
    /// The code pill is one 44 pt target tall (Apple's minimum), the inbox's `roundButton`.
    static let pillHeight = PhoneMetrics.roundButton
    /// A designed mail's box before its page has measured itself (then the page's own height at the fit).
    static let paperStart: CGFloat = 320
    /// The most paragraphs a written mail draws natively (a loop over mail content has a cap: CONSTRAINTS, memory rule of 10 Nov).
    static let paragraphsMax = 400
    /// Space between the blocks of the open message.
    static let blockGap = WhooshSpacing.s12
}
