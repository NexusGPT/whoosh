import Foundation

/// What a committed swipe does on an inbox row: the one place the four swipes, their doors and their accessibility actions meet the inbox.
/// Done, Pin and Read run through the inbox's own act (same command, same undo capsule). Snooze opens its sheet and the row stays until a
/// time is picked. Label opens the label picker over the mail.
@MainActor
enum SwipeCommit {
    /// The act of `slot` on row `index` of the list as shown. False when there is no such row.
    @discardableResult
    static func run(_ slot: SwipeSlot, row index: Int, in m: AppModel) -> Bool {
        let state = InboxPhoneState.shared
        let rows = state.rows(m)
        guard rows.indices.contains(index) else { return false }
        SwipePeek.shared.committed()
        return run(state.swipes.action(slot), row: rows[index], index: index, in: m)
    }

    @discardableResult
    static func run(_ action: SwipeAction, row r: InboxRow, index: Int, in m: AppModel) -> Bool {
        switch action {
        case .snooze:
            SnoozeRequest.shared.open(r.messageId)
            return true
        case .label:
            m.focus(messageId: r.messageId)
            m.overlay = "iphone-label-picker"
            return true
        case .archive, .pin, .read:
            return InboxPhoneState.shared.act(action, row: r, in: m)
        }
    }
}
