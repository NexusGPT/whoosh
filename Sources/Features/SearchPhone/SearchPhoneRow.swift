import SwiftUI

/// Geometry this screen adds to `PhoneMetrics` (the inbox's own numbers; nothing else is invented here). Both are listed in
/// docs/lanes/searchphone.md for the constants ledger.
enum SearchPhoneMetrics {
    /// The skeleton's bar widths per row (sender, time, subject): the first six of the Mac skeleton's board set (SearchSkeleton.swift),
    /// so the first answer shows six rows; the bars are 9 pt tall, the Mac's value.
    static let skeletonBars: [(sender: CGFloat, time: CGFloat, subject: CGFloat)] = [(96, 38, 232), (118, 34, 196), (84, 40, 248), (132, 36, 170), (104, 38, 214), (90, 34, 236)]
    static let skeletonBarHeight: CGFloat = 9
    /// the accent's strength behind a chip that holds a value or has its picker open
    static let chipTint = 0.14
    /// the disc behind the no-match magnifier (frame 21: 72)
    static let noMatchDisc: CGFloat = 72
    /// frame 21's magnifier in its disc (kit.css `.empty .big` svg 24)
    static let noMatchSign: CGFloat = 24
    /// the count line's block (frames 19 to 21: its words centred 42 below the page's top, the hairline 62 below it)
    static let countBlock: CGFloat = 43.5
    static let countBottom: CGFloat = 0
    /// frame 22, kit.css: `.sheet` top radius 30, `.grab` 38 by 5, `.inp` 50 high radius 14 padding 14, `.btn` 52 high radius 16, the sheet's side margin 22, Cancel's line 40
    static let sheetRadius: CGFloat = 30
    static let grabberWidth: CGFloat = 38
    static let grabberHeight: CGFloat = 5
    static let nameField: CGFloat = 50
    static let nameFieldRadius: CGFloat = 14
    static let fieldSide: CGFloat = 14
    static let saveKey: CGFloat = 52
    static let saveKeyRadius: CGFloat = 16
    static let sheetSide: CGFloat = 22
    static let cancelKey: CGFloat = 40
    /// the empty state's block starts 154.5 under the count line (circle centre 296, frame 21)
    static let noMatchTop: CGFloat = 154.5
    /// frame 21 in points (re-measured on the drawing, circle centre 296): the block from the count line's foot (105.5) to the key's top (614) is 508.5, the key 52 and 10 above the closed line (676 to 723: 47 high)
    static let noMatchArea: CGFloat = 508.5
    static let noMatchKeyGap: CGFloat = 10
    /// how long after a sheet covers the search a focus loss still counts as the sheet's (a layout pass and the sheet's own dismissal): a private number
    static let coverGraceSeconds: Double = 3
    /// the empty block's own height (kit.css `.empty`: the 72 circle, 8 + 6, the 26.4 title, 6, two lines of 20): what a tight room keeps whole
    static let noMatchBlock: CGFloat = 158.4
    /// the chips line's room: its 44 (PhoneMetrics.roundButton, the chips' target height) and the 8 gap (PhoneMetrics.barGap) of the foot's column
    static var stripRoom: CGFloat { PhoneMetrics.roundButton + PhoneMetrics.barGap }
    static let moreLine: CGFloat = 47
    /// frame 18, kit.css `.rec`: the sign's size (19) and the line's padding above and below (11)
    static let idleSign: CGFloat = 14
    static let idleSignBox: CGFloat = 19
    /// the line's text height: 16 pt at the board's 1.3 (a line is 11 + 20.8 + 11 = 42.8, with the hairline 43)
    static let idleLineText: CGFloat = 20.8
    static let idleLineVertical: CGFloat = 11
    /// kit.css `.rec` side padding 18, `.sh` side padding 30 and bottom 7
    static let idleLineSide: CGFloat = 18
    static let idleHeaderSide: CGFloat = 30
    static let idleHeaderBottom: CGFloat = 7
    /// the people the idle screen lists
    static let idlePeople = 5
    /// the dim behind the save sheet: the label colour at this strength
    /// a filter picker shows this many 44 pt lines before it scrolls
    static let pickerRows = 6
    static var pickerMaxHeight: CGFloat { PhoneMetrics.mailboxRow * CGFloat(pickerRows) }
}

/// One result: the inbox line as frames 19 and 20 draw it (mark, sender and count, the time, the subject, one line of excerpt), with
/// what the Mac's search row adds: the matched words softly tinted in the subject and the passage, and, when the match is inside a file,
/// the attachment's name with a paperclip. The passage is the core's snippet; it replaces the preview line.
struct SearchPhoneRow: View {
    let result: SearchResult
    let account: PhoneAccount
    let terms: [String]
    @Environment(\.colorScheme) private var scheme
    @Environment(\.phoneFrame) private var frame
    /// The result whose mail stands beside the list (the two panes) is drawn selected, as the drawing's O3 draws the previewed row: the accent's tint (the same token the chips use).
    /// On the two panes the truth is what the right half shows: the panes serve which result's mail stands there (`DuoPanesActs.searchSelected`, state field
    /// `search_selected`); on one pane no row is drawn selected (the mail covers the list).
    private var selected: Bool {
        frame.arrangement == PhoneArrangementRule.twoPanes && DuoPanesActs.searchSelected(AppModel.shared) == row.messageId
    }
    /// The selected row's inks, as the inbox's current row draws them (PhoneRow: the solid selection, words in `onAccent`, quiet words at `currentQuiet`).
    private func ink<S: ShapeStyle>(_ own: S) -> AnyShapeStyle { selected ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(own) }
    private func quiet<S: ShapeStyle>(_ own: S) -> AnyShapeStyle { selected ? AnyShapeStyle(WhooshPalette.onAccent.opacity(PhoneMetrics.currentQuiet)) : AnyShapeStyle(own) }

    private var row: InboxRow { result.row }
    /// a match has its typed letters in bold; a related mail and the rest do not
    private var isMatch: Bool { result.part == .match }
    /// the matched words' mark: the look's own marker (`--mark`, index.html `mark{background:var(--mark);border-radius:3px;padding:0 1px;font-weight:650}`),
    /// the design token `WhooshPalette.searchMark` (the accepted mock-up judges the look; the Mac keeps the words)
    /// In the selected row the mark is a light translucent white (drawing O3), so the white letters stay readable on the selection; else the look's own marker.
    private var tint: Color { selected ? WhooshPalette.onAccent.color(scheme).opacity(SearchPhoneMetrics.chipTint) : WhooshPalette.searchMark.color(scheme) }

    /// The line as the frame draws a mail line (PhoneRow, the board's `.row`: the unread dot, the account's small mark, the sender with its count and the
    /// time, the subject with its clip, ONE line of excerpt; 80.5 points), with the matched words marked.
    var body: some View {
        let _ = PhoneBodies.ran(.srow)   // unit R2.2: this body's runs in the turn
        let passage = SearchPhoneWords.passage(result)
        HStack(alignment: .top, spacing: 0) {
            Group { if row.unread { Circle().fill(WhooshPalette.accent).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot).padding(.top, WhooshSpacing.s6) } else { Color.clear } }
                .frame(width: WhooshMetrics.unreadDot).padding(.trailing, WhooshSpacing.s8)
            PhoneAccountMark(account: account).padding(.top, WhooshSpacing.s2).padding(.trailing, WhooshSpacing.s10)
            VStack(alignment: .leading, spacing: PhoneMetrics.rowLineGap) {
                HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
                    Text(isMatch ? SearchPhoneFound.marked(row.senderName, result.senderMarks, tint: tint) : AttributedString(row.senderName))
                        .phoneText(PhoneType.rowSender, emphasized: row.unread).foregroundStyle(ink(WhooshPalette.label)).lineLimit(1)
                    if row.threadCount > 1 { Text("\(row.threadCount)").phoneText(PhoneType.footnote).foregroundStyle(quiet(WhooshPalette.secondaryLabel)) }
                    Spacer(minLength: WhooshSpacing.s6)
                    Text(PhoneTime.words(row.receivedAtMs)).phoneText(PhoneType.footnote).foregroundStyle(quiet(WhooshPalette.secondaryLabel)).fixedSize()
                }
                HStack(spacing: WhooshSpacing.s4) {
                    Text(isMatch ? SearchPhoneFound.marked(row.subject, SearchPhoneWords.subjectSpans(result, terms), tint: tint) : ResultRow.tinted(row.subject, SearchPhoneWords.subjectSpans(result, terms), tint))
                        .phoneText(PhoneType.rowSubject, emphasized: row.unread).foregroundStyle(ink(WhooshPalette.label)).lineLimit(1)
                    if row.attachmentCount > 0 && result.attachmentName == nil {
                        Image(systemName: "paperclip").font(.system(size: PhoneType.footnote.size)).foregroundStyle(quiet(WhooshPalette.tertiaryLabel)).accessibilityHidden(true)
                    }
                }
                // frames 19 and 20: ONE line of excerpt; the file's name stands as that line when the match is in the file
                if let f = result.found { foundLines(f) }
                else if let name = result.attachmentName { attachment(name) }
                else if !passage.isEmpty {
                    // the Mac's own rule for the one line of text around the first typed letters (a little before them so a narrow row still shows them, '…' where it goes
                    // on): SearchLetters.passage, read only, its own defaults; the old line stays when the passage holds none of the letters
                    let shown = SearchPhoneFound.plainLine(result, terms: SearchPhoneModel.shared.handOverTerms).map { ($0.line, $0.marks) } ?? (passage, SearchPhoneWords.spans(terms, in: passage))
                    Text(ResultRow.tinted(shown.0, shown.1, tint))
                        .phoneText(PhoneType.rowPreview).foregroundStyle(quiet(WhooshPalette.secondaryLabel)).lineLimit(1).truncationMode(.tail)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.leading, WhooshSpacing.s10).padding(.trailing, PhoneMetrics.gutter)
        .padding(.top, PhoneMetrics.rowTop).padding(.bottom, PhoneMetrics.rowBottom)
        .background { ZStack {
            PhoneGround.list
            if selected { RoundedRectangle(cornerRadius: PhoneMetrics.currentRowRadius, style: .continuous).fill(WhooshPalette.selection).padding(.horizontal, WhooshSpacing.s6) }
        } }
        .overlay(alignment: .bottom) { if !selected { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) } }
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
        .accessibilityValue(row.unread ? Words.text("Unread") : "")
    }

    /// The third line (the Mac's `ResultRow.lineThree`, at the phone's row): a paperclip and the file's name, or an arrow and the earlier mail's sender and
    /// date, then the passage (the typed letters in bold on a match, in quotes on a related mail). A text passage stands alone.
    private func foundLines(_ f: SearchFound) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            if f.source == .attachment, !f.lead.isEmpty {
                HStack(spacing: WhooshSpacing.s4) {
                    if f.source == .attachment { Image(systemName: "paperclip").font(.system(size: PhoneType.footnote.size)) }
                    if f.source == .thread { ThreadArrow().stroke(style: StrokeStyle(lineWidth: 1.8, lineCap: .round, lineJoin: .round)).frame(width: 12, height: 12) }
                    Text(f.lead).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(ink(WhooshPalette.label)).lineLimit(1).truncationMode(.middle)
                }
                .accessibilityIdentifier("iphone-search.results.found.lead")
            }
            if f.source != .attachment, !f.passage.isEmpty {
                Text(f.quoted ? AttributedString("\u{201C}" + f.passage + "\u{201D}") : SearchPhoneFound.marked(f.passage, f.marks, tint: tint))      // the engine made this passage with the Mac's rule already
                    .phoneText(PhoneType.rowPreview).foregroundStyle(quiet(WhooshPalette.secondaryLabel))
                    .lineLimit(1)
            }
        }
        .foregroundStyle(quiet(WhooshPalette.secondaryLabel))
    }

    /// The file the words matched in: its name tinted, and where in it ("in the attachment", or why only its name was read).
    private func attachment(_ name: String) -> some View {
        HStack(spacing: WhooshSpacing.s4) {
            Image(systemName: "paperclip").font(.system(size: PhoneType.footnote.size))
            Text(ResultRow.tinted(name, result.attachmentMarks, tint)).phoneText(PhoneType.subhead).lineLimit(1).truncationMode(.middle)
            if let says = result.attachmentSays {
                Text(says).phoneText(PhoneType.footnote).foregroundStyle(quiet(WhooshPalette.tertiaryLabel)).lineLimit(1).fixedSize()
            }
        }
        .foregroundStyle(quiet(WhooshPalette.secondaryLabel))
    }
}

/// A press tints the row on the input frame, no delay: the row holds no buttons, so the whole row is the one target.
struct SearchRowPressStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.background(configuration.isPressed ? AnyShapeStyle(WhooshPalette.hover) : AnyShapeStyle(Color.clear))
            .onChange(of: configuration.isPressed) { was, now in if was && !now { PhoneTouchRecord.acted() } }
    }
}
