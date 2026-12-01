import Foundation

/// The reply's send in its undo window, as the frame's ONE capsule shows it (PhoneUndoHost: "Sending to <name>", the ring over the window, Undo).
/// The window belongs to the engine (the outbox entry the quick reply counts); this only names it. The reply draws no capsule and measures no
/// geometry: the frame places it, in the half where the send was made (`PhonePanes.noteAct`).
extension ReplyPhoneState: PhoneUndoSource {
    var undoNote: PhoneUndoNote? {
        if let held = heldNote { return held }      // TEST COPIES ONLY: the held capsule (`iphone-reply.test-hold-undo`): its window starts a day ahead, so the ring stays full
        guard case .counting(_, let c) = q.phase else { return nil }
        return PhoneUndoNote(verb: ReplyPhoneWords.undoSend, sender: sentTo, at: c.startedAt, seconds: Int(c.total),
                             sentence: sentTo.isEmpty ? ReplyPhoneWords.undoSend : ReplyPhoneWords.sendingTo(sentTo))   // "Sending to <name>" (the Mac's words); "Undo send" when no name is known
    }
    /// Always nil, by decision (lead, 20 Nov): a refused send says "Not sent" only on the mail's own card (the Mac: QuickReply/ThreadCardParts, ThreadCardsModel; the
    /// accepted drawings show it only there). No capsule outside the mail.
    var undoFailure: String? { nil }
    func undoLastAct() { _ = undoSend(AppModel.shared) }
    /// The window ends in the engine; the quick reply's phase leaves `counting` by itself.
    func expireUndoNote() {}
    func clearUndoFailure() {}
}

extension ReplyPhoneState {
    /// TEST COPIES ONLY (the test tool's socket variable is set): the capsule held on screen for a picture, its window starting a day ahead (the composer's `holdDone`).
    /// Without the door the window is the engine's.
    #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build
    static let testCopy = !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty
    #else
    static let testCopy = false
    #endif
    func holdUndo() -> Bool {
        guard Self.testCopy, let n = undoNote else { return false }
        heldNote = PhoneUndoNote(verb: n.verb, sender: n.sender, at: Date().addingTimeInterval(86_400), seconds: n.seconds, sentence: n.sentence)
        if case .counting(let id, _) = q.phase { Self.heldOutboxId = id }
        return true
    }

    /// TEST COPIES ONLY: the send the hold door holds, so its card holds too (the held picture is a whole state: the capsule, the card "Sending in 6 s", Undo, never a card that says Sent under a
    /// capsule that says Undo). The engine's own clock is untouched: only what this screen DRAWS for that one send is held, until the fixture reset.
    static var heldOutboxId: String?
    static func shown(_ card: ThreadCards.Outgoing) -> ThreadCards.OutState {
        guard shared.heldNote != nil, heldOutboxId == card.id else { return card.state }
        return .waiting(untilMs: Int64.max)
    }
}
