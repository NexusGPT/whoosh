import SwiftUI

/// THE LINE OPENS ON THE STACK (unit M2, the lead's design of 29 Nov 2026 for the owner's pick;
/// docs/MOTION.md rule 12; board docs/design/boards/iphone-motion-r1 section C, the closed Duo and the plain phone). One pane: the mail covers
/// the list. The tap's frame shows S8's lit line; the open's pass pushes the mail QUIETLY and shows it through M1's clip from the lit line's
/// box (DuoLineOpenPage, on every route), the list under it unmoved and undimmed; the foot's and the column's keys cross-fade in
/// LINE_OPEN_KEYS_MS from the clip's delay. Back by a key: a quiet pop, M1's ONE cover over the inbox page closes into the line's box (or the
/// page's top or bottom edge). Back by the finger: the system's own slide, untouched (never quiet while PhoneStackPace.fingerPop stands; no
/// act for the system's write). An open with no pending line: a quiet push and the content's opacity alone. Plain statics, read by views
/// that run anyway; set at an act's start, cleared at its settle (M1's one completion, token-checked).
@MainActor
enum DuoLineOpenStack {
    /// One pane holds the stack (the plain phone, the closed Duo): no list pane stands beside it.
    static var onePane: Bool {
        let a = DuoPanesActs.arrangementNow()
        return a != PhoneArrangementRule.twoPanes && a != PhoneArrangementRule.uprightSplit
    }
    /// Figure 3: the keys' change while the stack's open runs, LINE_OPEN_KEYS_MS from the clip's delay; nil otherwise (the push's time).
    static var keysFade: Animation?
    /// Figure 2: the covered list takes no dim while the act runs.
    static var undimmed = false
    /// Figure 6: the wash under the mail for a line's open only; an open with no pending line shows the content's opacity alone.
    /// The mail Back closes into: read by the router's settle before the leave clears it.
    static var closingId = ""

    /// PhoneStackPace.quietPush on one pane: a thread pushed (over the inbox, the search's results, or from a notice) or popped back one
    /// level; never the finger's own pop.
    static func quiet(old: [PhoneRoute], new: [PhoneRoute]) -> Bool {
        guard onePane, !PhoneStackPace.shared.fingerPop else { return false }
        let pushed = new.count > old.count && new.last?.isThread == true && Array(new.prefix(old.count)) == old
        let popped = old.count == new.count + 1 && old.last?.isThread == true && Array(old.dropLast()) == new
        return pushed || popped
    }

    /// The router's settle (PhoneRouter.swift), before its leaves: for the router's own write only. A quiet push with no line's open running
    /// fades the mail in (figure 6); a quiet pop by a key closes it into its line (figure 4).
    static func moved(_ before: PhoneNav, _ after: PhoneNav, by action: PhoneNavAction) {
        if case .pathChanged = action { return }   // the system's write after the finger's pop: its own slide, untouched (figure 5)
        guard quiet(old: before.path, new: after.path) else { return }
        let s = DuoPanesLineOpen.shared, rm = DuoPanesMotion.systemReducesMotion
        if after.path.count > before.path.count {
            s.plainOpen()   // no pending line (figure 6); a line's own open began in InboxPhoneOpenAsk and stands (plainOpen's act guard)
        } else {
            closingId = ThreadPhoneState.shared.target(AppModel.shared) ?? ""
            s.close(reduceMotion: rm)
        }
    }

    /// The stack's act began (DuoPanesLineOpen.opens) and ended (its settle).
    static func began(reduceMotion: Bool) {
        undimmed = true
        keysFade = reduceMotion ? nil : .easeInOut(duration: Double(WhooshConstants.LINE_OPEN_KEYS_MS) / 1000).delay(DuoPanesLineOpen.clipDelay)
    }
    static func ended() { keysFade = nil; undimmed = false; closingId = "" }
}
