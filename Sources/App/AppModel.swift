import Foundation
import Observation

/// The UI state the shell owns: which surface, which tab, which row has focus. Data comes from
/// the core only (`CoreHost.shared.core`); this model never holds a second copy of a count.
@MainActor @Observable
public final class AppModel {
    public static let shared = AppModel()

    public let host = CoreHost.shared
    public var core: WhooshCore { host.core }
    public var surface = "mac-main"
    public var tab = "primary"
    public var accountFilter: String?
    /// Which mailbox the list shows (sidebar click, G then a key). nil = the inbox with its tab strip; a value ignores `tab`
    /// (InboxQuery.mailbox, delta 9). Found 2026-11-09: the sidebar highlighted Starred, Drafts or Sent while the list kept
    /// the inbox rows, because nothing wrote this field.
    public var mailbox: Mailbox? { didSet { if mailbox != oldValue { focusIndex = 0; refresh() } } }
    /// Which saved smart folder the list shows (sidebar click). nil = none; a value shows that folder's results and ignores
    /// `tab` and `mailbox` (contract delta 14 adds InboxQuery.smart_folder_id; until then the list filters by the saved query).
    public var smartFolderId: String? { didSet { if smartFolderId != oldValue { focusIndex = 0; refresh() } } }
    /// The unpinned label the list is filtered by (sidebar click, `LabelFilter`, docs/PRD.md A107). nil = none. The core reads the rows by it
    /// (`InboxQuery.labelId`, on the All view), so the list holds every row the label carries, not one page of the All view filtered here.
    public var labelId: String? { didSet { if labelId != oldValue { focusIndex = 0; refresh() } } }
    public var overlay: String?
    /// the Settings window's page (⌘,); `shot mac-settings-…` moves it
    public var settingsPage = SurfaceSlot.macSettingsGeneral
    public var focusIndex = 0
    /// The shared text buffer of the fields that do not own their text (search, palette, the labels screen's names).
    /// A field that owns its text (the quick reply's draft) takes `type` itself (FeatureModule.typeText).
    public var typed = ""
    public var lastFailure: ActionFailed? { didSet { if lastFailure != nil { failures += 1 } } }
    /// Counts failed actions, so the key chain can tell "not mine" (pass on) from "tried and failed" (stop).
    public private(set) var failures = 0
    public private(set) var rows: [InboxRow] = []
    /// How many rows the list asks the core for. It starts at one page (LIST_PAGE_ROWS) and gains a page each time the owner nears the
    /// end of the rows it holds (`wantMoreRows`); another tab, account, mailbox, label or smart folder starts again at one page.
    /// Owner's store, 14 Nov 2026: a tab of 178 conversations showed 50, said "End of All", and Down stopped on the 50th.
    public private(set) var rowBudget = UInt32(WhooshConstants.LIST_PAGE_ROWS)
    @ObservationIgnored private var rowScope = ""
    public private(set) var counts = Counts(tabs: [], mailboxes: [:])
    /// Moves when a refresh changed the list's rows or the counts. A view that draws figures it reads from the core itself (a label's unread) reads this,
    /// so it is drawn again when the mail changes: the iPhone's labels pages. (The Mac sidebar is told one turn later, off the key's frame: `mailChanged`.)
    public private(set) var mailRevision = 0
    /// The core's accounts, read ONCE per refresh (the phone's inbox reads them from here, never per row: its emblems, its empty state with no
    /// account, This account only's name). Assigned only when they changed, as rows and counts are.
    public private(set) var accountList: [AccountSummary] = []
    public var launchMs: Double?
    /// Process start to the first presented frame, in ms: taken on the main queue's next turn after the first
    /// RootView appears (the frame the appearance produced has been handed over by then). `measure mac-main.first-frame`.
    public var firstFrameMs: Double?

    private init() {
        // The app draws its first frame from an empty model: the first read and the change subscription run in `settle()`, on the
        // main queue's turn after the first frame (RootView, AppLaunch). A unit test has no window and so no such turn: it keeps
        // the eager read, which is what its assertions were written against.
        if ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil { settle() }
        LaunchClock.trace("appmodel-init-end")
    }

    @ObservationIgnored private var settled = false

    /// The first read of the core and the list's subscription to the core's own changes (Sources/App/CoreChanges.swift). Once.
    /// The app runs it right after `firstFrameMs` is set, in the same main-queue turn and before any control verb can run
    /// (the socket opens after the turn is queued), so a drive never reads the empty first frame as the inbox.
    public func settle() {
        guard !settled else { return }
        settled = true
        #if os(iOS)
        // Unit A1.2: the phone's first read is a background job's (PhoneFirstRows); the kept rows drew at the root's appearance. A unit test keeps the eager read.
        if ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil { refreshNow() } else { PhoneFirstRows.start(self) }
        #else
        refresh()
        #endif
        LaunchClock.trace("settled-refresh-end")
        CoreChanges.shared.start(core: host.core)
        LaunchClock.trace("settled-changes-end")
    }

    public var tabIds: [String] { host.fixture?.tabIds ?? counts.tabs.map(\.tabId) }

    public var focusedMessageId: String? {
        rows.indices.contains(focusIndex) ? rows[focusIndex].messageId : nil
    }

    /// Results are on the list pane and have answered: the main window is about the selected result, not about an inbox row.
    var resultsShow: Bool {
        let s = SearchMacModel.shared
        return s.showsResults && !s.loading
    }

    /// The message the main window is about: the selected search result while results show, else the focused inbox row.
    /// The reader draws it and every action on "the mail" acts on it (docs/SPEC.md A138, docs/lanes/search-actions.md).
    public var shownMessageId: String? { shownRow?.messageId }

    /// The ONE lookup for "the mail the main window is about": the selected result's own row while results show (a result may not be
    /// among `rows`), else the focused inbox row. Reads what is already in memory; nil when nothing is selected.
    public var shownRow: InboxRow? {
        if resultsShow { return SearchMacModel.shared.selectedRow }
        return rows.indices.contains(focusIndex) ? rows[focusIndex] : nil
    }

    /// The row of a mail the main window may show, by its id (docs/SPEC.md A148): the shown row, else the inbox row, else, while the search is
    /// open, the result's own row (a result is often in no loaded inbox row: another tab, Sent, Archive, past the tab's first page). The reader
    /// builds its thread from this and never from `rows` alone. Reads memory only; nil when the window holds no row with that id.
    public func knownRow(_ messageId: String) -> InboxRow? {
        // The shown row, read WITHOUT `focusIndex` (perf-archive): with no results the shown row is `rows[focusIndex]`, the one row of `rows`
        // with this id, which the line below finds by id; so the reader pane, which builds its thread through here, no longer observes the
        // focus index and is not rebuilt by a passing J or K while ReaderFocus holds the shown mail.
        if resultsShow, let r = SearchMacModel.shared.selectedRow, r.messageId == messageId { return r }
        if let r = rows.first(where: { $0.messageId == messageId }) { return r }
        // the iPhone search's result (another tab, Sent, past the first page) is in no loaded row either: its own row opens its thread (item 9f990234)
        if let r = SearchPhoneModel.shared.everyResult.first(where: { $0.row.messageId == messageId })?.row { return r }
        let s = SearchMacModel.shared
        guard s.showsResults else { return nil }
        return s.results.first { $0.row.messageId == messageId }?.row
    }

    public func refresh() {
        #if os(iOS)
        if !PhoneFirstRows.now { PhoneFirstRows.ask(self); return }   // unit A2.1: the phone reads no store here; the synchronous read has its own name
        #endif
        // Assign only what changed: the core's own events (CoreChanges) call this often, and an equal value must not redraw the list.
        let t0 = InteractionProbe.phaseStart()
        let scope = "\(tab)|\(accountFilter ?? "")|\(labelId ?? "")|\(mailbox.map { String(describing: $0) } ?? "")|\(smartFolderId ?? "")"
        if scope != rowScope { rowScope = scope; rowBudget = UInt32(WhooshConstants.LIST_PAGE_ROWS) }
        let fresh = core.inboxRows(query: InboxQuery(tabId: tab, accountId: accountFilter, labelId: labelId, mailbox: mailbox, accountIds: [], filters: [], smartFolderId: smartFolderId), rows: rowBudget)
        var changed = false
        if fresh != rows { rows = fresh; changed = true }
        InteractionProbe.phaseEnd(.refreshInbox, t0)
        let t1 = InteractionProbe.phaseStart()
        let freshCounts = core.counts()
        if freshCounts != counts { counts = freshCounts; changed = true }
        InteractionProbe.phaseEnd(.refreshCounts, t1)
        let freshAccounts = core.accounts()
        if freshAccounts != accountList { accountList = freshAccounts }
        if changed { mailRevision &+= 1; SidebarState.shared.mailChanged() }   // the label counts follow the mail (they are read from the core untracked)
        if focusIndex >= rows.count { focusIndex = max(0, rows.count - 1) }
        AccountsSession.shared.followCore()   // Settings > Accounts follows an account the core gained or lost while it is open (event-driven: refresh is what the core's events call)
        #if os(iOS)
        PhoneFirstRows.refreshed(self)   // unit A1.3: an owner's act read the store here; the job's older read is dropped, the kept rows follow
        #endif
    }

    /// The owner is near the end of the rows the list holds (the focus, or a row scrolled into view): one more page. A list that holds
    /// fewer rows than it asked for holds everything, and nothing is read.
    public func wantMoreRows() {
        guard rows.count >= Int(rowBudget) else { return }
        rowBudget += UInt32(WhooshConstants.LIST_PAGE_ROWS)
        #if os(iOS)
        PhoneFirstRows.ask(self)   // A1r1.3: the phone's next page is the background job's; the list scrolls on and grows when it lands
        #else
        refresh()
        #endif
    }

    /// True when row `index` is among the last LIST_ROWS_AHEAD rows the list holds.
    public func nearListEnd(_ index: Int) -> Bool { index >= rows.count - Int(WhooshConstants.LIST_ROWS_AHEAD) }

    /// Runs one command; a failure is kept in words for the status line, never thrown at a view.
    @discardableResult
    public func perform(_ command: Command) -> Bool {
        do {
            if host.kind == .fixture, let reason = FixtureFaults.take(FixtureFaults.op(of: command)) {
                throw CoreError.Action(failure: ActionFailed(accountName: "Whoosh", reasonWords: reason, retryable: true))
            }
            PhoneRigDelay.wait()   // the test-only delay (docs/IPHONE-CONTRACT.md section 6): nothing without --rig-act-delay-ms in a test copy
            let t0 = InteractionProbe.phaseStart()
            _ = try core.run(command: command)
            InteractionProbe.phaseEnd(.engineRun, t0)
            lastFailure = nil
            #if os(iOS)
            PhoneFirstRows.acted(self, effect: PhoneActEffect.rows(after: command, in: rows, list: phoneActList))   // unit A3.1, A3.2, A3r1.1: drawn now, the truth by the job
            #else
            refresh()
            #endif
            let t1 = InteractionProbe.phaseStart()
            SearchMacModel.shared.acted(command)   // results show: a mail that left the mailbox leaves the results too
            InteractionProbe.phaseEnd(.searchActed, t1)
            return true
        } catch CoreError.Action(let failure) {
            lastFailure = failure
        } catch {
            lastFailure = ActionFailed(accountName: "Whoosh", reasonWords: "\(error)", retryable: false)
        }
        #if os(iOS)
        PhoneFirstRows.acted(self, effect: nil)   // unit A3.4: a refusal draws nothing; the job reads the truth
        #else
        refresh()
        #endif
        return false
    }

    public func moveFocus(_ delta: Int) -> Bool {
        guard !rows.isEmpty else { return false }
        focusIndex = min(max(0, focusIndex + delta), rows.count - 1)
        return true
    }

    public func focus(messageId: String) {
        if let i = rows.firstIndex(where: { $0.messageId == messageId }) { focusIndex = i }
    }

    public func onFocused(_ make: (String) -> Command) -> Bool {
        guard let id = shownMessageId else { return false }
        return perform(make(id))
    }

    public func switchTab(_ delta: Int) -> Bool {
        let ids = tabIds
        guard let i = ids.firstIndex(of: tab), !ids.isEmpty else { return false }
        tab = ids[(i + delta + ids.count) % ids.count]
        focusIndex = 0
        refresh()
        return true
    }

    /// The key path every key takes: the real keyboard and the socket verb `key` both call this.
    @discardableResult
    public func press(_ chord: String) -> Bool {
        let c = Self.normalise(chord)
        guard let action = Registrations.key(c) else { return false }
        return action(self)
    }

    /// "e" and "E" are the same key; named keys keep their name ("Enter", "Escape", "Shift+Tab", "⌘K").
    /// The list's hide-emblems toggle: UserDefaults `whoosh.list.showEmblems`, true when never set.
    public static var showEmblems: Bool {
        UserDefaults.standard.object(forKey: "whoosh.list.showEmblems") as? Bool ?? true
    }

    public static func normalise(_ chord: String) -> String {
        chord.count == 1 ? chord.uppercased() : chord
    }
}

#if os(iOS)
/// Unit A1: the phone's kept rows and the background job's landing (Sources/App/PhoneFirstRows.swift). Each assigns what `refresh()` assigns,
/// only when it differs, on the main thread; the Mac never runs these.
extension AppModel {
    /// The list's scope, the same words `refresh()` builds: tab, account filter, label, mailbox, smart folder.
    var phoneScope: String {
        "\(tab)|\(accountFilter ?? "")|\(labelId ?? "")|\(mailbox.map { String(describing: $0) } ?? "")|\(smartFolderId ?? "")"
    }

    /// Unit A3r1.1: the parts of the query the shown list answers (the parts of `rowScope`), for the act's drawn effect.
    var phoneActList: PhoneActList {
        PhoneActList(tab: tab, accountFilter: accountFilter, labelId: labelId, mailbox: mailbox, smartFolderId: smartFolderId)
    }

    /// The job's query and row budget, read on the main thread; another scope starts again at one page, as `refresh()` does.
    func phoneReadInputs() -> (InboxQuery, UInt32) {
        let scope = phoneScope
        if scope != rowScope { rowScope = scope; rowBudget = UInt32(WhooshConstants.LIST_PAGE_ROWS) }
        return (InboxQuery(tabId: tab, accountId: accountFilter, labelId: labelId, mailbox: mailbox, accountIds: [], filters: [], smartFolderId: smartFolderId), rowBudget)
    }

    /// A1.2, A1.4, A1r1.1: the kept rows and counts, drawn only into an empty list of the same scope; they are rows and counts like any other
    /// until the job's replace them.
    func takeKept(_ kept: [InboxRow], counts keptCounts: Counts?, accounts keptAccounts: [AccountSummary]) -> Bool {
        guard rows.isEmpty, !kept.isEmpty else { return false }
        _ = phoneReadInputs()
        rows = kept
        if let keptCounts { counts = keptCounts }
        if accountList.isEmpty { accountList = keptAccounts }   // unit A2: the list shows no row while it lists no account (InboxPhoneState.rows)
        mailRevision &+= 1
        return true
    }

    /// A1.2, A1r1.2: the job's rows and accounts (its first landing), assigned as `refreshKeepingFocus()` assigns a refresh: each value only when
    /// it differs, the focus kept on its mail.
    func takeRows(_ fresh: [InboxRow], _ freshAccounts: [AccountSummary]) {
        let kept = focusedMessageId
        var changed = false
        if fresh != rows { rows = fresh; changed = true }
        if freshAccounts != accountList { accountList = freshAccounts }
        if changed { mailRevision &+= 1; SidebarState.shared.mailChanged() }
        if focusIndex >= rows.count { focusIndex = max(0, rows.count - 1) }
        if let kept, focusedMessageId != kept { focus(messageId: kept) }
        AccountsSession.shared.followCore()
        PhoneFirstRows.shown(self)
    }

    /// A2.1: today's synchronous read, by its own name: perform's two lines, a unit test's settle, and the four callers that need the landing
    /// (PhoneRouter.notificationTapped, PhoneMailDoor, SearchPhoneActs' result, `fixture load`). Counted in PhoneFirstRows.mainReads.
    func refreshNow() { PhoneFirstRows.readNow { refresh() } }

    /// A2.2: a change of scope draws at once the page last landed for it, else nothing (and no empty words until its first landing);
    /// never the rows of the scope before.
    func phoneEnterScope() {
        let scope = phoneScope
        guard scope != rowScope else { return }
        rowScope = scope; rowBudget = UInt32(WhooshConstants.LIST_PAGE_ROWS)
        let page = PhoneFirstRows.page(for: scope)
        let next = page ?? []
        if next != rows { rows = next; mailRevision &+= 1 }
        if focusIndex >= rows.count { focusIndex = max(0, rows.count - 1) }
        PhoneFirstRows.enteredScope(kept: page != nil)
    }

    /// Unit A3.2: an act's effect drawn in its own turn, from the row alone (PhoneActEffect); the store's truth lands after, by the job.
    /// An equal drawing writes nothing; the focus is kept in the list, as `refresh()` keeps it.
    func drawActEffect(_ next: [InboxRow]) {
        guard next != rows else { return }
        rows = next
        mailRevision &+= 1; SidebarState.shared.mailChanged()
        if focusIndex >= rows.count { focusIndex = max(0, rows.count - 1) }
    }

    /// A1r1.2: the job's counts (its second landing), assigned only when they differ.
    func takeCounts(_ freshCounts: Counts) {
        guard freshCounts != counts else { return }
        counts = freshCounts
        mailRevision &+= 1; SidebarState.shared.mailChanged()
        PhoneFirstRows.shown(self)
    }
}
#endif

#if os(iOS)
/// UNIT A3r1.1: the list an act's effect is drawn into, as its query names it (AppModel.refresh's query: tab, account filter, label, mailbox,
/// smart folder).
struct PhoneActList {
    let tab: String
    let accountFilter: String?
    let labelId: String?
    let mailbox: Mailbox?
    let smartFolderId: String?
}

/// UNIT A3.2, A3r1.1 (the lead's orders of 27 Nov 12:3x and 12:4x; the owner): what an act that went through does
/// to the shown rows, one pure function of the command, the rows and the list they answer: what the STORE's list holds after the command, in
/// BOTH engines (the Rust store's and the test engine's; the table in _captures/acts-at-once/notes.md, round 1), else nil: nothing is drawn and
/// the job's landing brings it. A wrong drawing is worse than a late one.
/// - A tab's list (a view, a split tab, a pinned label: `mailbox` and the smart folder nil): the Rust store lists the inbox's mail only
///   (read.rs `VISIBLE`: INBOX, not archived, not muted, not snoozed), the test engine the mail not `gone` (archived, deleted, snoozed, muted,
///   spam). So archive, markSpam, snooze, deleteMessage take the GIVEN mail out. The rest of its conversation (the Rust store widens these
///   commands, the test engine does not) is the landing's.
/// - A mailbox of Mailboxes (Archive, All Mail, Pinned, Snoozed, Spam...) keeps or gains mail by its own rule: a leaving command draws nothing.
/// - A smart folder is a saved search, its rule over any fact: nothing is drawn there.
/// - Marks: read turns `unread` (the given mail: the Rust store's widening to the conversation is the landing's); open turns it only when ONE
///   shown row holds the thread (the command carries the thread id alone, no account; the test engine reads one mail of the thread); pin turns
///   `pinned` in place, except in the Pinned mailbox (an unpinned mail leaves it) and under an account filter for a row of another account (only
///   the test engine shows such a pinned row); moveToAccount turns the account, and under another account's filter the mail leaves (a pinned row
///   excepted: the test engine keeps it). A label draws nothing: the test engine files a built-in label as the mail's tab and gives no label name,
///   the Rust store adds the assignment and keeps the tab.
enum PhoneActEffect {
    static func rows(after command: Command, in rows: [InboxRow], list: PhoneActList) -> [InboxRow]? {
        if list.smartFolderId != nil { return nil }
        let tabList = list.mailbox == nil
        func marked(_ ids: Set<String>, _ change: (inout InboxRow) -> Void) -> [InboxRow] {
            rows.map { r in var r = r; if ids.contains(r.messageId) { change(&r) }; return r }
        }
        switch command {
        case .archive(let ids), .markSpam(let ids):
            guard tabList else { return nil }
            let gone = Set(ids)
            return rows.filter { !gone.contains($0.messageId) }
        case .snooze(let ids, _):
            guard tabList else { return nil }
            let gone = Set(ids)
            return rows.filter { !gone.contains($0.messageId) }
        case .deleteMessage(let id):
            guard tabList else { return nil }
            return rows.filter { $0.messageId != id }
        case .markRead(let ids, let read):
            return marked(Set(ids)) { $0.unread = !read }
        case .openThread(let thread):
            let hit = rows.filter { $0.threadId == thread }
            guard hit.count == 1 else { return nil }
            return rows.map { r in var r = r; if r.threadId == thread { r.unread = false }; return r }
        case .pin(let id, let pinned):
            if list.mailbox == .pinned { return nil }
            if let filter = list.accountFilter, rows.contains(where: { $0.messageId == id && $0.accountId != filter }) { return nil }
            return marked([id]) { $0.pinned = pinned }
        case .moveToAccount(let ids, let account):
            guard tabList else { return nil }
            let moved = Set(ids)
            guard let filter = list.accountFilter, filter != account else { return marked(moved) { $0.accountId = account } }
            if rows.contains(where: { moved.contains($0.messageId) && $0.pinned }) { return nil }
            return rows.filter { !moved.contains($0.messageId) }
        default:
            return nil
        }
    }
}
#endif
