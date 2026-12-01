import SwiftUI

/// The filter menu (drawing 13, kit.css `.pop{right:12px;top:104px;width:236px}`): its top on the title's top, 12 from the right edge.
struct InboxPhoneFilterMenu: View {
    let state: InboxPhoneState
    let m: AppModel

    var body: some View {
        if state.filterMenu && !state.selecting {
            InboxMenuCard(items: InboxPhoneActs.filterMenu(in: m), width: InboxMenuWidth.filter, ax: "iphone-inbox.filter.menu")
                .padding(.trailing, InboxDrawn.popRight).padding(.top, PhoneMetrics.titleTop)
                .transition(.opacity)
                .onAppear { InboxOverlaysDrawn.menus += 1 }.onDisappear { InboxOverlaysDrawn.menus -= 1 }   // unit LV1: drawn once, served by the panes' row
        }
    }
}

/// Unit LV1 (the lead's grant, in the form of `label_sheet_drawn`): the filter menus and block confirms on screen now, each drawn copy adds one.
@MainActor
enum InboxOverlaysDrawn {
    static var menus = 0
    static var confirms = 0
}

/// Under the selection bar only (select mode, where the frame draws no foot): the page's own ground, OPAQUE, from the bar's top down to the
/// phone's bottom edge, as the frame's foot ground (ea5e270f6). Drawing 12 draws `.fade` there (g1.mjs:11); the owner's rule of 8 Nov (no faded
/// text) and the lead's decision win. Its height runs to the phone's edge (the screen's bottom plus the safe area under it): sized to the screen
/// alone, the safe area pushed it down and the bar's upper part showed the list through (the 16:02 picture, 007). Not drawn before the bar has
/// a place.
struct InboxPhoneSelectGround: View {
    let barTop: CGFloat
    let phoneFoot: CGFloat
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        if barTop > 0, barTop < phoneFoot {
            PhoneGround.list(scheme)
                .frame(height: phoneFoot - barTop).frame(maxHeight: .infinity, alignment: .bottom)
                .ignoresSafeArea(.container, edges: .bottom).allowsHitTesting(false)
        }
    }
}

/// kit.css `justify-content:space-around` with a side padding: each key at its own width, the free room shared equally around every key
/// (half a share at each end). Equal cells put the first key 15 points left of the drawn one (the 16:02 picture, 007).
struct InboxSpaceAround: Layout {
    let inset: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let sizes = subviews.map { $0.sizeThatFits(.unspecified) }
        return CGSize(width: proposal.width ?? sizes.reduce(2 * inset) { $0 + $1.width }, height: proposal.height ?? (sizes.map(\.height).max() ?? 0))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let sizes = subviews.map { $0.sizeThatFits(.unspecified) }
        let free = max(bounds.width - 2 * inset - sizes.reduce(0) { $0 + $1.width }, 0)
        let share = sizes.isEmpty ? 0 : free / CGFloat(sizes.count)
        var x = bounds.minX + inset + share / 2
        for (view, size) in zip(subviews, sizes) {
            view.place(at: CGPoint(x: x, y: bounds.midY), anchor: .leading, proposal: ProposedViewSize(size))
            x += size.width + share
        }
    }
}

/// The closed Duo's title line, while the column holds the inbox's keys (d.mjs C1 `dhead("All inboxes", "23 unread", accs)`; duo.css
/// `.dhead .dr{margin-left:auto;align-self:center}`): the title and its count keep their place (the frame's PhoneTitleLine draws them); the
/// emblems with "+N" end the line. Nothing is ever drawn over the words (the owner's closed Duo in French, 22:3x: the emblems over "31 non
/// lus"): measured in every language, not a size per language. The line is laid again here with the title and the count hidden, the same
/// fonts, gaps and sides as PhoneTitleLine, and the first arrangement that fits is kept: three emblems, two, one, "+N" alone; when the title
/// and its count do not share a line at all, the frame drops the count to its own line and the emblems stand beside the title alone.
/// The title block's measure (`iphone-inbox.head`, asked by the lead on 21 Nov for the mailboxes part's top comparison): the frame's
/// PhoneTitleLine is the header's first line, so its top is the header's top; the box is the block's height (`.ttl` 52, the opened Duo's list
/// pane 46). It draws nothing and takes no touch.
struct InboxPhoneHeadBox: View {
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneFrame) private var frame

    var body: some View {
        // the frame's own head numbers where it is drawn (PhoneHead.of: `.ttl` 52, the list pane 46, the closed Duo's `.dhead` 62)
        Color.clear.frame(maxWidth: .infinity).frame(height: PhoneHead.of(frame, pane: pane).least)
            .allowsHitTesting(false).accessibilityHidden(true).whooshAx("iphone-inbox.head")
    }
}

struct InboxPhoneHeadLine: View {
    let title: String
    let line: String
    let accounts: [PhoneAccount]
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneFrame) private var frame
    /// The frame's head numbers where it is drawn (PhoneHead.of: on the closed Duo `.dhead`, 30 bold, 22 above, 18 and 14 at the sides): the
    /// copy is laid as the frame lays its title line, so the emblems stand on the title's own line (local38 Duo: 15.5 above it with the phone's).
    private var head: PhoneHead { PhoneHead.of(frame, pane: pane) }

    // The widths, measured on hidden copies in the drawn fonts (the line's box, the title, the count, each emblem form); they follow every
    // change of language. Red first on the local18 Duo in French: a fit chosen by ViewThatFits laid two emblems over "31 non lus".
    @State private var titleW: CGFloat = 0
    @State private var lineW: CGFloat = 0
    @State private var forms: [Int: CGFloat] = [:]

    var body: some View {
        // The line's own width: the page the frame laid the app in (PhoneFrameContext.space, 382 on the closed Duo), less the head's sides: the
        // very width the frame's PhoneTitleLine lays the title and count in. Read from the frame's context at render, nothing kept (rule 9).
        // Red on f45d6dcfd: a GeometryReader's width less its safe insets left no room on the closed Duo, and the marks were gone.
        if !accounts.isEmpty { laid(box: frame.space.width - head.insets.leading - head.insets.trailing) }
    }

    @ViewBuilder private func laid(box: CGFloat) -> some View {
            let k = InboxHeadFit.shown(box: box, title: titleW, line: line.isEmpty ? 0 : lineW, forms: forms)
            HStack(alignment: .center, spacing: 0) {
                Text(title).phoneText(head.title).lineLimit(1).fixedSize().hidden()   // the title's line: the emblems centred on it
                Spacer(minLength: 0)
                if let k { InboxPhoneTop.emblems(accounts, shown: k, tall: false).fixedSize().whooshAx("iphone-inbox.head.marks") }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .background { measures }
            .padding(.top, head.insets.top).padding(.leading, head.insets.leading).padding(.trailing, head.insets.trailing)
            // THE GUARANTEE: the frame's title line keeps the drawn group's width free (PhoneTitleLine `reserve`), so on the frame's own width
            // the count stands clear of the emblems drawn, or drops under the title; never under them, whatever this copy measured
            .preference(key: InboxHeadReserve.self, value: k.flatMap { forms[$0] } ?? forms[1] ?? 0)
    }

    private var measures: some View {
        ZStack {
            Text(title).phoneText(head.title).lineLimit(1).fixedSize()
                .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { titleW = $0 }
            Text(line).phoneText(head.small).lineLimit(1).fixedSize()
                .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { lineW = $0 }
            ForEach(0...InboxPhoneTop.shownMarks, id: \.self) { k in
                InboxPhoneTop.emblems(accounts, shown: k, ax: false).fixedSize()
                    .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { forms[k] = $0 }
            }
        }
        .hidden().accessibilityHidden(true)
    }
}

/// The width of the emblem group the closed Duo's head line draws ("+N" alone when it draws none): the screen passes it, with 8 and
/// InboxDrawn.headFitSlack, as the frame's title line `reserve`.
struct InboxHeadReserve: PreferenceKey {
    static let defaultValue: CGFloat = 0
    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) { value = max(value, nextValue()) }
}

/// The closed Duo's head line rule, by arithmetic on measured widths (drawing C1, duo.css `.dhead .dr{margin-left:auto}`; the lead, 20 and
/// 21 Nov: "fewer emblems, then the +N form"; the owner: one language at a time, every language fits, no text over anything).
/// The order: three emblems, two, one, each with "+N" for the rest, at least 8 after the count (10 between title and count, as PhoneTitleLine).
/// When not one emblem fits there, the count goes under the title (the frame's reserve is the drawn group, 8 and InboxDrawn.headFitSlack) and
/// the same order is tried beside the title alone. Nothing fits even then: no group (never over the words). "+N" alone is never drawn.
enum InboxHeadFit {
    /// `box`: the line's width inside its sides; `title`, `line`: the words' widths (`line` 0: no count); `forms[k]`: the emblems' width with
    /// k shown. Two steps: the most emblems (three, two, one, each with "+N" for the rest) that fit after the count; else the count goes under
    /// the title and the most that fit beside the title alone. nil while a width is not measured yet, or when not one emblem fits.
    static func shown(box: CGFloat, title: CGFloat, line: CGFloat, forms: [Int: CGFloat]) -> Int? {
        guard box > 0, title > 0 else { return nil }
        // the lead's ruling, 22 Nov: "+N" alone is no mark group (a number with nothing to say what it counts): at least one emblem
        let order = Array((1...InboxPhoneTop.shownMarks).reversed())
        let gap = WhooshSpacing.s8
        let besideCount = box - title - (line > 0 ? WhooshSpacing.s10 + line : 0) - gap
        if let k = order.first(where: { (forms[$0] ?? .infinity) <= besideCount }) { return k }
        let besideTitle = box - title - gap
        return order.first { (forms[$0] ?? .infinity) <= besideTitle }
    }
}
