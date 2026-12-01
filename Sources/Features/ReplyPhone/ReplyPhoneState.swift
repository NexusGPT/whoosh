import Foundation
import Observation

/// The phone reply's one state object. The reply itself is the Mac's quick reply (`QuickReplyModel.shared`: its words, its header, its AI draft,
/// its send and its undo, all through the core), so a draft is kept, written by the AI and sent exactly as on the Mac; this holds only what the
/// full screen adds: the folded quote, the dictation's binding, and the numbers the state row reads.
@MainActor @Observable
public final class ReplyPhoneState {
    public static let shared = ReplyPhoneState()

    /// The message the reply answers (the thread's own), set by `begin`.
    public private(set) var messageId: String?
    /// The mail answered, read once when the screen opens (the folded line draws from it; a keystroke never reads the core again).
    var thread: ReaderThread?
    /// The folded line of the mail answered is open.
    public var quotedOpen = false
    /// Whom the send in its window goes to, as the capsule says it ("Sending to Linea Supply"); the header is reset by the send itself.
    public private(set) var sentTo = ""
    /// The Details lines that are open: "line" for the screen's refusal, a card's outbox id for a refused card (the engine's words show under them).
    var detailsOpen: Set<String> = []
    public internal(set) var micTaps = 0      // taps on the microphone since the reply opened: the permission is asked by the first one, never by the opening (docs/PRD.md:30)
    /// The screen's drawn height and the space the frame gave it, from its own geometry (the state row reports both: a full screen fills the space).
    var drawnHeight: CGFloat = 0; var spaceHeight: CGFloat = 0
    /// The title's top in global points: it must not move when the header opens (the state row reports it).
    var titleY: CGFloat = 0
    /// Where the acts of the cards end and where their card's content ends, in global points (the probe reads that the acts fit their card).
    @ObservationIgnored var pillMaxX: [String: CGFloat] = [:]
    @ObservationIgnored var cardContentMaxX: CGFloat = 0
    /// How many of the screen's OWN tool rows are mounted (written when one appears or goes; the state row reads it: 1 on a phone, 0 where the frame's column draws the tools).
    @ObservationIgnored var toolRows: Set<UUID> = []   // by identity, for the same reason
    var toolRowsMounted: Int { toolRows.count }
    /// The left edge of "Discard draft" on the tool line, in global points (write-only: the state row reads it; nothing is placed from it).
    @ObservationIgnored var discardMinX: CGFloat = 0
    /// The dictation's stop key bottom, and its title top, in global points (write-only: the state row reads them; nothing is placed from them).
    @ObservationIgnored var stopBottom: CGFloat = 0
    @ObservationIgnored var captionBottom: CGFloat = 0      // write-only: the half fold case reads that the caption stands above the stop key
    @ObservationIgnored var dictationTitleY: CGFloat = 0
    @ObservationIgnored var dictationHead = ""
    /// The column head's block top (global points, write-only): the title's place is read INSIDE its head (`title_in_head`), so the page's own motion (the push, the keyboard) is not read as the title moving.
    @ObservationIgnored var headY: CGFloat = 0
    @ObservationIgnored var voiceAsked = false      // a reply opened by voice (`openByVoice`): the dictation starts once it is up
    @ObservationIgnored var titleInHead: CGFloat = 0
    /// Each outgoing card's top and bottom in global points, keyed by its ax id: WRITE-ONLY toward the probe (the rows `top_y` and `bottom_y`). No view reads it and
    /// nothing is placed from it: a measure a layout reads can loop (the capsule's hang of 20 Nov).
    @ObservationIgnored var cardSpan: [String: (top: CGFloat, bottom: CGFloat)] = [:]
    /// The screen drew its first frame, and the dictation view did; and where the screen's left edge is in global points (the screen width while it is
    /// pushed in, 0 when the push has ended). The rows `iphone-reply.settled` and `iphone-reply.dictation.settled` are served when the screen has
    /// appeared and its left edge is at 0: the end of the push, read from the geometry, with no timer.
    /// Bumped when the screen must give up the keyboard: a send or a Cancel (the Mac's reply does it in the same turn, QuickReplyModel.letGoOfKeys). The screen sets its focus
    /// to nil on the change, and `focusedField` mirrors what holds the focus (the state row reads it).
    var focusRelease = 0
    @ObservationIgnored var focusedField = ""; var openMark = 0; @ObservationIgnored var releaseMark = -1   // F3.1: each open's own mark (begin moves it); the open a release names (letGoOfKeys)
    var heldNote: PhoneUndoNote?      // TEST COPIES ONLY: the held capsule (see `holdUndo`, ReplyPhoneUndoSource.swift), cleared by the fixture reset
    func letGoOfKeys() { releaseMark = openMark; focusRelease += 1; focusedField = "" }      // the screen is on its way out: its own onChange may never run, so the mirror is cleared here too

    /// What the last Send did (the state row names it: a Send that leaves the screen up says which step stopped it).
    @ObservationIgnored var lastSend = ""
    /// The screens on screen, by identity: a screen the stack keeps for its next push never runs `onAppear` again, and one that leaves after its successor arrived must not
    /// erase it, so a flag set and cleared by those two events can read "not drawn" while it is (the settled rows were never served after a reset).
    @ObservationIgnored var mountedScreens: Set<UUID> = []
    var appeared: Bool { !mountedScreens.isEmpty }
    @ObservationIgnored var dictationAppeared = false
    @ObservationIgnored var screenX: CGFloat = .greatestFiniteMagnitude
    @ObservationIgnored var previousSink: (@MainActor (String) -> Void)?
    @ObservationIgnored var bound = false

    private init() {}

    var q: QuickReplyModel { .shared }
    var speech: PhoneSpeech { .shared }

    var canSend: Bool { !q.draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    /// The microphone session is on screen: the model downloads, or it listens, or it writes what it heard.
    var dictating: Bool {
        // read first: the controller is not observable, the revision is its observable bump, so the frame's key set (it reads this) is asked again when the session starts or ends
        _ = speech.revision
        guard micTaps > 0 else { return false }      // no tap since the reply opened: there is no session to ask, and asking builds one (the audio engine): the first frame builds none
        switch speech.mic { case .listening, .cleaning, .downloading: return true; case .idle, .text: return false }
    }

    // MARK: open and close

    /// The screen's first frame: the reply opens on the message the thread named (the focused row when the door named none). A reply already open on
    /// that thread (Undo, Continue draft) keeps its words: it is not opened again, which would empty the field.
    func begin(_ argument: String, _ m: AppModel, at: ReplyPhoneOpenAt = .appear) {   // R2.1, R2.2: timed and logged; begun in the tap (ReplyPhoneOpenLog.swift)
        let t0 = CFAbsoluteTimeGetCurrent(); defer { startVoiceIfAsked() }
        let id = argument.isEmpty ? (ThreadPhoneState.shared.target(m) ?? m.focusedMessageId ?? "") : argument
        guard !id.isEmpty else { thread = nil; return }
        guard !ReplyPhoneOpenLog.begunInTap(id, at: at, self) else { return }   // R2.2: the tap began this open: the appearance writes nothing
        ReplyPhoneOpenLog.timed(at, id, from: t0, self) { c in messageId = id; quotedOpen = false
            thread = c.make { ReaderThread.make(m, messageId: id, withBody: false) }
            guard let opened = thread else { return }
            if q.isOpen, q.threadId == opened.threadId { return }
            _ = c.core { q.openReply(threadId: opened.threadId, messageId: id, replyTo: opened.open.from, m, moveSurface: false) }; openMark += 1 }
    }

    /// Cancel: the words are kept as the thread's draft and the screen goes. While the microphone works it cancels the dictation only.
    @discardableResult
    func cancel(_ m: AppModel) -> Bool {
        if dictating { speech.reset(); return true }
        guard q.outboxId == nil else { return false }
        _ = q.close(m)
        letGoOfKeys()
        return pop()
    }

    /// Send, or Done while the microphone works. The words go to the outbox; the screen leaves for the thread, which shows the card and the
    /// capsule. A refusal (no words, a word on Cc that is not an address, the core's own refusal) keeps the screen with its sentence.
    @discardableResult
    func send(_ m: AppModel) -> Bool {
        if dictating { speech.tap(); return true }
        // Every way a send starts ends here (the button, the key set, the test door, the keyboard's own send, the dictation's Done): the frame keeps the Send key's box as drawn at
        // THIS instant, before the send's first state change moves the tools line, so the send wave starts under the key.
        PhoneFrameState.shared.pressed(ReplyPhoneIds.send)
        let to = q.header.to.first.map { $0.name.isEmpty ? $0.address : $0.name } ?? ""
        let sent = q.send(m)
        guard sent else { lastSend = "q.send false, phase \(ReplyPhoneProbe.phaseWord(q.phase))"; return false }
        letGoOfKeys()
        if q.outboxId != nil { sentTo = to }
        var popped = false
        if q.outboxId != nil || q.phase == .closed { popped = pop() }
        lastSend = "q.send true, phase \(ReplyPhoneProbe.phaseWord(q.phase)), outbox \(q.outboxId != nil), popped \(popped), top \(PhoneRouter.shared.nav.top.map { $0.surfaceName } ?? "none")"
        return true
    }

    /// `fixture reset` (the test copy's reset, posted on the main actor): what a person could have left on the reply screen goes. The engine's own state
    /// (outbox, saved drafts) is the engine's; the shared quick reply model is cleared by the reset itself (`QuickReplyModel.resetToLaunch`), and the
    /// stack by the router's reset, which pops this screen and so runs `dismissed`. This clears the rest, whether or not the screen was on the stack.
    func fixtureReset() {
        heldNote = nil; Self.heldOutboxId = nil
        unbindDictation()
        speech.reset()
        dismissed()
        focusedField = ""     // only the reset clears it: a screen dropped with the focus still on its text must show it
        sentTo = ""
        pillMaxX = [:]; cardContentMaxX = 0; cardSpan = [:]
    }

    /// Registered once by the part's registration, `queue: nil` so it runs at once, before the click that follows the reset.
    static func registerReset() {
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { ReplyPhoneState.shared.fixtureReset() }
        }
    }

    /// The stack dropped the screen (the system's back, Cancel, the send): the words stay as the draft, the dictation binding is released.
    func dismissed() {
        // Whoever drops the screen (Cancel, the back swipe, the router): the microphone stops, the words stay as the thread's draft (Cancel's own close, below).
        if micTaps > 0 { speech.reset() }      // a session exists only after a tap (reset on a closed one would build it)
        unbindDictation()
        focusedField = ""      // the screen is gone with every way out (Cancel, Send, the back swipe, the Duo's column key): nothing holds the focus, and the row must not say so
        if q.outboxId == nil { _ = q.close(.shared) }
        messageId = nil
        // the drawn screen's own events say whether it is on screen (mountedScreens, the dictation view's onDisappear): a drop of the route does not
        // `thread` and `quotedOpen` stay: the page is still on screen while the stack takes it away, and its quoted card must not vanish before the page's own fade
        // (the opening, `begin`, sets both again).
        detailsOpen = []
        micTaps = 0
    }

    func toggleDetails(_ key: String) {
        if detailsOpen.contains(key) { detailsOpen.remove(key) } else { detailsOpen.insert(key) }
    }

    /// A door click that lands between the push and the screen's first frame (a driven step does not wait for it): the reply opens on the screen's own
    /// argument, the same call the first frame makes. Nothing happens when the reply is open or this screen is not the top.
    func openIfTop(_ m: AppModel) {
        guard !q.isOpen, case .part(let key)? = PhoneRouter.shared.nav.top, key.surface == ReplyPhoneIds.surface else { return }
        begin(key.argument, m)
    }

    /// The reply opens when its ROUTE becomes the top of the stack, drawn or not: the stack may hold the screen back while a push settles (a loaded machine held it for
    /// seconds), and a person's or a test's first words must not meet a closed reply. Observes the router's path and the quick reply's own state; one hop later it
    /// opens the reply (`openIfTop`, which checks again that the route is still the top).
    func watchRoute() {
        withObservationTracking {
            _ = PhoneRouter.shared.nav
            _ = q.isOpen
        } onChange: {
            Task { @MainActor in
                ReplyPhoneState.shared.openIfTop(AppModel.shared)
                ReplyPhoneState.shared.watchRoute()
            }
        }
    }

    /// One pop, and only when this screen is the top of the root's stack.
    func pop() -> Bool {
        let router = PhoneRouter.shared
        guard case .part(let key)? = router.nav.top, key.surface == ReplyPhoneIds.surface else { return false }
        let answered = messageId
        router.send(.back)
        // The root's overlay observer re-reads the focused row when the open mail's word comes back, and a send or a kept draft can move the list under a
        // focus held by position: the thread is put back on the mail it was opened on before that read, so it does not replace the open mail.
        if let answered { AppModel.shared.focus(messageId: answered) }
        return true
    }
}
