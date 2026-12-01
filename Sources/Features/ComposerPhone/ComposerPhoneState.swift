import Foundation
import Observation

/// The iPhone composer's one state object. The message itself (who it is from and to, the subject, the body, the files, where a send stands)
/// is the Mac composer's `ComposerModel.shared`, so a draft is saved and sent through the core exactly as on the Mac; this holds only what
/// the phone screen adds: which field has the cursor, the From list, the file picker, the folded quote and the surface to go back to.
@MainActor @Observable
public final class ComposerPhoneState {
    public static let shared = ComposerPhoneState()

    public enum Field: String { case to, cc, bcc, subject, body, instruction, change }

    /// A test copy: the test tool's socket variable is set (the same test the quick start and Settings parts use for their test acts). A real copy registers no test act.
    #if os(macOS) || DEBUG   // a Release iPhone build reads no test name and registers no test act (the lead's device check, round 16i)
    static let testCopy = !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty
    #else
    static let testCopy = false
    #endif

    public var focus: Field?
    /// The cards (From, Add, Send later) are in the composer's own view (`ComposerPhoneCard`): the model's flags (`fromOpen`, `add.open`, `options.open`) are the truth and the
    /// card shows on the frame a flag changes. No presenter, no gate, no wait.
    public var appearCalls = 0
    /// Which sheet's content has really appeared on screen ("from", "add", "send", else ""): the socket reads it, so a sheet the model asks for and the system never draws shows.
    /// How many contents of each sheet kind are on screen now (an appear adds one, a disappear takes one): the new content's appear can come BEFORE the old content's
    /// disappear, and a plain flag then read "nothing shown" with a sheet presented.
    public private(set) var shownCounts: [String: Int] = [:]
    public var sheetShown: String { wanted?.rawValue ?? "" }      // the card is in the view: it is drawn on the frame its flag changes, so what is shown is what the flags ask for (the counts follow a turn later)
    /// Every appear of each sheet kind since the reset (the events list keeps only the last 24, so a count of appearances is read here).
    public private(set) var appearTotals: [String: Int] = [:]
    func contentAppeared(_ kind: String) { shownCounts[kind, default: 0] += 1; appearTotals[kind, default: 0] += 1; appearCalls += 1; note("appear:" + kind) }
    func contentDisappeared(_ kind: String) { shownCounts[kind, default: 0] = max(0, shownCounts[kind, default: 0] - 1); disappearCalls += 1; note("disappear:" + kind) }
    public var disappearCalls = 0
    /// The last events of the presenter, in order (what was asked for, appeared, disappeared, dismissed, closed): the print that says what happened to a sheet that was asked for.
    public private(set) var sheetEvents: [String] = []
    func note(_ event: String) { sheetEvents.append(event); if sheetEvents.count > 24 { sheetEvents.removeFirst(sheetEvents.count - 24) } }
    /// Opens and closes of the composer and the screen's arrivals: what says who reopens a composer that Cancel closed.
    public var openCalls = 0
    public var closeActs = 0
    public var arriveCalls = 0
    public var focusNonce = 0
    /// TEST COPIES ONLY (`iphone-composer.test-hold-done`): the screen stays on "Sent" or "Scheduled for ..." instead of going after its beat, so a picture can be taken.
    public var holdDone = false   // set only by the test act `iphone-composer.test-hold-done`
    /// While the hold stands the undo capsule's window starts a day ahead, so its ring stays full and the picture stands still (a counting ring moves for the whole window).
    public var holdStart = Date()      // set by the hold act: a day ahead of that moment
    public var fromOpen = false
    public var attaching = false
    public var quotedOpen = false
    private(set) var returnSurface = "iphone-inbox"
    /// The field that really holds the cursor, written by the screen from its focus; `focus` is the field a door asked for.
    public var realFocus = ""
    /// 42 the Add sheet and its doors; 43 the long press on Send (send later).
    let add = ComposerPhoneAdd.shared
    let options = ComposerPhoneSend.shared

    private init() {}

    var model: ComposerModel { .shared }
    var speech: PhoneSpeech { .shared }

    // MARK: open and close

    /// A new message, or a reply to `messageId`. A draft the owner left open comes back as it was (the Mac's rule: finish it first).
    @discardableResult
    public func open(reply messageId: String?, _ m: AppModel) -> Bool {
        openCalls += 1
        if m.surface != ComposerPhoneIds.surface { returnSurface = m.surface }
        let ok = messageId.map { model.openReply(m, messageId: $0) } ?? model.openNew(m)
        settle(m, reply: messageId != nil)
        return ok
    }

    /// A forward of `messageId`: the Mac's popOutForward (ComposerMac/ComposerPopOut.swift:77-99) for a message the caller names, with the same fields and the
    /// same core call (`adoptForwardDraft`, ComposerModel+Files.swift:164, which runs `.forward(messageId:)`): To empty, "Fwd: " before the subject, the
    /// message's text in the body, its files as tiles, From the account that received it. A forward the core refuses shows nothing and returns false.
    @discardableResult
    public func openForward(_ messageId: String, _ m: AppModel) -> Bool {
        guard let msg = m.core.message(messageId: messageId) else { return false }
        if m.surface != ComposerPhoneIds.surface { returnSurface = m.surface }   // before the Mac's present() below names its own window slot
        let key = "fwd:" + messageId
        if model.draftKey != key {
            guard model.canReplaceDraft(m) else {           // the Mac's rule: a draft with work is never replaced. Its refusal calls present(), which sets the surface to the Mac's
                settle(m, reply: !model.to.isEmpty)         // composer word; the phone puts its own screen back, so the draft shows with the core's "finish first" line
                return false
            }
            model.reset(m)
            model.kind = .forward; model.forwardOf = messageId
            model.threadId = nil; model.replyMessageId = nil; model.replySuggestion = nil; model.draftKey = key
            model.subject = msg.subject.lowercased().hasPrefix("fwd:") ? msg.subject : ComposerWords.forwardPrefix + msg.subject
            model.seedTo = []; model.seedSubject = model.subject
            if model.accounts.contains(where: { $0.id == msg.accountId }) { model.fromId = msg.accountId }
            let text = m.core.body(messageId: messageId)?.plainText ?? msg.preview
            model.session.setPlain(ComposerWords.forwardBody(name: msg.senderName, address: msg.fromAddress, recipients: msg.to, title: msg.subject, text: text, files: msg.attachmentNames))
            model.seedBody = model.bodyText
            model.adoptForwardDraft(messageId)
            guard model.coreDraftId != nil else {          // the core refused: nothing is shown, nothing is kept
                model.discardDraft(); model.line = ""; model.isOpen = false
                return false
            }
        }
        guard model.present(m) else { return false }
        settle(m, reply: false)                            // the cursor goes to To; settle also puts the phone's surface back over the Mac's word
        return true
    }

    /// The shell shows the composer for the overlay `iphone-composer`: a reply from the open thread, else a new message.
    func appeared(_ m: AppModel) {
        arriveCalls += 1
        guard m.overlay == ComposerPhoneIds.surface, !model.isOpen else { return }      // the screen's appearing alone never opens a draft (a Cancel that cleared the overlay stays closed) and never resets the open one
        let fromThread = m.surface == "iphone-thread"
        open(reply: fromThread ? m.focusedMessageId : nil, m)
    }

    /// `ComposerModel.present` names the Mac's window slot; on the phone the surface and the overlay are this screen's.
    func settle(_ m: AppModel, reply: Bool) {
        m.surface = ComposerPhoneIds.surface
        m.overlay = ComposerPhoneIds.surface
        focus = reply ? .body : .to
        fromOpen = false; attaching = false; quotedOpen = false
        add.reset(); options.reset()
    }

    /// `fixture reset` (the test engine's verb, a notification): the screen lets go of what it holds. The inputs of To, Cc, Bcc and Subject, the body, the open
    /// sheets and the keyboard focus. (`ComposerModel.resetToLaunch` is called by the reset on the Mac only, so on the phone this is the one that clears.)
    func fixtureReset(_ m: AppModel) {
        model.resetToLaunch()
        model.reset(m)
        focus = nil; realFocus = ""; fromOpen = false; attaching = false; quotedOpen = false
        add.reset(); options.reset(); options.fixtureReset(); PhoneSpeech.shared.reset(); ComposerPhoneAI.shared.reset()
        returnSurface = "iphone-inbox"
        shownCounts = [:]; appearTotals = [:]; disappearCalls = 0; sheetEvents = []; openCalls = 0; closeActs = 0; arriveCalls = 0; appearCalls = 0; holdDone = false
    }

    /// Cancel and the end of "Sent": the screen goes, the draft stays in the model as the Mac's Escape leaves it.
    func close(_ m: AppModel) {
        closeActs += 1
        guard !model.isCounting else { return }
        model.isOpen = false
        fromOpen = false; attaching = false; focus = nil; realFocus = ""
        add.reset(); options.reset()
        m.overlay = nil
        m.surface = returnSurface
    }

    // MARK: From

    func accountChoices(_ m: AppModel) -> [PhoneAccount] {
        let failing = PhoneAccounts.failingIds(m)
        return model.accounts.map {
            PhoneAccount(id: $0.id, name: $0.displayName, address: $0.address, colour: $0.colour, group: $0.group, iconId: $0.iconId,
                         needsAttention: failing.contains($0.id))
        }
    }

    func current(_ m: AppModel) -> PhoneAccount? { accountChoices(m).first { $0.id == model.fromId } }

    @discardableResult
    func pickFrom(_ index: Int, _ m: AppModel) -> Bool {
        let all = model.accounts
        guard model.isOpen, !model.isCounting, all.indices.contains(index) else { return false }
        model.fromId = all[index].id
        fromOpen = false
        return true
    }

    // MARK: send, undo, the beat

    @discardableResult
    func send(_ m: AppModel) -> Bool {
        guard model.isOpen, !model.isCounting else { return false }
        if ComposerPhoneKeys.inColumn { PhoneFrameState.shared.pressed(ComposerPhoneKeys.sendKey) } else {      // rule K10: on the Duo the column's key was pressed
        PhoneFrameState.shared.pressed(ComposerPhoneIds.send) }      // the send wave starts under the key as it stands now: the frame keeps its box before the send changes the page (root/frame 424136fc0). Every entry (the key, its accessibility act, the socket's click, the Send card's "send now") ends here.
        if !model.toInput.isEmpty { _ = model.commitRecipient() }
        // The core's quick reply goes out from the thread's own account. A reply from another account goes through the core's draft, saved
        // with that From, and a refused save says why and sends nothing (never a send from the wrong account).
        let original = model.replyMessageId.flatMap { ComposerContext.reply(messageId: $0, core: m.core)?.accountId }
        if model.threadId != nil, model.coreDraftId == nil, model.canSend, let original, original != model.fromId {
            do {
                let saved = try m.core.run(command: .saveDraft(fromAccountId: model.fromId, to: model.to, cc: model.cc, subject: model.subject,
                                                               body: model.outgoing, replyToThreadId: model.threadId)).createdId
                guard let d = saved else { throw CoreError.Invalid(field: "draft", reasonWords: ComposerWords.notSaved) }
                model.coreDraftId = d
            } catch {
                model.line = ComposerModel.words(error)
                return true
            }
        }
        return model.send(m)
    }

    @discardableResult
    func undoSend(_ m: AppModel) -> Bool { model.undo(m) }

    /// editing, sending (the undo window), sent, failed, scheduled.
    var phaseWord: String {
        switch model.phase {
        case .editing: "editing"
        case .counting: "sending"
        case .sent: "sent"
        case .failed: "failed"
        case .scheduled: "scheduled"
        }
    }

    var isSent: Bool { model.phase == .sent }
    /// A send later went into the outbox: the capsule says when, then the screen goes.
    var isScheduled: Bool { if case .scheduled = model.phase { return true }; return false }
    /// "Draft kept": the core holds a draft of this message (the autosave wrote it after the typing rested).
    var draftKept: Bool { model.isOpen && model.coreDraftId != nil && model.phase == .editing }

    func secondsLeft(at now: Date = Date()) -> Int {
        if case .counting(_, let c) = model.phase { return c.secondsLeft(at: now) }
        return 0
    }

    // MARK: text

    /// Text from the socket's `type` or a hardware keyboard: it goes to the field that has the cursor, else the body.
    func type(_ text: String) -> Bool {
        guard model.isOpen, !model.isCounting, !text.isEmpty else { return false }
        switch focus {
        case .to: model.toInput += text
        case .cc: model.ccInput += text
        case .bcc: model.bccInput += text
        case .subject: model.subject += text
        case .instruction: ComposerPhoneAI.shared.instruction += text
        case .change: ComposerPhoneAI.shared.change += text
        case .body, nil: append(text, spaced: false)
        }
        return true
    }

    /// Dictation finished: the words join the end of the body, a space between when the last character is not one.
    func insertDictated(_ text: String) {
        guard model.isOpen, !text.isEmpty else { return }
        append(text, spaced: true)
        speech.delivered(text)
    }

    /// The new words go on the last paragraph as a plain run, so what is already written keeps its formatting.
    private func append(_ text: String, spaced: Bool) {
        let session = model.session
        var doc = session.document
        let last = doc.paragraphs.last?.runs.last?.text.last
        let lead = spaced && last != nil && last?.isWhitespace == false ? " " : ""
        if doc.paragraphs.isEmpty { doc.paragraphs = [RichParagraph(lead + text)] }
        else { doc.paragraphs[doc.paragraphs.count - 1].runs.append(RichRun(lead + text)) }
        session.viewDidChange(doc)
        session.load(html: session.mimeHTML)   // the text view reloads from the document when its revision moves, and only `load` moves it from outside
    }
}
