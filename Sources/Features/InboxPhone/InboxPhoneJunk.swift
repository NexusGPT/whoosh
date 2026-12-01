import Foundation

/// Junk and Block sender from the long-press menu, and Label over a selection (round 2). Each runs one engine command that exists
/// (contracts.swift Command: `markSpam`, `blockSender`, `label(messageIds:labelName:createIfMissing:)`); the words are the open mail part's
/// (ThreadPhoneWords): one name per thing.
extension InboxPhoneState {
    /// Junk: the mail leaves the list and the capsule says so; its Undo moves the mail back (`markNotSpam`). A refusal keeps the row.
    @discardableResult
    public func junk(row index: Int, in m: AppModel) -> Bool {
        let visible = rows(m)
        guard visible.indices.contains(index) else { return false }
        let row = visible[index]
        peek = nil
        guard m.perform(.markSpam(messageIds: [row.messageId])) else {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", ThreadPhoneWords.junk)
            return true
        }
        m.refresh()
        failure = nil
        undo = UndoNote(verb: Words.text("Moved to Junk"), sender: row.senderName, at: Date(), junk: [row.messageId])
        return true
    }

    /// Why here? (frame 11): the open mail part's own sheet (screen 31, ThreadPhoneState.sheet `.why`) over the mail its row's door opens.
    @discardableResult
    public func whyHere(row index: Int) -> Bool {
        peek = nil
        guard PhoneRouter.shared.openThread(row: index) else { return false }
        ThreadPhoneState.shared.sheet = .why
        return true
    }

    /// Block sender, step 1: the confirm that names the address. Nothing is written here.
    @discardableResult
    public func askBlock(row index: Int, in m: AppModel) -> Bool {
        let visible = rows(m)
        guard visible.indices.contains(index), !visible[index].senderAddress.isEmpty else { return false }
        peek = nil
        blockAsk = visible[index].messageId
        return true
    }

    /// The address the confirm names, nil while it is down.
    public func blockAddress(_ m: AppModel) -> String? {
        guard let id = blockAsk else { return nil }
        return rows(m).first { $0.messageId == id }?.senderAddress ?? m.rows.first { $0.messageId == id }?.senderAddress
    }

    /// Block sender, step 2 (the confirm's Block): the engine's `blockSender`; new mail from the address goes to Junk on arrival.
    @discardableResult
    public func block(_ m: AppModel) -> Bool {
        guard let address = blockAddress(m) else { return false }
        blockAsk = nil
        if m.perform(.blockSender(address: address)) {
            failure = nil
        } else {
            failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.blockSender)
        }
        return true
    }

    /// Label on the selection bar: the picked label on every ticked mail, one command. Leaves select mode; a refusal keeps the ticks.
    @discardableResult
    public func labelSelection(_ name: String, in m: AppModel) -> Bool {
        let ids = ticked(m).map(\.messageId)
        guard selecting, labelSheet, !ids.isEmpty else { return false }
        labelSheet = false
        guard m.perform(.label(messageIds: ids, labelName: name, createIfMissing: false)) else {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", ThreadPhoneWords.label)
            return true
        }
        failure = nil
        stopSelecting()
        m.refresh()
        return true
    }
}
