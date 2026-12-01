import Foundation

/// The microphone on the reply: the tap, the binding of the session's words to this screen, and the words joining the text.
extension ReplyPhoneState {
    // MARK: the dictation

    /// The microphone. The words the session hands over join the reply's text, not the Mac composer's: the sink is this screen's while it is up.
    func micTap() {
        micTaps += 1
        bindDictation()
        speech.tap()
    }

    func bindDictation() {
        guard !bound else { return }
        bound = true
        let c = speech.controller
        previousSink = c.sink
        c.sink = { text in ReplyPhoneState.shared.insertDictated(text) }
    }

    func unbindDictation() {
        guard bound else { return }
        bound = false
        if let previousSink { speech.controller.sink = previousSink }
        previousSink = nil
    }

    /// Dictated words join the end of the text, a space between when the last character is not one; the owner's own edit of an AI draft counts.
    func insertDictated(_ text: String) {
        guard q.isOpen, !text.isEmpty else { return }
        let lead = q.draft.last.map { $0.isWhitespace ? "" : " " } ?? ""
        q.draft += lead + text
        q.aiTextChanged(AppModel.shared)
        speech.delivered(text)
    }
}

extension ReplyPhoneState {
    /// A REPLY OPENED BY VOICE (drawing M7 "Reply by voice"; the open mail's microphone key "Dictate a reply"): opens the reply on the message the open mail shows (or the one named) AND starts
    /// the dictation once the reply is up: the microphone's own tap (the permission card when it is needed, the listening state when granted). Main actor. Returns false when no screen could open.
    @discardableResult
    func openByVoice(_ m: AppModel, messageId: String = "") -> Bool {
        voiceAsked = true
        if q.isOpen, self.messageId != nil { startVoiceIfAsked(); return true }
        let ok = PhoneRouter.shared.openPart(ReplyPhoneIds.surface, argument: messageId)
        if !ok { voiceAsked = false }
        return ok
    }

    /// Called by the opening (`begin`): when a voice open is waiting and the reply is up, the dictation starts now, once.
    func startVoiceIfAsked() {
        guard voiceAsked, q.isOpen else { return }
        voiceAsked = false
        micTap()
    }
}
