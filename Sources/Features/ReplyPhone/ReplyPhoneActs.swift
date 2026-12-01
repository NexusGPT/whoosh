import Foundation

/// What the AI controls and the cards do. Each acts on the Mac's quick reply (QuickReplyModel) and runs on the input frame; nothing waits.
extension ReplyPhoneState {
    // MARK: the AI draft

    /// Write a draft, or Write again when an AI draft is shown. With the Settings option "give an instruction first" on, the first press opens
    /// the instruction field and the next one (the field's own Write) sends; Write again never asks.
    @discardableResult
    func writeDraft(_ m: AppModel) -> Bool {
        let again = q.ai.draft != nil
        guard q.aiKey(m) else { return false }
        if again, q.ai.phase == .asking { return q.aiKey(m) }
        return true
    }

    /// The instruction field's Write (Return in it): the command goes out with the words typed.
    @discardableResult
    func writeFromInstruction(_ m: AppModel) -> Bool {
        guard q.ai.phase == .asking else { return false }
        return q.aiKey(m)
    }

    @discardableResult
    func requestChange(_ m: AppModel) -> Bool { q.aiRequestChange(m) }

    @discardableResult
    func discardAI(_ m: AppModel) -> Bool { q.aiDiscard(m) }

    // MARK: the paperclip (drawing C3 and the reply frames: g2.mjs:17 `rcrow`)

    /// The paperclip: the Mac's own file route for a reply (QuickReplyHeaderActions.swift:116-134: the reply holds no files, it pops out into the full composer, its words,
    /// recipients and From travelling), then the composer's own attach door (ComposerPhoneIds.attach: the Add sheet). Nothing here holds a file. The reply screen goes
    /// first (the same pop as Cancel), so the quick reply, closed by the pop-out, is not opened again by the screen that was on top.
    @discardableResult
    func attach(_ m: AppModel) -> Bool {
        guard let id = messageId, q.popOut(m) else { return false }
        _ = pop()
        PhoneRouter.shared.reply(messageId: id)        // the phone composer on the popped-out draft (the same thread keeps it as it is) and its sheet
        _ = ComposerPhoneAdd.shared.toggle()           // the composer's own attach door
        return true
    }

    /// The camera (drawing 33): the paper clip's route (the Mac's pop-out, the composer on the popped-out draft), ending on the composer's camera door
    /// (`ComposerPhoneAdd.show(.camera)`, the foot row's camera key of the new message page). The Mac's reply has no camera; nothing here holds a photo.
    @discardableResult
    func takePhoto(_ m: AppModel) -> Bool {
        guard let id = messageId, q.popOut(m) else { return false }
        _ = pop()
        PhoneRouter.shared.reply(messageId: id)
        _ = ComposerPhoneAdd.shared.show(.camera)
        return true
    }

    // MARK: the cards in the conversation (screens 37 to 39)

    /// The capsule's Undo and the card's: the send is cancelled and its words come back, so the full screen opens on them (screen 38).
    @discardableResult
    func undoSend(_ m: AppModel) -> Bool {
        guard q.undo(m) else { return false }
        if let id = q.replyMessageId { PhoneRouter.shared.openPart(ReplyPhoneIds.surface, argument: id) }
        return true
    }

    /// "Send now" on a refused send: the engine's entry is queued again, a new card waits in its window.
    @discardableResult
    func sendNow(_ outboxId: String, _ m: AppModel) -> Bool { q.retryFailed(outboxId: outboxId, m) }

    /// "Continue draft" on a refused send: the words come back into the reply and the full screen opens on them.
    @discardableResult
    func continueFailed(_ outboxId: String, messageId id: String, _ m: AppModel) -> Bool {
        begin(id, m)
        guard q.editFailed(outboxId: outboxId, m) else { return false }
        PhoneRouter.shared.openPart(ReplyPhoneIds.surface, argument: id)
        return true
    }

    /// "Discard draft" on a refused send: the entry is cancelled and nothing is kept.
    @discardableResult
    func discardFailed(_ outboxId: String, _ m: AppModel) -> Bool { q.discardFailed(outboxId: outboxId, m) }

    /// "Continue draft" on the kept draft: the reply opens on the thread's newest saved draft (the Mac's rule, SPEC A165) in the full screen.
    @discardableResult
    func continueDraft(messageId id: String, _ m: AppModel) -> Bool {
        begin(id, m)
        PhoneRouter.shared.openPart(ReplyPhoneIds.surface, argument: id)
        return true
    }

    /// "Send" on the kept draft: the same send as the field's; the card then waits in its window.
    @discardableResult
    func sendDraft(_ draftId: String, messageId id: String, _ m: AppModel) -> Bool {
        begin(id, m)
        return q.sendDraft(draftId, m)
    }

    @discardableResult
    func discardDraft(_ draftId: String, _ m: AppModel) -> Bool { q.deleteDraft(draftId, m) }
}
