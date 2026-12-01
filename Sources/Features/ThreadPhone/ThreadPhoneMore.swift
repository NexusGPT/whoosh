import SwiftUI

/// The sheet over the open mail, one at a time (screens 28 to 32): a separate presentation, never a stack (docs/IPHONE-CONTRACT.md section 0).
struct ThreadSheetHost: View {
    let sheet: ThreadSheet
    private let state = ThreadPhoneState.shared

    var body: some View {
        Group {
            switch sheet {
            case .more: ThreadMoreSheet(state: state)
            case .label: ThreadLabelSheet(state: state)
            case .snooze: ThreadSnoozeSheet(state: state)
            case .why: ThreadWhySheet(state: state)
            case .note: ThreadNoteSheet(state: state)
            case .block: ThreadBlockSheet(state: state)
            }
        }
        .presentationDragIndicator(.visible)
        // The sheet's ground is the Mac's sheet panel (WhooshPalette.panel, "v2 --panel sheets"): the board's `--sheetbg`, #F6F6F8 from the
        // Mac's values (iphone-screens-s1 index.html:335). It was the list's white.
        .presentationBackground(WhooshPalette.panel)
        .coordinateSpace(name: ThreadSheetTitles.space)
    }
}

/// Screen 28, More, in the drawing's order and `.sr` rows (Snooze, Label with the mail's label, Pin, Mark unread, Forward, Reply all, Note,
/// Why here?, Original colours, New message, Junk, Block sender) (glyph, word, the value at the right).
/// Every row does what it says; a row that leads to a sheet swaps the sheet in place. Each glyph is frame 28's (`sr("eye", "Mark unread")`,
/// `sr("reply", "Reply all")`, `sr("note")`, `sr("spark")` outlined, `sr("doc")`), the nearest system symbol, or the drawn path where none exists.
struct ThreadMoreSheet: View {
    let state: ThreadPhoneState
    private let m = AppModel.shared
    /// The rows' own height, measured: the sheet asks for it, so all twelve lines show as frame 28 draws them (g2.mjs:31).
    @State private var rowsHeight: CGFloat = 0

    var body: some View {
        let row = state.row(m)
        let c = state.thread(m).flatMap { ThreadBodyWay.content($0, m) }
        ScrollView { VStack(alignment: .leading, spacing: 0) {
            ThreadSheetRow(symbol: "clock", word: ThreadPhoneWords.snooze, id: "snooze") { state.sheet = .snooze }
            ThreadSheetRow(symbol: "tag", word: ThreadPhoneWords.label, value: row?.labelNames.first, id: "label") { state.sheet = .label }
            ThreadSheetRow(symbol: "pin", word: row?.pinned == true ? ThreadPhoneWords.unpin : ThreadPhoneWords.pin, id: "pin") { act { state.togglePin(m) } }
            ThreadSheetRow(symbol: "eye", word: ThreadPhoneWords.markUnread, id: "unread") { act { state.markUnread(m) } }
            ThreadSheetRow(symbol: "arrowshape.turn.up.right", word: ThreadPhoneWords.forward, id: "forward") { _ = state.forward(m) }
            ThreadSheetRow(symbol: "arrowshape.turn.up.left", word: ThreadPhoneWords.replyAll, id: "replyall") { _ = state.replyAll(m) }
            ThreadSheetRow(symbol: "note", word: ThreadPhoneWords.note, id: "note") { state.openNote(m) }
            ThreadSheetRow(symbol: PhoneSigns.spark, word: ThreadPhoneWords.whyHere, id: "why") { state.sheet = .why }
            if let c, ThreadBodyWay.canFlip(c) {
                ThreadSheetRow(symbol: "doc", word: Self.colourWord(c), id: "full") { _ = state.toggleColours(m) }
            }
            ThreadSheetRow(symbol: "square.and.pencil", word: ThreadPhoneWords.newMessage, id: "new") { _ = state.newMessage(m) }
            ThreadSheetRow(symbol: "exclamationmark.octagon", word: ThreadPhoneWords.junk, id: "junk", tint: true) { _ = state.junk(m) }
            ThreadSheetRow(symbol: "nosign", word: ThreadPhoneWords.blockSender, id: "block", tint: true) { _ = state.askBlock(m) }
        }.onGeometryChange(for: CGFloat.self) { $0.size.height } action: { rowsHeight = $0 } }
        // Fourth phone run: at the medium height "New message" was cut and Junk and Block sender were out of sight. The sheet is as tall
        // as its rows (the drawn rule); a screen too short for them gives the large height, and the rows scroll (int19).
        .scrollIndicatorsFlash(onAppear: true)
        .padding(.top, WhooshSpacing.s16)
        .presentationDetents(rowsHeight > 0 ? [.height(rowsHeight + WhooshSpacing.s16 * 2)] : [.large])
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.more.panel")
    }

    /// The colour switch in the Mac's words (MessageBodyHost.swift:9-10, the Mac's foot key "Original colours", MacFootHints.swift:25):
    /// in the app's colours it offers the mail's own, else the app's.
    static func colourWord(_ c: MessageBodyContent) -> String {
        ThreadBodyWay.colours(c) == .app ? MessageBodyWords.originalColours : MessageBodyWords.appColours
    }

    /// An act that ends at the mail: the sheet goes, the act runs.
    private func act(_ run: () -> Bool) { state.sheet = nil; _ = run() }
}

/// `.sr`: one row of a sheet: the glyph (23 pt), the word (17 pt), the value at the right; a hairline between rows; 44 pt and more tall.
struct ThreadSheetRow: View {
    let symbol: String
    let word: String
    var value: String? = nil
    let id: String
    var prefix = "iphone-thread.more."
    /// `.sr.red`: a row that removes or blocks, in the destructive hue (WhooshSystemHue.danger; int19: it was the warning orange).
    var tint = false
    let act: () -> Void

    var body: some View {
        Button(action: act) {
            HStack(spacing: WhooshSpacing.s14) {
                ThreadRowGlyph(symbol: symbol, size: ThreadMetrics.sheetGlyph)
                    .foregroundStyle(tint ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.secondaryLabel))
                    .frame(width: ThreadMetrics.sheetGlyph)
                Text(word).phoneText(PhoneType.body).foregroundStyle(tint ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.label))
                    .lineLimit(1).truncationMode(.middle)
                Spacer(minLength: WhooshSpacing.s8)
                if let value { Text(value).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1) }
            }
            .padding(.horizontal, ThreadMetrics.sheetSide).padding(.vertical, ThreadMetrics.sheetRowPad)
            // `.sr{padding:12px 22px;font-size:17px}` on the page's line: rows 47 apart (frame 28 measured 47.0; built 44.5, the 44 floor ruling)
            .frame(maxWidth: .infinity, minHeight: ThreadMetrics.sheetRowPitch, alignment: .leading).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        // `.sr+.sr{box-shadow:inset 0 1px 0 var(--line)}` (index.html:124): the hairline runs the sheet's whole width, not from the words
        .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
        .accessibilityIdentifier(prefix + id)
    }
}

/// `.sheet h5`: a sheet's title, 20 pt bold.
/// Where each sheet's title starts, in global points, for the socket (int12 O6: "Why here?" started at 49 pt, Labels and Note at 20 pt).
@MainActor
enum ThreadSheetTitles {
    /// Each title's x inside its sheet (the sheet host's own space), not on the screen. Merge 21 and 22 read the Why title at 29.1 against the
    /// Labels title at 22 on the screen, unchanged by 67086f107 (the title out of the inset). A screen x carries the sheet's own place, which the
    /// system sets per height (the reading, not proven: a partial-height sheet floats inset, and the Labels sheet is read with its field's
    /// keyboard up). One place for every title means the same x inside each sheet; this reads that.
    static var x: [String: CGFloat] = [:]
    static let space = "iphone-thread.sheet"
}

struct ThreadSheetTitle: View {
    let words: String
    var style: TextStyleToken = ThreadMetrics.sheetTitle
    /// One line, never wrapped (the Block title's address, tried before the wrap).
    var oneLine = false
    var body: some View {
        Text(words).whooshText(style).foregroundStyle(WhooshPalette.label).lineLimit(oneLine ? 1 : nil).fixedSize(horizontal: oneLine, vertical: false)
            .accessibilityAddTraits(.isHeader)
            // int14b: an `onGeometryChange` on a value that never changes (a title's x) reported nothing (-1 in the run): the x is read when the
            // title appears and again whenever it moves.
            .background(GeometryReader { g in
                Color.clear.onAppear { ThreadSheetTitles.x[words] = g.frame(in: .named(ThreadSheetTitles.space)).minX }
                    .onChange(of: g.frame(in: .named(ThreadSheetTitles.space)).minX) { _, x in ThreadSheetTitles.x[words] = x }
            })
            .padding(.horizontal, ThreadMetrics.sheetSide).padding(.top, WhooshSpacing.s16).padding(.bottom, WhooshSpacing.s8)
    }
}
