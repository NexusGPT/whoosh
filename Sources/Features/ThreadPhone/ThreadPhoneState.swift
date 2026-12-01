import Foundation
import Observation

/// The open mail's one state object. Mail data stays in the core and `AppModel`; this holds what the screen owns: which message it is
/// open on, which earlier messages are unfolded, the header, the three-dot fold, the colours, the sheet up, the code pill's "Copied".
@MainActor @Observable
public final class ThreadPhoneState {
    public static let shared = ThreadPhoneState()
    /// `AppModel.overlay` while the open mail is up (the inbox sets it on a row tap).
    public static let overlayId = "iphone-thread"
    static let inboxSurface = "iphone-inbox"

    /// The message the mail was opened on, frozen at open: a later refresh may re-order the inbox rows.
    public private(set) var messageId: String?
    /// The message whose sign-in code was copied: the pill says "Copied" for that message only.
    public internal(set) var copiedFor: String?
    /// Earlier messages the person unfolded, as their index in the thread.
    public var expanded: Set<Int> = []
    /// The search's passage for the mail opened from a result (D7, drawing O3); nil for every other open (reset clears it).
    var found: ReaderPassage?
    /// The test copy's scroll door: a place in points (-1: the end) the screen scrolls the page to, then clears.
    public var scrollAsk: CGFloat?
    /// The sheet over the mail (More, Label, Snooze, Why here?, Note); nil: none.
    public var sheet: ThreadSheet?
    /// Screen 24: the sender line was tapped, the header (From, To, Cc, Date, On) shows.
    public var headerOpen = false
    /// F2 (SPEC A129): what is not the sender's own text shows under the three-dot pill.
    public var foldOpen = false
    /// SPEC A129: the open message is shown the other way (a written mail on its paper, a designed one in the app's colours).
    public var flipped = false
    /// Frame 25 `.pline … <a>Load once</a>`, the Mac's Load once (MessageBodyView.loadOnce): this open's pictures were asked for.
    public var picturesOnce = false
    public var noteDraft = ""
    /// The label sheet's search field.
    public var labelQuery = ""
    /// The pages pushed on the root stack over the mail (Files, a preview).
    public var pages: [ThreadPage] = []
    /// A refused act (archive, snooze, label) in words; the mail stays.
    public internal(set) var failure: String?
    /// Drive seam, fixture core only: one of the drawings' mails in the open message's body place (`iphone-thread.body.sample.<name>`).
    public internal(set) var sample: ThreadSample?
    /// A146: what the paper's web view measured, for the socket (never a view input).
    let paper = ThreadPaperFit()
    /// The thread already marked read for this open (opening twice counts once).
    @ObservationIgnored private var openedFor: String?
    /// The earlier message that holds the passage a search result showed: `begin` unfolds it once, when the mail is on screen.
    @ObservationIgnored private(set) var pendingUnfold: String?

    private init() {}
    /// The mail the page was showing when an act closed it (Done, Snooze, Junk, Back): the leaving page keeps drawing it until it is off the
    /// screen. Before this, close() let the target fall back to the inbox's focused row, which the act had already moved to the NEXT mail, so
    /// the page sliding away flashed that mail (the lead's film of "Mark done", 20 Nov, cuts a5). Read only while the open mail is not up.
    public internal(set) var leaving: String?

    /// The message the screen shows now: the frozen one; while the page leaves, the one it was showing; else the inbox's focused row.
    public func target(_ m: AppModel) -> String? {
        // The held mail is read whatever the overlay word says: the local7 run (8359395b7) read the NEXT mail during Done's pop while the
        // overlay test (`m.overlay != iphone-thread`) gated it, so a word put back to iphone-thread during the pop hid the held mail. Every
        // open clears it (reset, and begin before it reads the target), so a new mail never shows a held one.
        messageId ?? leaving ?? m.focusedMessageId
    }

    func thread(_ m: AppModel) -> ReaderThread? {
        let id = target(m)
        // UNIT T1 (the lead's s235: one tap made the thread 8 times): the thread last made for this mail answers while nothing it was made from
        // changed. The drawing that asks still observes what the make read (the mail's row, the act's word, the mail's revision).
        if let k = kept, k.id == id, !Self.keptStale {
            _ = m.knownRow(k.id); _ = m.lastFailure; _ = m.mailRevision; _ = QuickReplyModel.shared.draftsRevision
            keptReads &+= 1; held = k.thread; return k.thread
        }
        Self.keptStale = false
        makes &+= 1
        // the make under observation: a change of any value it read (the rows a known row comes from, the act's word every AppModel.perform
        // writes, the mail's revision, the reply's drafts revision that a reply sent or a draft kept moves without AppModel.perform) marks the
        // kept thread stale before it lands, so the next read makes it again
        let made = withObservationTracking {
            _ = m.lastFailure; _ = m.mailRevision; _ = QuickReplyModel.shared.draftsRevision
            return ReaderThread.make(m, messageId: id, withBody: false)
        } onChange: { ThreadPhoneState.keptStale = true }
        if let t = made, let id { held = t; kept = (id, t); return t }
        kept = nil
        // local15 leaving-page-keeps-the-filed-mail (seen ['']): a filed mail leaves the inbox rows (AppModel.knownRow) before its page has
        // slid away, so the leaving page drew no mail. While it leaves, it keeps the thread it last drew.
        if messageId == nil, let h = held, h.messageId == id { return h }
        #if os(iOS)
        // unit A2r2.2: while the list of the scope has not answered, the mail stays as last drawn (never "This message is not here" for it)
        if !PhoneListFacts.shared.rowsKnown, let h = held, h.messageId == id { return h }
        #endif
        return nil
    }
    /// The thread last drawn, for the leaving page only (never observed).
    @ObservationIgnored private var held: ReaderThread?
    /// Unit T1: the thread last made and the mail it was made for (never observed); stale once a value its make read changed (set by the
    /// tracking's change, on the thread that changes it, before the change lands). Counts served on `rows iphone-thread.open`.
    @ObservationIgnored private var kept: (id: String, thread: ReaderThread)?
    nonisolated(unsafe) static var keptStale = true
    @ObservationIgnored private(set) var makes = 0
    @ObservationIgnored private(set) var keptReads = 0

    /// Opens the thread of the inbox row at `index` (what a tap on the row does).
    @discardableResult
    public func open(row index: Int, in m: AppModel) -> Bool {
        let rows = InboxPhoneState.shared.rows(m)
        guard rows.indices.contains(index) else { return false }
        reset(); ThreadOpenMark.opened()   // unit O2.7: the open's facts count from the tap
        messageId = rows[index].messageId   // the open mail is that row's from now on: a label, a pin or any act that moves the row keeps it
        m.focus(messageId: rows[index].messageId)
        m.overlay = Self.overlayId
        PhoneNavTrace.surface("thread.open:83", m.surface, Self.overlayId); m.surface = Self.overlayId
        begin(m)   // the open itself marks the thread read (J7.2); the screen's onAppear runs `begin` too, which does nothing twice (openedFor)
        return true
    }

    /// Opens the thread of a mail by its id (a search result), with the earlier message `hit` that holds the passage unfolded when the
    /// screen appears (item 9f990234). False, and nothing changes, when the window knows no row with that id.
    @discardableResult
    public func open(messageId id: String, unfolding hit: String?, in m: AppModel) -> Bool {
        open(messageId: id, unfolding: hit, passage: nil, in: m)
    }

    /// The same open from a search result, with its passage (the Mac's own hand-over, `ReaderPassage.of(result)`): the found words are marked in
    /// the mail while the search stands (D7, drawing O3).
    @discardableResult
    func open(messageId id: String, unfolding hit: String?, passage: ReaderPassage?, in m: AppModel) -> Bool {
        guard m.knownRow(id) != nil else { return false }
        // The lead's ruling (23 Nov): on two panes the right half is ONE thread page whose mail changes in place.
        let up = m.overlay == Self.overlayId && messageId != nil
        if up, messageId == id {
            // the same mail: only the passage changes (no reset, no begin): the scroll stays, the marks are found again for the new words
            found = passage
            if let hit, hit != id, let i = earlierIndex(of: hit, in: m) { expanded.insert(i) }
            return true
        }
        reset(); ThreadOpenMark.opened()   // unit O2.7
        messageId = id
        found = passage
        pendingUnfold = (hit == nil || hit == id) ? nil : hit
        m.overlay = Self.overlayId
        PhoneNavTrace.surface("thread.open:113", m.surface, Self.overlayId); m.surface = Self.overlayId
        begin(m)
        if up {
            // another mail on the page that stays: the new mail shows its top, and the person's earlier scroll no longer holds the move
            ThreadFound.forget()
            scrollAsk = 0
        }
        return true
    }

    /// The index, among the thread's earlier messages, of the message with this id; nil when it is not an earlier one.
    func earlierIndex(of id: String, in m: AppModel) -> Int? {
        guard let t = thread(m) else { return nil }
        return t.entries(earlierOpen: false).first { $0.index < t.earlierCount && $0.fact?.id == id }?.index
    }

    /// Freezes the message and marks it read. It writes the screen word ONLY while the open mail is still up (the overlay is its word):
    /// a late appear of this screen after Back must not undo the Back (18 Nov, J7.3/arrives-by-control read iphone-thread once in 3 runs).
    public func begin(_ m: AppModel) {
        guard m.overlay == Self.overlayId else { return }
        leaving = nil      // a mail is up again: the held one is done with
        PhoneNavTrace.surface("thread.begin:134", m.surface, Self.overlayId); if m.surface != Self.overlayId { m.surface = Self.overlayId }
        guard let id = target(m) else { return }
        if messageId != id { reset(); messageId = id }
        ThreadPhoneKeys.hand("open")   // unit O2.2: the keys handed at the open, then on each change (never built in a body)
        ThreadFileShelf.shared.follow(id, m)   // ruling A1.2: the mail's files are read once at its open, off the main thread
        if let hit = pendingUnfold {
            pendingUnfold = nil
            if let i = earlierIndex(of: hit, in: m) { expanded.insert(i) }
        }
        // unit T1: the open needs the thread's id only: the mail's row gives it, so no thread is made before the open marks it read
        guard openedFor != id, let r = m.knownRow(id) else { return }
        openedFor = id
        ThreadOpenMark.ask(r.threadId, m)   // unit O2.1: the mark read off the main thread; no refresh in the tap's turn (the core's events bring it)
    }

    /// Back to the list: the overlay and the frozen message go, the inbox surface returns.
    @discardableResult
    /// `showing`: the mail the page showed when the act was asked, taken BEFORE the act. The 20:38 run (leaving-page-keeps-the-filed-mail:
    /// expected msg-02, got msg-03): Archive moves the inbox's focus to the next row at once, so a target read here, after the act, was
    /// already the next mail whenever the screen had no frozen messageId. Back has no act before it and reads it here.
    public func close(_ m: AppModel, showing: String? = nil) -> Bool {
        let shown = showing ?? target(m)      // the leaving page holds it for the pop (no added wait)
        reset()
        leaving = shown
        m.overlay = nil
        PhoneNavTrace.surface("thread.close:157", m.surface, Self.inboxSurface); m.surface = Self.inboxSurface
        return true
    }

    /// The overlay went away by some other road (Reply opened the composer), or the root's stack dropped the route (PhoneRouter.settle ->
    /// leave, this part's registration): the next open starts clean, but the page still sliding away keeps the mail it showed (local8: the
    /// stack's leave ran after close() and cleared `leaving`, so the leaving page drew the next mail). begin() clears it at the next open.
    public func dismissed() { let shown = leaving ?? messageId; reset(); leaving = shown }

    func reset() {
        messageId = nil; leaving = nil; copiedFor = nil; expanded = []; sheet = nil; headerOpen = false; foldOpen = false; flipped = false; picturesOnce = false
        failure = nil; openedFor = nil; pendingUnfold = nil; found = nil; labelQuery = ""; pages = []; sample = nil
        paper.clear(); ThreadCardFrames.shared.forget(); ThreadFileShelf.shared.forget()
        kept = nil   // unit T1: every open, close and leave makes the thread again
    }
}
