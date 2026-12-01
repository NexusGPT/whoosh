import SwiftUI

/// The opened Duo turned upright (screen O4) in the ONE-STACK form (21 Nov, the lead's decision; PhoneSideStack): the root's one stack is the
/// upper half (the open mail's page, with the open mail's keys in a top row above it), and this part gives the LIST HALF as the side pane at the
/// bottom edge. While the stack's top is neither the inbox nor its mail (Mailboxes, Settings, Labels) the side pane is hidden (size 0) and the
/// stack takes the whole space, as on the phone. The part opens no NavigationStack and holds no stack of its own.
@MainActor
enum DuoUprightSide {
    /// The frame's one rule (PhoneArrangementRule.panesDrawFeet): split, and the list half draws its own foot, while the top is the inbox or its mail.
    static var splitShown: Bool { PhoneArrangementRule.panesDrawFeet(PhoneArrangementRule.uprightSplit, top: PhoneRouter.shared.nav.top) }

    /// THE MAIL HALF EMPTY (the lead's R1 and R3, 24 Nov; the owner's picture "half open": with no account the mail half drew the inbox a second
    /// time, its tabs and "No account yet" one above the other): the split drawn, the inbox the stack's top with nothing over it, no search, and
    /// the list holding no row. The mail half then shows the reader's empty state (DuoPanesEmptyReader, upright), as the two panes' right half.
    /// R1b (24 Nov): whether the list holds lines or not; with lines the split's M1 (keepAMailOpen, on the rows' count) opens one at once.
    static func readerEmpty(_ m: AppModel) -> Bool {
        // the arrangement this pass draws, as the two panes' rightIsEmpty (round 6: the stored context is written after the pass)
        guard DuoPanesActs.arrangementNow() == PhoneArrangementRule.uprightSplit, splitShown else { return false }
        return m.overlay == nil && DuoPanesActs.onTheInbox(m) && !SearchPhoneModel.shared.active
    }

    /// The side pane for a space: the halves laid by the cut (the stack's half `cut.mail` tall, the band or nothing between, the list in the rest),
    /// no hairline (drawing O4's final rule `.dbp{box-shadow:none}`).
    static func pane(_ space: CGSize) -> PhoneSidePane {
        let split = splitShown
        let cut = DuoUprightView.cut(height: space.height, band: DuoFoldInputs.band(for: space))   // R4: the test's band, else the hinge's middle band
        // UNIT D1b (the owner, 29 Nov; the lead's rulings of 15:3x and 16:1x): the stack (the mail, or the list on top) keeps the whole height;
        // the side pane is the bottom field and, over an open mail, its list's rise OVER it (0 down, to the cut at the fold, the space when full).
        // No empty reader: with the list on top the list takes the space
        return PhoneSidePane(edge: .bottom, size: split ? DuoUprightRise.shared.restSize(space.height, cut: cut) : 0, gap: 0, over: split ? DuoUprightRise.shared.stackRoom : nil,
                             view: AnyView(DuoUprightView()), stackId: "iphone-duo-upright.mail",
                             stackHead: split ? AnyView(DuoUprightHead()) : nil)
    }
}

/// O4 `upTop`: the open mail's keys in a top row above the stack's half (the mail leaves out its own top line here, lane/openmail 7e037fce2).
struct DuoUprightHead: View {
    var body: some View {
        // the open mail's keys only over an open mail (the lead, local43's upright pictures: the tick, the clock, the label, More and "1 of 24"
        // over the inbox's list in the mail's half, no mail open)
        if case .thread? = PhoneRouter.shared.nav.top, let keys = DuoMailKeys.upright(AppModel.shared) { DuoUprightTop(keys: keys) }
    }
}

/// The LIST HALF (the side pane): the inbox's own screen with its own foot. A tap on a list row selects the mail above it through the router's one
/// door (`openThread(row:)`), which the stack's half shows.
struct DuoUprightView: View {
    private let frames = DuoUprightFrames.shared

    /// The bottom field (unit D1b): the reply field with the list down, the search field once raised or with the list on top (DuoUprightRise).
    private var listFootSurface: String { DuoUprightRise.shared.footSurface }

    var body: some View {
        InboxPhoneScreen().modifier(DuoUprightList())   // D1b: laid at the whole height, its top at the list's edge (DuoRiseGrip.swift)
            .safeAreaInset(edge: .bottom, spacing: 0) { PhoneFramePaneFoot(surface: listFootSurface, form: .bar) }
            .animation(DuoPanesMotion.systemReducesMotion ? nil : .easeInOut(duration: Double(WhooshConstants.DUO_FIELD_FADE_MS) / 1000), value: listFootSurface)   // D1b: the field's cross-fade
            .frame(maxHeight: .infinity).clipped()
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { frames.setList($0) }
            // UNIT D1b, the lead's rule of 16:1x (THE HINGE NEVER CHANGES THE SCREEN ON TOP): no mail is opened here, not at the appearance, not
            // at a change of the top, not when the rows arrive; with the list on top the list takes the whole space, and a mail opens by a pick
            // R5 (24 Nov): the last account removed under an open mail: the mail goes, the mail half shows the reader's empty state
            .onChange(of: DuoPanesActs.mailWithNoAccount(AppModel.shared), initial: true) { _, now in if now { DuoPanesActs.dropTheMail() } }
            // R8 (24 Nov): the open mail leaves the list shown: the first line opens, or with none the empty reader stands
            .onChange(of: DuoPanesActs.mailGone(AppModel.shared)) { _, gone in if gone { DuoPanesActs.replaceAGoneMail(AppModel.shared) } }
            .onDisappear { frames.clear() }
            .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-duo-upright")
    }

    /// Where the halves stand on a height: with a fold band that cuts the height (DuoFoldInputs, the duo-fold part's input), the mail ends at the
    /// band and the list starts after it (O4: `.dtp` 44 to 455, `.dbp` from 496, the band 455.5 to 495.5); else the drawn share, no gap.
    static func cut(height h: CGFloat, band: DuoFoldBand?) -> (mail: CGFloat, gap: CGFloat) {
        if let b = band, b.along != .horizontal, b.from > 0, b.to < h { return (b.from, b.width) }
        return ((h * DuoUprightMetrics.mailShare).rounded(.down), 0)
    }
}
