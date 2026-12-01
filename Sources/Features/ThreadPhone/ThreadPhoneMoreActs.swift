import Foundation

/// More's rows (screen 28) in the drawn order: what each does, as the sheet's own buttons do it (ThreadMoreSheet).
@MainActor
enum ThreadMoreActs {
    static var state: ThreadPhoneState { .shared }
    /// The drawing's order (frame 28, g2.mjs); the Mac has no menu of its own for an open mail, so its words only (MessageBodyHost.swift:9-10).
    static let order = ["snooze", "label", "pin", "unread", "forward", "replyall", "note", "why", "full", "new", "junk", "block"]

    static var all: [(String, (AppModel) -> Bool)] {
        [("pin", { m in state.sheet = nil; return state.togglePin(m) }),
         ("snooze", { _ in state.sheet = .snooze; return true }),
         ("unread", { m in state.sheet = nil; return state.markUnread(m) }),
         ("label", { _ in state.sheet = .label; return true }),
         ("why", { _ in state.sheet = .why; return true }),
         ("note", { m in state.openNote(m); return true }),
         ("full", { m in state.toggleColours(m) }),
         ("replyall", { m in state.replyAll(m) }),
         ("forward", { m in state.forward(m) }),
         ("new", { m in state.newMessage(m) }),
         ("junk", { m in state.junk(m) }),
         ("block", { m in state.askBlock(m) })]
    }
}

/// New message, Junk and Block sender (round 2). Each runs one existing call; Block runs only from its confirm.
extension ThreadPhoneState {
    /// New message: the root's own composer door (PhoneRouter.compose: the composer's open call, then the router's push of its screen), as the
    /// inbox's pencil opens it. local50: the composer's call plus a bare overlay word left the open mail on top (the push rode the router's
    /// observation of the word); the router's door pushes the screen itself.
    @discardableResult
    public func newMessage(_ m: AppModel) -> Bool {
        sheet = nil
        PhoneRouter.shared.compose()
        return true
    }

    /// Forward: the phone composer's forward door (ComposerPhoneFeature.forward, the new-message part's) on the open message. A refusal (the
    /// call returns false) opens nothing and says so in the failure line.
    @discardableResult
    public func forward(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        sheet = nil
        guard ComposerPhoneFeature.forward(m, messageId: id) else {
            failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.forward)
            return true
        }
        PhoneRouter.shared.openPart(ComposerPhoneIds.surface)       // the router pushes the composer's screen (as newMessage)
        return true
    }

    /// Junk: the engine's `markSpam` write; the mail leaves the inbox and the open mail closes. A refusal keeps it and says why.
    @discardableResult
    public func junk(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        sheet = nil
        guard m.perform(.markSpam(messageIds: [id])) else {
            failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.junk)
            return true
        }
        return close(m, showing: id)
    }

    /// Block sender, step 1: the confirm that names the address and what will happen. Nothing is written here.
    @discardableResult
    public func askBlock(_ m: AppModel) -> Bool {
        guard let t = thread(m), !t.open.address.isEmpty else { return false }
        sheet = .block
        return true
    }

    /// Block sender, step 2 (the confirm's Block): the engine's `blockSender` write; their mail goes to Junk on arrival.
    @discardableResult
    public func block(_ m: AppModel) -> Bool {
        guard sheet == .block, let t = thread(m), !t.open.address.isEmpty else { return false }
        sheet = nil
        if !m.perform(.blockSender(address: t.open.address)) {
            failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.blockSender)
        }
        return true
    }

    /// The field's draft sign: the reply screen for the open message, its box opened at once (the screen's appear would open it a frame later), then
    /// the reply's own "Write a draft". False when no message is open or the reply refuses.
    @discardableResult
    public func replyWithDraft(_ m: AppModel) -> Bool {
        guard let id = target(m), reply(m) else { return false }
        ReplyPhoneState.shared.begin(id, m)
        return ReplyPhoneState.shared.writeDraft(m)
    }
}
