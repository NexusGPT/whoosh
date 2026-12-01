import Foundation
import Observation

/// The iPhone search screen's state. The field's text is `AppModel.typed` (the one home the real keyboard and the socket's `type`
/// both write, as on the Mac); everything else is what this screen alone remembers. Four phases, one screen: idle (recent searches),
/// searching (the answer is on its way, the rows already shown stay), results, none found.
/// What a search asks of the core is the Mac's: `Command.search` for plain words, answered on the Search stream, the local engine
/// for filters alone and for a quoted figure (`SearchEngine`, `SearchQuery`, `SearchHitSink` are the Mac's own, read here, not copied).
@MainActor @Observable
public final class SearchPhoneModel {
    public static let shared = SearchPhoneModel()

    public enum Phase: String, Sendable { case idle, searching, results, none }

    /// The screen is up: the surface word `iphone-search` is current, or a thread opened from it is.
    public private(set) var active = false
    public internal(set) var phase = Phase.idle
    /// the rows the list draws: one per thread, best first, every filter applied. The matches, the related mail, then (only while the closed line
    /// "All other mail" is open) the rest, as the Mac's list (SPEC A150).
    public internal(set) var results: [SearchResult] = []
    /// every row of the answer, the rest included: what the counts and the closed line read
    public internal(set) var everyResult: [SearchResult] = [] { didSet { SearchPhoneJob.countsChanged(everyResult) } }   // Q1.2: the counts made once per write
    /// the closed line "All other mail" is open (closed at every new search)
    public internal(set) var restOpen = false
    /// how the engine made the answer (`search/last/stage`; "words": the other mails are not ranked yet and wait), read once per answer as the Mac does
    public internal(set) var stage = ""
    /// the first answer lists the other mails by date and waits for their ranking (stage "words" with mail that is not a match): the Mac's `tailPending`
    public internal(set) var tailPending = false
    /// "From domain <domain>" rows the typed last word offers (SPEC A153), the Mac's own suggestion rows (`SearchSuggest.build`)
    public internal(set) var domainOffers: [SearchSuggestion] = []
    /// the screen's own hold of the skeleton: the first answer stays unlisted until released (a socket click, as the Mac's `mac-search.skeleton.hold`)
    public internal(set) var holdSkeleton = false
    var answered = false; var placeholderDue = false; var waitingNewer = false   // unit Q2.1, Q2.2: an answer of this search landed; the placeholder's wait passed; a newer answer asked
    @ObservationIgnored var placeholderGen = 0   // unit Q2.2: the live wait (SearchPhoneSteady.swift)
    /// the same rows before the sender filter: the sender picker lists these people
    public internal(set) var candidates: [SearchResult] = []
    var filters = SearchPhoneFilters()
    var menu: SearchPhoneMenu?
    /// the Filter strip (account, sender, date, attachment) is open above the field
    public internal(set) var filtersOpen = false
    /// the keyboard is up: the field carries Cancel; down (after Return), the foot shows Mailboxes, the field and Compose (screens 19 and 20)
    public internal(set) var keyboardUp = true
    @ObservationIgnored var coveredAt: Date?
    /// N2.3 (unit N2): the field's focus reports since launch (`fieldFocus`), and the last one: its value and its source (`tap`: a tap on the
    /// field came since the report before it; `field`: none came; `echo`: refused, a report of the focus from before a Return). Served on
    /// `rows iphone-search.state` as `focus_reports`, `focus_last`, `focus_source`.
    @ObservationIgnored var focusReports = 0
    @ObservationIgnored var focusLast = false
    @ObservationIgnored var focusSource = ""
    @ObservationIgnored var focusTaps = 0
    /// N2.2 (unit N2): the keyboard went down by a Return, and the field's taps counted then: until the person taps the field (or presses its
    /// key), a report that the field holds the keyboard only echoes the focus from before the Return and is refused (`fieldFocus`).
    @ObservationIgnored var downByReturn = false
    @ObservationIgnored var tapsAtReturn = 0
    /// N2.4: the touches on the field counted at the Return (PhoneFindTaps.touch, the window's watch); `focusTouches`: at the last report.
    @ObservationIgnored var touchesAtReturn = 0
    @ObservationIgnored var focusTouches = 0
    /// N4.1: why the keyboard is down by the person's act, served `keyboard_down_by`: `return`, or `result` (openResult, a choice to read: down with the
    /// Return's mark until a tap or a touch on the field, whatever way the mail leaves; the opened Duo's live preview never passes there), or "".
    @ObservationIgnored var keyboardDownBy = ""
    /// what the typed last word offers: a sender, a domain, a label, a file, the year, a new message. A tap makes the pill (SPEC A142, A153)
    var suggestions: [SearchPhoneSuggestion] = []
    /// the commands whose names the typed words start: listed among the results, the palette folded into the field (layout D)
    var commands: [PalettePhoneItem] = []
    /// the account picker of "Move to another account" is open; `commandSays` is a command's refusal in words
    public internal(set) var moving = false
    public internal(set) var commandSays = ""
    /// the smart folders and the people the idle screen lists (screen 18), read when the screen opens
    public internal(set) var folders: [SmartFolder] = []
    /// A smart folder opened from the idle list: its own results (the core's list, the count its line shows) stand under its name as a token in the field; the
    /// rule sentence is never typed. Removing the token goes back to the idle search.
    public internal(set) var folderId: String?
    public internal(set) var folderName = ""
    var idlePeople: [String] = []
    @ObservationIgnored var commandPool: [PalettePhoneItem] = []
    @ObservationIgnored var labelNames: [String] = []
    public internal(set) var recents: [String] = []
    /// A tap on a result asks the list to scroll just enough for that row to stand whole (`SearchPhoneResults`); the nonce moves with each tap.
    public internal(set) var revealRow: String?
    public internal(set) var revealNonce = 0
    public internal(set) var openedMessageId: String?
    /// the mail that holds the passage of the result that was opened: the engine's `hitMessageId`, which is another mail than the opened row's when the passage is
    /// earlier in the thread (SPEC A152: "opened at the mail and the passage that matched"); equal to `openedMessageId` otherwise
    public internal(set) var openedHitMessageId: String?
    /// how many times the meaning model's door was pressed (the screen's own count; the download itself is the AI setup's)
    public internal(set) var doorTaps = 0

    // saving as a smart folder
    public internal(set) var naming = false
    public var name = ""
    public internal(set) var fieldSays = ""
    public internal(set) var savedAs: String?

    var app: AppModel { AppModel.shared }
    var corpus: [InboxRow] = []
    @ObservationIgnored var hits: [SearchHit] = []
    @ObservationIgnored var hitsFor = ""
    @ObservationIgnored var awaiting = ""
    @ObservationIgnored var searchSub: UInt64?
    /// `fixture reset` closes the search through its own close (round 14, phone round 6): the router's reset leaves the stack on the inbox, but the
    /// search model stayed open under it and drew itself back (palettephone `close` read iphone-search after a reset).
    @ObservationIgnored var resetToken: NSObjectProtocol?
    @ObservationIgnored var hitCache: [String: [SearchHit]] = [:]
    /// the rows of each cached answer's hits, one core read per answer (`SearchEngine.rowsOfHits`)
    @ObservationIgnored var hitRowsCache: [String: [InboxRow]] = [:]
    @ObservationIgnored var hitRowsRead: (([String]) -> [InboxRow])?
    @ObservationIgnored var nameCache: [String: [String]] = [:]
    @ObservationIgnored var seenText = ""
    @ObservationIgnored var dirty = false
    @ObservationIgnored var scheduled = false
    @ObservationIgnored var reaskPending = false
    @ObservationIgnored var meaningListening = false
    /// what the last answer said about the typed words (a filter word not understood, no exact match): the line under the header
    public internal(set) var notes: [String] = []
    @ObservationIgnored var exactMissed = false

    private init() {}

    /// The field's text, the one buffer.
    public var text: String { app.typed }

    /// The words the engine reads: the filters, then what is typed. `includingSender: false` is the candidates' reading.
    func engineQuery(includingSender: Bool) -> SearchQuery {
        SearchQuery([filters.words(includingSender: includingSender), app.typed].filter { !$0.isEmpty }.joined(separator: " "))
    }

    /// What a saved folder's rule says: every filter but the account (the rule language has no account), then the typed words.
    var ruleWords: String { engineQuery(includingSender: true).isEmpty ? "" : [filters.words(includingSender: true), app.typed.trimmingCharacters(in: .whitespaces)].filter { !$0.isEmpty }.joined(separator: " ") }

    /// The typed words the row marks and the open mail receives: ONE place for the expression (the row, the hand-over and the panes' preview all read it).
    var handOverTerms: [String] { SearchPhoneWords.handOverTerms(engineQuery(includingSender: true)) }
    /// The single words the row marks in its subject and sender (the phrase split at white space): the one place of this expression.
    var rowTerms: [String] { SearchPhoneWords.terms(engineQuery(includingSender: true)) }

    /// What THIS part draws over the list's lower end: its own filter strip while it is open (`SearchPhoneChips`, in the bar). The frame's offers line above the field is not
    /// counted here: the frame's own bar box already ends the list's safe area above it.
    var ownFoot: CGFloat { filtersOpen ? SearchPhoneMetrics.stripRoom : 0 }
    /// What this part draws OVER the list's lower end, the foot SearchRestLayout keeps rest elements clear of: nothing (ruling R13). The chips strip is the bar's
    /// inset UNDER the list, so the list already ends at the strip's top (device probe, closed Duo: list end 208, chips y 208); counting it again moved rest elements
    /// for a strip that does not cover them.
    var listCover: CGFloat { 0 }

    var isIdleInput: Bool { folderId == nil && filters.isEmpty && app.typed.trimmingCharacters(in: .whitespaces).isEmpty }

    // MARK: open and close

    /// Two panes with a mail on the right: the mail is the overlay's own, the search takes only the list half. Opening and leaving the search never write that
    /// overlay away (the router pops the mail when it turns nil).
    var mailBesideTheList: Bool { PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes && app.overlay != nil }

    /// Opens the screen. Coming back from a thread it opened keeps the field, the filters and the rows.
    @discardableResult
    public func open() -> Bool {
        let again = active; if !again {   // `again`: the layer drawn anew over a search already open (N1.3)
            hitCache = [:]; hitRowsCache = [:]; nameCache = [:]; hits = []; hitsFor = ""; awaiting = ""
            filters = SearchPhoneFilters(); menu = nil
            naming = false; name = ""; fieldSays = ""; savedAs = nil
            openedMessageId = nil; openedHitMessageId = nil; folderId = nil; folderName = ""
            resetField()
            commandPool = PalettePhoneCatalog.commandPool()
            app.typed = ""; seenText = ""
            results = []; everyResult = []; restOpen = false; stage = ""; candidates = []; notes = []; phase = .idle
            tailPending = false; domainOffers = []; holdSkeleton = false; answered = false; placeholderDue = false; waitingNewer = false
            SearchPhoneJob.openReads(self)   // Q1.5: the corpus kept from the last open; the labels, folders, recents and people land after the first frame
            subscribe()
            PhoneNavTrace.layer("search.active:148", active, true); active = true; SearchPhoneKeys.hand(); SearchTypedWatch.arm()   // K2.2: the text watched while active; N1.13: the keys handed at the open, then on each change
        }
        // The overlay is written away only when nothing of the stack stands on top of the search's own page; on two panes with a mail on the right the mail is the overlay's own
        // (it runs at every appear of the screen, so it never pops that mail). N1.3: on one pane a re-appear while the router has a mail on top writes neither word.
        if again, !PhonePanes.twoDrawn, PhoneRouter.shared.nav.top != .inbox { return true }; PhoneNavTrace.surface("search.open:152", app.surface, "iphone-search")   // N1.3: a re-appear over a mail writes no word; the trace before the two writes
        if !mailBesideTheList { app.overlay = nil }
        app.surface = "iphone-search"; PhoneActLog.mark(.openEnd)   // T6.1
        return true
    }

    /// Back to the inbox: the field empties and the rows go. The inbox's pill returns to rest.
    @discardableResult
    public func close() -> Bool {
        app.typed = ""; seenText = ""; folderId = nil; folderName = ""
        filters = SearchPhoneFilters(); menu = nil
        naming = false; name = ""; fieldSays = ""; savedAs = nil
        results = []; everyResult = []; restOpen = false; stage = ""; candidates = []; notes = []; phase = .idle
        tailPending = false; domainOffers = []; holdSkeleton = false; answered = false; placeholderDue = false; waitingNewer = false
        resetField()
        awaiting = ""
        PhoneNavTrace.layer("search.active:168", active, false); active = false; SearchPhoneKeys.hand("close"); SearchTypedWatch.end()   // K2.2; N1.17: no key set of a closed search
        InboxPhoneState.shared.searching = false; PhoneNavTrace.surface("search.close:169", app.surface, "iphone-inbox")   // the trace before the two writes
        if !mailBesideTheList { app.overlay = nil }      // two panes with a mail on the right: only the list half goes back to the list
        app.surface = "iphone-inbox"
        // the router learns it now, not on a view's later change (PhoneRootStack's onChange): until then its stack still says "searching", and its next
        // settle wrote the surface back to iphone-search (phone round 5: close-returns-to-inbox and palettephone's close landed on iphone-search)
        PhoneRouter.shared.searchChanged(active: false)
        return true
    }

    /// N1.13 (unit N1 round 5): the frame's key set as last handed (SearchPhoneKeys.hand), read by the frame's provider; written only when it changed.
    var handedKeys: PhoneKeySet?
    @ObservationIgnored var handedSig: [String] = []
}
