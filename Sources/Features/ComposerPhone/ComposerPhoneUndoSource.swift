import Foundation

/// The new message's undo window as the frame's capsule shows it (`PhoneCapsule(source:sheet:)`, root/frame 45d6009dd): the Mac composer's own state, not a second
/// drawing. The sentence is the Mac's foot word (ComposerFoot: `UndoBar(message: ComposerWords.sending ...)`); Undo is the composer's `undoSend`; the end of the window is
/// the Mac's `expire`, except under the test hold. The sheet draws the capsule, so this source is never registered with the frame (the sheet cannot leave in the window:
/// Cancel is refused and the swipe is disabled while it counts).
@MainActor
final class ComposerPhoneUndoSource: PhoneUndoSource {
    static let shared = ComposerPhoneUndoSource(ComposerPhoneState.shared)      // the one source: the screen draws it, the socket's clicks of its stem run its acts
    let state: ComposerPhoneState
    private let m = AppModel.shared
    init(_ state: ComposerPhoneState) { self.state = state }

    var undoNote: PhoneUndoNote? {
        guard case .counting(_, let c) = state.model.phase else { return nil }
        return PhoneUndoNote(verb: ComposerWords.sending, sender: "", at: state.holdDone ? state.holdStart : c.startedAt, seconds: Int(c.total), sentence: ComposerWords.sending)
    }
    /// The finished beat once the window has ended ("Sent", "Scheduled for ..."): the frame's capsule draws its finished form (root/frame 6eba9cd72).
    var undoDone: String? {
        if state.isSent { return ComposerWords.sent }
        if case .scheduled(let words) = state.model.phase { return words }
        return nil
    }
    var undoFailure: String? { nil }
    func undoLastAct() { if ComposerPhoneKeys.undoGuarded() { return }; _ = state.undoSend(m) }      // K11: the Duo's guard first
    func expireUndoNote() { if !state.holdDone { state.model.expire(m) } }
    func clearUndoFailure() {}
}
