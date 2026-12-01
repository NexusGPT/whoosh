import SwiftUI

/// The title with what belongs to it on ONE baseline (`.ttl`: "All inboxes  23 unread", "Accounts  3 of 30 shown"). `line` is optional: its
/// words and its own ax id, for the socket's measures.
/// THE STACKED FORM (the lead, 20 Nov, the inbox's last step when its emblems give way): when the title and its line do not fit one line,
/// the line drops to its own small line under the title's baseline, whole: never cut, never over anything. In the opened Duo's list pane
/// (`phonePane == "list"`) the block is the pane's 46 (`.dpl .ttl{height:46px}`), else the phone's 52.
/// `reserve`: a trailing width the one-line form keeps free (the inbox's "+N" beside the title on the closed Duo): the line stacks whenever
/// the title, its line AND that width do not fit, so "+N" never goes while the line can still move (the lead's order of giving way, 20 Nov).
struct PhoneTitleLine: View, Equatable {
    /// UNIT I2.2: what the title compares on, as plain values a nonisolated `==` reads (InboxRowView's form): the title, the line's words and id as
    /// two Strings (a tuple is not comparable), the reserve (0 unless a caller gives one: the init's default).
    nonisolated let title: String
    nonisolated let lineWords: String?
    nonisolated let lineId: String?
    nonisolated let reserve: CGFloat
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneFrame) private var frame
    @Environment(\.phonePageSurface) private var surface
    @State private var instance = PhoneFrameState.keyInstance()   // this head's own entry in `head_*` (per drawing)

    init(title: String, line: (words: String, id: String)? = nil, reserve: CGFloat = 0) { self.title = title; lineWords = line?.words; lineId = line?.id; self.reserve = reserve }

    /// I2.2: equal when it would draw the same words in the same room; its environment (pane, frame, page surface) still runs it when it changes.
    nonisolated static func == (a: PhoneTitleLine, b: PhoneTitleLine) -> Bool { a.title == b.title && a.lineWords == b.lineWords && a.lineId == b.lineId && a.reserve == b.reserve }

    private var line: (words: String, id: String)? { lineWords.flatMap { w in lineId.map { (w, $0) } } }

    /// The head's numbers for where it is drawn (PhoneHead): the phone's `.ttl`, the opened Duo's list pane, the closed Duo's `.dhead`.
    private var head: PhoneHead { PhoneHead.of(frame, pane: pane) }

    var body: some View {
        let _ = PhoneBodies.ran(.title)   // unit S9.5: this body's runs in the turn
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s10) { titleText; lineText }.padding(.trailing, reserve)
            VStack(alignment: .leading, spacing: 0) { titleText; lineText }
        }
        // the phone's `.ttl{height:52px;padding:2px 18px 0}`; the closed Duo's `.dhead{padding:22px 14px 4px 18px;min-height:62px}`, its top 44 (E1.1)
        .padding(head.insets)
        .frame(maxWidth: .infinity, minHeight: head.least, alignment: .topLeading)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(block: $0, size: head.title.size, instance: instance) }
        .onAppear { PhoneFrameState.shared.headAppeared(instance, surface: surface) }
        .onDisappear { PhoneFrameState.shared.headGone(instance) }
    }

    private var titleText: some View {
        Text(title).phoneText(head.title).foregroundStyle(WhooshPalette.label).lineLimit(1).accessibilityAddTraits(.isHeader)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(title: $0, instance: instance) }
    }

    /// The line at its own width (`fixedSize`): it is never cut, so a line that does not fit beside the title takes the stacked form.
    @ViewBuilder private var lineText: some View {
        if let line {
            Text(line.words).phoneText(head.small).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).fixedSize()
                .whooshAx(line.id)
        }
    }
}

/// THE HEAD'S NUMBERS by where it is drawn (lead, 21 Nov: the closed Duo's heads stood 20 off the board on the device). The phone: `.ttl` (the
/// large title 34, 2 above, 18 at the sides, a 52 block). The opened Duo's list pane: `.dpl .ttl{height:46px}`, `.dpl .ttl h3{font-size:30px}`.
/// The closed Duo's column mode: duo.css `.dhead{padding:22px 14px 4px 18px;min-height:62px}`, `.dhead h3{font:700 30px/1.15;letter-spacing:
/// -.022em}`, `.dhead small{font-size:14px}`. One place: every page drawing PhoneTitleLine follows.
struct PhoneHead {
    let title: TextStyleToken
    let small: TextStyleToken
    let insets: EdgeInsets
    let least: CGFloat

    static func of(_ frame: PhoneFrameContext, pane: String?) -> PhoneHead {
        if frame.columnEdge != nil && frame.columnPlace == .own { return closedDuo }   // the frame's own "column" mode (PhoneFrameFeature)
        if pane == "list" { return PhoneHead(title: PhoneType.duoTitle, small: PhoneType.subhead, insets: phone.insets, least: PhoneMetrics.paneTitleBlock) }
        return phone
    }

    static let phone = PhoneHead(title: PhoneType.largeTitle, small: PhoneType.subhead,
                                 insets: EdgeInsets(top: PhoneMetrics.titleBlockTop, leading: PhoneMetrics.titleSide, bottom: 0, trailing: PhoneMetrics.titleSide),
                                 least: PhoneMetrics.titleBlock)
    static let closedDuo = PhoneHead(title: PhoneType.duoTitle, small: PhoneType.duoHeadSmall,
                                     insets: EdgeInsets(top: PhoneMetrics.duoHeadTop, leading: PhoneMetrics.duoHeadLead, bottom: PhoneMetrics.duoHeadBottom,
                                                        trailing: PhoneMetrics.duoHeadTrail),
                                     least: PhoneMetrics.duoHeadLeast)

    /// UNIT E1.1 and E1.5 (the lead, 27 Nov): the air the frame gives a page's first line now. The Duo's (DUO_TOP_AIR_PT) in the frame's own
    /// column mode, the closed Duo and each pane of the opened Duo, where the system gives no safe area at the top; 0 elsewhere (the plain
    /// phone keeps its status area and its own head, PhoneHead.phone). Served on `iphone-frame.state` as `top_air`.
    static func topAir(_ frame: PhoneFrameContext) -> CGFloat { frame.columnEdge != nil && frame.columnPlace == .own ? PhoneMetrics.duoTopAir : 0 }

    /// What that air adds over the drawing's own 22 (DUO_HEAD_PAD_TOP_PT), 0 off the Duo's column mode: a page whose OWN keys row stands above
    /// its title (the opened Duo's list pane with a mail open, InboxPhoneScreen `titleTop`) takes it back, so its title keeps its place under
    /// the keys (E1.2: there the first ink is the keys row, which keeps its 12).
    static func airAdded(_ frame: PhoneFrameContext) -> CGFloat { topAir(frame) > 0 ? topAir(frame) - CGFloat(WhooshConstants.DUO_HEAD_PAD_TOP_PT) : 0 }

    /// RULING E2.7 (the lead, 28 Nov; s433 e09, s434 e09: Settings' Done centred at 22, its ink from about 15): on the Duo a top line (PhoneTopLine)
    /// is drawn this much lower, so its word's line box starts at DUO_TOP_KEY_INK_PT 22 (the 44 line centres a 21 word at 11.5: 10.5 more);
    /// an offset, so nothing under it moves (the title's 44 stays). 0 off the Duo's column mode (the plain phone keeps its place).
    static func topKeyDrop(_ frame: PhoneFrameContext) -> CGFloat {
        topAir(frame) > 0 ? max(0, CGFloat(WhooshConstants.DUO_TOP_KEY_INK_PT) - (PhoneMetrics.topLine - PhoneType.callout.lineHeight) / 2) : 0
    }
}

/// duo.css `.dhead`'s numbers, beside the frame's metrics (ledger rows asked: DUO_HEAD_TITLE_PT 30, DUO_HEAD_MIN_PT 62, DUO_HEAD_PAD_TOP_PT 22,
/// DUO_HEAD_PAD_LEAD_PT 18, DUO_HEAD_PAD_TRAIL_PT 14, DUO_HEAD_PAD_BOTTOM_PT 4, DUO_HEAD_SMALL_PT 14).
/// UNIT E1.1 (the owner on his Duo, 27 Nov): the head's top is the Duo's top air (44, the ledger's DUO_TOP_AIR_PT),
/// in place of the drawing's 22; its least height follows (the drawing's 62 less its 22: the 40 under the air). The ONE place of the Duo's top:
/// a page that sets its own top reads `duoTopAir` in its line (the open mail, ThreadPhoneMetrics.subjectTopInColumn).
extension PhoneMetrics {
    static let duoTopAir = CGFloat(WhooshConstants.DUO_TOP_AIR_PT)
    static let duoHeadTop: CGFloat = duoTopAir
    static let duoHeadLead: CGFloat = 18
    static let duoHeadTrail: CGFloat = 14
    static let duoHeadBottom: CGFloat = 4
    static let duoHeadLeast: CGFloat = duoTopAir + 40
}

