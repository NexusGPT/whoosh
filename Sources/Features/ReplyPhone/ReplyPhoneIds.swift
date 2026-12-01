import Foundation

/// Every ax id of the phone reply, in one place. Ids follow `<surface>.<region>[.<element>...][.<index>]` (docs/IPHONE-CONTRACT.md "Ids").
/// The four keys carry the id of the frame's key slot (`PhoneKeySet.id`): the screen draws them on the phone, the frame draws them in the closed
/// Duo's column, and each id has ONE drawn control at a time (a key the frame draws is never drawn a second time by the screen).
enum ReplyPhoneIds {
    static let surface = "iphone-reply"
    /// The state row: what is open, the draft, the AI mark, the header, the dictation, and how the screen is presented (full, pushed, no sheet).
    static let state = "iphone-reply.state"
    static let screen = "iphone-reply.screen"
    static let cancel = "iphone-reply.key.way-out"
    static let send = "iphone-reply.key.act"
    static let write = "iphone-reply.key.tools.0"
    static let attach = "iphone-reply.key.tools.1"
    static let mic = "iphone-reply.key.tools.2"
    /// The camera, between the paper clip and the microphone on the phone's tool line (drawing 33). Not a frame key: the closed Duo's drawings (C3, D3) hold three tools.
    static let camera = "iphone-reply.tools.camera"
    static let note = "iphone-reply.note"
    /// A drop of the screen by the router, the way the back swipe leaves (no drawn control): the same `.back` the gesture sends.
    static let routerBack = "iphone-reply.router-back"
    /// A door for the socket (no drawn control): the reply opened by voice, `ReplyPhoneState.openByVoice`.
    static let byVoice = "iphone-reply.by-voice"
    /// TEST COPIES ONLY, no drawn control: holds the reply's Undo capsule on screen (its window starts a day ahead) for a picture; the fixture reset clears it.
    /// TEST COPIES ONLY, no drawn control: scrolls the reply page to its last row (the quoted card), as a person's scroll does.
    static let testScroll = "iphone-reply.test-scroll"
    static let testHoldUndo = "iphone-reply.test-hold-undo"
    static let dictateState = "iphone-reply.dictate.state"
    static let header = "iphone-reply.header"
    static let headerToggle = "iphone-reply.header.toggle"
    static let to = "iphone-reply.to"
    static func toChip(_ i: Int) -> String { "iphone-reply.to.chip.\(i)" }
    static func toRemove(_ i: Int) -> String { "iphone-reply.to.chip.\(i).remove" }
    static let cc = "iphone-reply.cc"
    static let from = "iphone-reply.from"
    static func fromChoice(_ i: Int) -> String { "iphone-reply.from.\(i)" }
    static let subject = "iphone-reply.subject"
    static let body = "iphone-reply.body"
    static let quoted = "iphone-reply.quoted"
    static let quotedToggle = "iphone-reply.quoted.toggle"
    static let line = "iphone-reply.line"
    static let lineDetails = "iphone-reply.line.details"
    static let ai = "iphone-reply.ai"
    static let aiDiscard = "iphone-reply.ai.discard"
    static let aiInstruction = "iphone-reply.ai.instruction"
    static let aiWrite = "iphone-reply.ai.write"
    static let aiChange = "iphone-reply.ai.change"
    static let aiChangeSend = "iphone-reply.ai.change.send"
    static let dictate = "iphone-reply.dictate"
    static let speechLine = "iphone-reply.speech.line"
    static let settled = "iphone-reply.settled"
    static let dictationSettled = "iphone-reply.dictation.settled"
    /// While listening: the registered key set as the frame is asked for it (the act's word and sign, the tools it holds). Served only then: a picture waits on it.
    static let dictateKeys = "iphone-reply.dictate.keys"
    static let dictateStop = "iphone-reply.dictate.stop"
    /// The cards in the conversation (screens 37 to 39); the undo capsule is the frame's (ReplyPhoneUndoSource).
    static let cards = "iphone-reply.cards"
    static func outgoing(_ i: Int) -> String { "iphone-reply.card.out.\(i)" }
    static func outgoingUndo(_ i: Int) -> String { "iphone-reply.card.out.\(i).undo" }
    static func outgoingSendNow(_ i: Int) -> String { "iphone-reply.card.out.\(i).send-now" }
    static func outgoingContinue(_ i: Int) -> String { "iphone-reply.card.out.\(i).continue" }
    static func outgoingDiscard(_ i: Int) -> String { "iphone-reply.card.out.\(i).discard" }
    static func outgoingDetails(_ i: Int) -> String { "iphone-reply.card.out.\(i).details" }
    static let draftCards = "iphone-reply.card.drafts"
    static let draft = "iphone-reply.card.draft"
    static let draftSend = "iphone-reply.card.draft.send"
    static let draftContinue = "iphone-reply.card.draft.continue"
    static let draftDiscard = "iphone-reply.card.draft.discard"
    static let draftDeleted = "iphone-reply.card.draft.deleted"
    static let draftUndo = "iphone-reply.card.draft.deleted.undo"
}
