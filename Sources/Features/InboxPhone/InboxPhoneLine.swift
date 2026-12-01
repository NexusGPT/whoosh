import SwiftUI

/// UNIT S11 (the lead's order of 28 Nov; the owner; build ceabe2157: a mail's open ran `swipe 35` on the opened
/// Duo, its Back `swipe 70`, the hinge `swipe 104`: each run of the list's builder made every visible line's SwipeRow again from a stored
/// closure and an eager content, nothing SwiftUI could compare). A LINE OF THE LIST IS A VALUE: the row, its index, its account's mark,
/// select mode and its tick, the swipes' settings, the pane and the frame, all compared; drawn `.equatable()` in the list's ForEach, so it
/// runs only when one of them changes. Each act is resolved here from the row and the index: no closure crosses the list's builder. The open
/// mail's mark stays in InboxPhoneCurrentRow (unit S6.2), the swipes' peek and the snooze's sheet in SwipeRow: their own reads run them.
struct InboxPhoneLine: View, Equatable {
    let r: InboxRow
    let i: Int
    let a: PhoneAccount
    let selecting: Bool
    let selected: Bool
    let swipes: SwipeSettings
    let pane: String?
    let beside: Bool   // unit S13.1: the one frame fact the line draws from (was the whole PhoneFrameContext)
    private var m: AppModel { .shared }
    private var state: InboxPhoneState { .shared }

    var body: some View {
        let _ = PhoneBodies.ran(.inboxline)   // unit S13.2: this line's runs in the turn
        let rid = InboxPhoneActs.rowId(i)
        SwipeRow(id: rid, acts: swipes, unread: r.unread, mail: r.messageId,
                 onCommit: { _, action in PhonePanes.shared.noteAct(pane); SwipeCommit.run(action, row: r, index: i, in: m) }) {
            InboxPhoneCurrentRow(r: r, a: a, selecting: selecting, selected: selected, beside: beside)   // S6.2: the mark read by the row
        }
        .onTapGesture { if state.selecting { state.toggle(r.messageId) } else { InboxPhoneOpenAsk.tap(row: i, in: m) }; PhoneTouchRecord.acted() }   // S8: the line answers, the open follows
        .modifier(PhoneRigLinePress { _ = InboxPhoneActs.openPeek(row: i, in: m) })   // L1.4: the long press, unless the test copy's --rig-line-press off
        .accessibilityAction(named: Text(Words.text("Show actions"))) { _ = InboxPhoneActs.openPeek(row: i, in: m) }
        .accessibilityIdentifier(state.selecting ? rid + ".tick" : rid)
    }
}
