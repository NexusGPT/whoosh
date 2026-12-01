import SwiftUI

/// The open mail's row, lit in the selection blue where a mail stands open BESIDE the list: the opened Duo's two panes (O1, the mail in the
/// overlay) and the Duo turned upright (O4 `#O4 .dp`: the mail on the stack's top above the list half, DuoUprightView). On the phone and the
/// closed Duo the mail covers the list, so no row is lit. One rule, read by the row (InboxPhoneScreen) and by the socket (`current`).
/// Red first on the real Duo upright (build 532d06a08): the rule held for two panes only, no row lit under the open mail.
@MainActor
enum InboxPhoneOpenRow {
    static func isCurrent(_ r: InboxRow, frame: PhoneFrameContext, in m: AppModel) -> Bool { isCurrent(r, beside: beside(frame), in: m) }

    /// Unit S13.1: the ONE frame fact a row draws from: a mail can stand open beside the list (two panes, the upright split).
    nonisolated static func beside(_ frame: PhoneFrameContext) -> Bool {
        frame.arrangement == PhoneArrangementRule.twoPanes || frame.arrangement == PhoneArrangementRule.uprightSplit
    }

    /// Unit S13.1: the rule, from that one fact (the line's own form: a hinge that keeps `beside` changes nothing of the line).
    static func isCurrent(_ r: InboxRow, beside: Bool, in m: AppModel) -> Bool {
        if let asked = InboxPhoneOpenAsk.shared.pending { return beside && asked == r.messageId }   // unit S8.1: the line being opened answers first
        return beside && mailOpen(m) && ThreadPhoneState.shared.target(m) == r.messageId
    }

    /// A mail is open: the overlay word the router sets on every open (openThread), or the stack's top is the mail (the upright one-stack form).
    private static func mailOpen(_ m: AppModel) -> Bool {
        if m.overlay == ThreadPhoneState.overlayId { return true }
        if case .thread? = PhoneRouter.shared.nav.top { return true }
        return false
    }
}

extension PhoneFrameContext {
    /// Unit S13.1: the frame's one fact the inbox's lines read (InboxPhoneOpenRow.beside), named on the context so the inbox's body
    /// names no row rule.
    var mailBeside: Bool { InboxPhoneOpenRow.beside(self) }
}
