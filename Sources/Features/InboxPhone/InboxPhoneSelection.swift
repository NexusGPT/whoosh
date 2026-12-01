import Foundation

/// Select several (screen 12): Select starts it, a row tap ticks, "Select all" ticks every row shown, Cancel leaves it.
/// The bar's acts run over the ticked mail as one command each (Mark done, Snooze) and leave select mode with the capsule (screen 15).
extension InboxPhoneState {
    public func startSelecting() {
        selected = []
        selectionMore = false
        filterMenu = false
        peek = nil
        blockAsk = nil
        labelSheet = false
        selecting = true
    }

    public func stopSelecting() {
        selecting = false
        selected = []
        selectionMore = false
        labelSheet = false
    }

    /// Select mode, the peek, the menus and the sheets end: the inbox left the stack, or the test reset (InboxPhoneRegistration).
    public func endModes() {
        stopSelecting()
        peek = nil
        filterMenu = false
        blockAsk = nil
    }

    /// `fixture reset`: every view state this part owns back to the inbox at rest. The ticked accounts are the mailboxes part's to reset.
    public func fixtureReset() {
        endModes()
        filter = nil
        filterAccount = nil
        undo = nil
        failure = nil
        searching = false
    }

    public func toggle(_ messageId: String) {
        if selected.contains(messageId) { selected.remove(messageId) } else { selected.insert(messageId) }
    }

    /// Ticks the row at `index` of the list as shown; false when there is no such row or select mode is off.
    @discardableResult
    public func tick(row index: Int, in m: AppModel) -> Bool {
        let visible = rows(m)
        guard selecting, visible.indices.contains(index) else { return false }
        toggle(visible[index].messageId)
        return true
    }

    public func selectAll(_ m: AppModel) {
        selected = Set(rows(m).map(\.messageId))
    }

    /// The ticked mail in the order the list shows it.
    public func ticked(_ m: AppModel) -> [InboxRow] {
        rows(m).filter { selected.contains($0.messageId) }
    }

    /// "Unread" on the bar: every ticked mail unread already → mark them read; else mark them unread.
    public func selectionMarksRead(_ m: AppModel) -> Bool {
        let rows = ticked(m)
        return !rows.isEmpty && rows.allSatisfy(\.unread)
    }

    /// The bar's act over every ticked row. Mark done and Snooze: one command; Read: one command; Pin: one command per mail (the core pins
    /// one message at a time); Label opens its sheet. Leaves select mode on success; a refusal names the account and keeps the ticks.
    @discardableResult
    public func actOnSelection(_ action: SwipeAction, in m: AppModel) -> Bool {
        let rows = ticked(m)
        let ids = rows.map(\.messageId)
        guard selecting, !ids.isEmpty else { return false }
        let ok: Bool
        switch action {
        case .archive: ok = m.perform(.archive(messageIds: ids))
        case .snooze: ok = m.perform(.snooze(messageIds: ids, when: .tomorrowMorning))
        case .read: ok = m.perform(.markRead(messageIds: ids, read: selectionMarksRead(m)))
        case .pin: ok = rows.allSatisfy { m.perform(.pin(messageId: $0.messageId, pinned: true)) }
        case .label: selectionMore = false; labelSheet = true; return true   // the sheet names the label; labelSelection applies it (InboxPhoneJunk.swift)
        }
        guard ok else {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", action.title)
            return true
        }
        failure = nil
        if action.removesRow { undo = UndoNote(verb: action.done, sender: Words.text("%lld mails", ids.count), at: Date()) }
        stopSelecting()
        return true
    }
}
