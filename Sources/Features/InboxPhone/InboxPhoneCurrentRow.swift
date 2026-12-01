import SwiftUI

/// Unit S6.2 (the lead's order of 28 Nov; unit S5: a tap on a list line with two panes up ran BOTH inboxes' whole bodies, because each row's
/// `current:` mark was read in the inbox's body): one list line's mail row, its current mark read HERE (the open mail's id and the overlay
/// word, InboxPhoneOpenRow.isCurrent: two panes and upright, O1, O4), so a new open mail runs these small bodies and leaves the inbox's body as
/// it was. The row drawn is the same unchanged PhoneRow.
struct InboxPhoneCurrentRow: View {
    let r: InboxRow
    let a: PhoneAccount
    let selecting: Bool
    let selected: Bool
    let beside: Bool   // unit S13.1: the one frame fact the mark reads
    private let m = AppModel.shared

    var body: some View {
        let lit = DuoPanesLineOpen.publishes(r, beside: beside, current: InboxPhoneOpenRow.isCurrent(r, beside: beside, in: m))   // M1
        PhoneRow(row: r, account: a, selecting: selecting, selected: selected, current: InboxPhoneOpenRow.isCurrent(r, beside: beside, in: m))
            .anchorPreference(key: DuoLineAnchor.self, value: .bounds) { lit ? $0 : nil }   // M1: the line's drawn box, only while it opens or Back asks it
    }
}
