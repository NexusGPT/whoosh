import Foundation

/// Every ax id of the iPhone composer, in one place. Ids follow `<surface>.<region>[.<element>...][.<index>]`
/// (checks/composerphone-check.py reads exactly these).
enum ComposerPhoneIds {
    static let surface = "iphone-composer"
    static let header = "iphone-composer.header"
    static let cancel = "iphone-composer.cancel"
    static let send = "iphone-composer.send"
    static let to = "iphone-composer.to"
    static let ccToggle = "iphone-composer.cc.show"
    static let cc = "iphone-composer.cc"
    static let bcc = "iphone-composer.bcc"
    static let from = "iphone-composer.from"
    static let fromChoices = "iphone-composer.from.choices"
    static let subject = "iphone-composer.subject"
    static let body = "iphone-composer.body"
    static let quoted = "iphone-composer.quoted"
    static let quotedToggle = "iphone-composer.quoted.toggle"
    static let line = "iphone-composer.line"
    static let attach = "iphone-composer.attach"
    /// "Write a draft" and frame 35's state: the tool line's key, the note, the instruction field, the change field, Discard.
    static let aiWrite = "iphone-composer.ai.write"
    static let ai = "iphone-composer.ai"
    static let aiInstruction = "iphone-composer.ai.instruction"
    static let aiInstructionWrite = "iphone-composer.ai.instruction.write"
    static let aiChange = "iphone-composer.ai.change"
    static let aiChangeSend = "iphone-composer.ai.change.send"
    static let aiDiscard = "iphone-composer.ai.discard"
    /// TEST COPIES ONLY: installs the fixture writer (the Mac's `mac-composer.dev.fixture-writer`), so a driven check and a picture can show a draft.
    /// TEST COPIES ONLY: what the share hand-off ends in (Sources/App/ShareInbox.swift:28-29): New message opens and the file is attached as a tile. The file is written in the
    /// temporary folder by the act (drawing 71: "IMG_2041.jpg"); the extension's own copy and the link are the share part's (checks/sharephone-check.py).
    static let testShareFile = "iphone-composer.test-share-file"
    static let testFixtureWriter = "iphone-composer.test-fixture-writer"
    /// The From account's signature under the text (frame 40): drawn, and read by the socket; the Mac's `mac-composer.signature`.
    static let signature = "iphone-composer.signature"
    static let attachments = "iphone-composer.attachments"
    static let dictate = "iphone-composer.dictate"
    static let speechModel = "iphone-composer.speech-model"
    static let undo = "iphone-composer.undo"
    static let undoCancel = "iphone-composer.undo.button"
    static let doorKey = "iphone-inbox.key.field-key"      // New mail on the bar: the socket door the routes check walks
    static let card = "iphone-composer.card"
    static let cardScrim = "iphone-composer.card.scrim"
    static let undoOk = "iphone-composer.undo.ok"
    static let completions = "iphone-composer.to.completions"
    /// 40: the foot row's camera key, and the draft's kept word beside Cancel.
    static let camera = "iphone-composer.camera"
    static let kept = "iphone-composer.kept"
    /// 42 the Add sheet: its four doors, each a tile, and the permission card one door shows first (explained in the app before the system's question).
    static let add = "iphone-composer.add"
    static let addCamera = "iphone-composer.add.camera"
    static let addLibrary = "iphone-composer.add.library"
    static let addScan = "iphone-composer.add.scan"
    static let addFiles = "iphone-composer.add.files"
    static let permission = "iphone-composer.permission"
    static let permissionAllow = "iphone-composer.permission.allow"
    static let permissionLater = "iphone-composer.permission.later"
    /// 43 send later: the long press on Send opens it; its rows are the times and the date line.
    static let sendOptions = "iphone-composer.send.options"
    static let sendNow = "iphone-composer.send.now"
    static let sendPick = "iphone-composer.send.pick"
    static let sendPickConfirm = "iphone-composer.send.pick.confirm"
    static let sent = "iphone-composer.sent"
    /// TEST COPIES ONLY (registered only when the test tool's socket variable is set), no drawn control: keep the screen on "Sent" / "Scheduled for ..." (a picture cannot catch the 0.8 s beat).
    static let holdDone = "iphone-composer.test-hold-done"
    /// The socket act of the open mail's Forward row (the drawn control is the open mail part's).
    static func forward(_ messageId: String) -> String { "iphone-composer.forward." + messageId }
    static func sendTime(_ i: Int) -> String { "iphone-composer.send.time.\(i)" }
    static func sentEntry(_ i: Int) -> String { "iphone-composer.sent.\(i)" }
    static func fromChoice(_ i: Int) -> String { "iphone-composer.from.\(i)" }
    static func completion(_ i: Int) -> String { "iphone-composer.to.completions.\(i)" }
    static func tile(_ i: Int) -> String { "iphone-composer.attachments.\(i)" }
    static func tileRemove(_ i: Int) -> String { "iphone-composer.attachments.\(i).remove" }
    static func chipRemove(_ field: String, _ i: Int) -> String { "iphone-composer.\(field).chip.\(i).remove" }
}
