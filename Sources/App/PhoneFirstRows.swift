#if os(iOS)
import Foundation
import Observation
import UIKit

/// UNIT A1 (the lead's order of 27 Nov; the owner's phone, build a5536493e: `list=2940`, one main turn of 2,720 ms with an 820 ms read of the
/// rows and 1,747 ms waited for the counts; the owner). The phone's
/// list draws AT ONCE from the rows it kept at its last run, and the store is read in a background job:
/// - KEPT ROWS (A1.1): one file in the store's own folder (so it goes with the store, and takes the protection the store's file takes: the
///   folder's default, neither sets one), one page of the list with the scope it belongs to (tab, account filter, label, mailbox, smart
///   folder) and a format version; written off the main thread when the shown rows changed, at most once every `writeGap` seconds, and when
///   the app goes to the background; read once, at the root's first appearance. Another scope, an unreadable file or another version: no
///   kept rows (the list starts as before).
/// - THE JOB (A1.2, A1.3): `core.inboxRows`, `core.counts()` and `core.accounts()` read on a background queue, one read at a time; a change
///   that lands while a read runs asks exactly ONE more read (never a queue). The results are assigned on the main thread, each only when it
///   differs, and dropped when an owner's own refresh ran in between (it read later).
/// - ROUND 1 (the lead's order, 27 Nov 09:3x): the kept file holds the counts too, drawn with the rows (A1r1.1); the job lands the rows
///   with the accounts BEFORE it reads the counts, which land second, the job one read over both landings (A1r1.2); more rows while
///   scrolling are the job's (AppModel.wantMoreRows, A1r1.3).
/// - UNIT A2 (the lead's order, 27 Nov 10:2x): `refresh()` on the phone asks this job (AppModel.refresh's phone line); the synchronous read
///   is `refreshNow()`, counted in `mainReads`. A change of scope draws at once the page last landed for that scope (`pages`, the last 8,
///   in memory), else nothing and no empty words until its first landing (PhoneListFacts.rowsKnown); a landing of another scope is kept for
///   its scope and not assigned. The job reads the sync states with the accounts for the inbox's body (PhoneListFacts.syncStates). A test
///   copy's socket waits for the job's rest before each verb (PhoneJobIdle). The kept file holds the accounts too (version 3): without them
///   the phone's list showed no kept row (InboxPhoneState.rows answers nothing while the model lists no account).
/// - PRIVATE DATA (A1.5): the rows of an account the accounts read no longer lists are never written nor kept in memory, and a lost account
///   writes at once; nothing of the file reaches a log.
@MainActor
enum PhoneFirstRows {
    static let version = 3
    static let writeGap: TimeInterval = 5
    static let pagesKept = 8
    /// Moves at each refresh that read the store on the main thread (an owner's act): a job's read that began before it is dropped.
    private(set) static var gen = 0
    /// A2.1: true only while `refreshNow()` runs `refresh()`'s synchronous body.
    private(set) static var now = false
    /// A2.7 facts: reads the job began, synchronous reads on the main thread, 1 when the last change of scope drew a kept page.
    private(set) static var jobReads = 0
    private(set) static var mainReads = 0
    private(set) static var scopeKept = 0
    private static var running = false
    private static var again = false
    private static var dirty = false
    private static var lastWriteAt = Date.distantPast
    private static var lastIds: Set<String> = []
    /// A2r1.3: one write waits for the gap's end.
    private static var writeScheduled = false
    /// Between the rows' landing and the counts': the model's counts are the job's previous ones.
    private static var countsPending = false
    private static var tried = false
    private static var observers: [NSObjectProtocol] = []
    /// A2.2: the page last landed for each of the last `pagesKept` scopes, the newest last.
    private static var pages: [(scope: String, rows: [InboxRow])] = []
    /// A2.4: what waits for the next read's landing, and what the read in flight lands for.
    private static var waiting: [() -> Void] = []
    private static var landing: [() -> Void] = []
    private static let reads = DispatchQueue(label: "whoosh.phone-first-rows.read", qos: .userInitiated)
    private static let writes = DispatchQueue(label: "whoosh.phone-first-rows.write", qos: .utility)

    static var file: URL {
        CorePlace.current(env: ProcessInfo.processInfo.environment).dataDir.appendingPathComponent("phone-first-rows.json", isDirectory: false)
    }

    /// A1.1, A1.2: at the root's first appearance, before the first frame: the kept rows of the launch's scope, if any.
    static func drawKept(_ m: AppModel) {
        guard !tried else { return }   // the root appears again when the scene moves (a Duo): the file is read once
        tried = true; PhoneBodies.startMark(.keptBegin); defer { PhoneBodies.startMark(.keptEnd) }   // L2.2: kept_begin, kept_end
        install()
        guard let data = try? Data(contentsOf: file), let kept = try? JSONDecoder().decode(KeptFile.self, from: data),
              kept.version == version, kept.scope == m.phoneScope else { return }
        let rows = kept.rows.map(\.row)
        guard !rows.isEmpty, m.takeKept(rows, counts: kept.counts?.value, accounts: (kept.accounts ?? []).map(\.value)) else { return }
        PhoneListFacts.shared.rowsKnown = true
        PhoneActLog.rowsSource = "kept"
        PhoneActLog.markKept(rows.count, counts: kept.counts != nil)
    }

    /// A1.2, A1.3: from settle(): the core's changes go through the job (CoreChanges' window still coalesces them), and the first read starts.
    static func start(_ m: AppModel) {
        CoreChanges.shared.refresh = { PhoneFirstRows.ask(AppModel.shared) }
        ask(m)
    }

    /// A2.1: the synchronous read (`refreshNow()`), counted.
    static func readNow(_ body: () -> Void) {
        mainReads &+= 1; PhoneStartMarks.turnReads &+= 1   // S1: the stall line's rd=
        now = true
        defer { now = false }
        body()
    }

    /// One read of the store in the background job; a change that lands while one runs asks exactly one more. The rows land first (fresh=),
    /// then the counts are read and land second; the job ends there. A change of scope draws its kept page first (A2.2), whatever the job does.
    static func ask(_ m: AppModel, landed: (() -> Void)? = nil) {
        m.phoneEnterScope()
        if let landed { waiting.append(landed) }
        if running { again = true; return }
        running = true; again = false
        jobReads &+= 1
        PhoneJobIdle.shared.set(busy: true)
        landing = waiting; waiting = []
        let (query, budget) = m.phoneReadInputs()
        let core = m.core, asked = gen, scope = m.phoneScope, tabIds = m.tabIds, fq = InboxPhoneFilterRead.jobQuery(m)   // ST5 PD2b: the filter's query; I2.3 (a): the strip's tabs, whose names the job reads below
        reads.async {
            PhoneRigDelay.wait()   // unit A2r1.1: a test copy's --rig-act-delay-ms holds the read back as it holds an act; nothing elsewhere
            let accounts = core.accounts()
            let states = core.syncStates()
            let rows = core.inboxRows(query: query, rows: budget); let frows = fq.map { core.inboxRows(query: $0.query, rows: budget) }; DispatchQueue.main.async { MainActor.assumeIsolated { InboxPhoneFilterRead.landed(frows, fq) } }   // ST5 PD2b: the filter's rows, landed before the list's
            DispatchQueue.main.async { MainActor.assumeIsolated { landRows(rows, accounts, states, asked, scope) } }
            let counts = core.counts()
            let tabs = InboxTabFacts.read(core, tabIds + counts.tabs.map(\.tabId)); DispatchQueue.main.async { MainActor.assumeIsolated { landCounts(counts, asked, tabs) } }   // I2.3 (a): the tab names, off the main thread
        }
    }

    /// A2.3: the rows are kept for the scope they were read for, and assigned only while that scope is still the model's.
    private static func landRows(_ rows: [InboxRow], _ accounts: [AccountSummary], _ states: [SyncState], _ asked: Int, _ scope: String) {
        countsPending = true; PhoneBodies.startMark(.land); landing += PhoneStartDiff.landed(AppModel.shared); PhoneStartMarks.turnLands &+= 1   // L2.2: land; ST3: the start's diff (PhoneStartDiff); ST5 PD1: land=
        let m = AppModel.shared
        keep(scope, rows, accounts)
        PhoneListFacts.shared.take(states)
        // unit A2r1.2: from this landing the list's lines are the store's (rowsSource "fresh")
        if asked == gen, scope == m.phoneScope { m.takeRows(rows, accounts); PhoneListFacts.shared.rowsKnown = true; PhoneActLog.rowsSource = "fresh" }
        PhoneActLog.markFresh()
        let waiting = landing
        landing = []
        for f in waiting { f() }
    }

    private static func landCounts(_ counts: Counts, _ asked: Int, _ tabs: InboxTabFacts) {
        running = false; PhoneStartMarks.turnLands &+= 1   // ST5 PD1: land=
        countsPending = false
        let m = AppModel.shared
        if asked == gen { m.takeCounts(counts); InboxTabStrip.take(tabs) }
        if again { ask(m) } else { PhoneJobIdle.shared.set(busy: false) }
    }

    /// Unit A3.7: acts whose effect was drawn in their own turn, and acts that drew nothing and waited for the landing (served on iphone-frame.loop).
    private(set) static var actEffects = 0
    private(set) static var actWaits = 0

    /// UNIT A3.1, A3.3 (AppModel.perform's phone lines): the command ran; its effect (PhoneActEffect, nil: none, or a refusal) is drawn now, a
    /// job's read begun before the act is dropped (the counter `refreshed` moves), and the job reads the store's truth after the act.
    static func acted(_ m: AppModel, effect: [InboxRow]?) {
        gen &+= 1   // unit A3.3
        if let effect { m.drawActEffect(effect); actEffects &+= 1; shown(m) } else { actWaits &+= 1 }
        ask(m)
    }

    /// AppModel.refresh()'s phone line on the synchronous read: a job's read begun before it is older; the page is kept for its scope.
    static func refreshed(_ m: AppModel) {
        gen &+= 1
        keep(m.phoneScope, m.rows, m.accountList)
        PhoneListFacts.shared.rowsKnown = true
        PhoneActLog.rowsSource = "fresh"
        shown(m)
    }

    /// A2.2: a change of scope; `kept` when its page was drawn.
    static func enteredScope(kept: Bool) {
        scopeKept = kept ? 1 : 0
        PhoneListFacts.shared.rowsKnown = kept
    }

    /// A2.2: the page last landed for `scope`, nil when none is kept.
    static func page(for scope: String) -> [InboxRow]? { pages.last { $0.scope == scope }?.rows }

    /// A2.2, A1.5: one page per scope, the last `pagesKept` scopes; the rows of an account the accounts read no longer lists leave every page.
    private static func keep(_ scope: String, _ rows: [InboxRow], _ accounts: [AccountSummary]) {
        let ids = Set(accounts.map(\.id))
        pages.removeAll { $0.scope == scope }
        pages = pages.map { (scope: $0.scope, rows: $0.rows.filter { ids.contains($0.accountId) }) }
        pages.append((scope: scope, rows: Array(rows.prefix(Int(WhooshConstants.LIST_PAGE_ROWS)).filter { ids.contains($0.accountId) })))
        if pages.count > pagesKept { pages.removeFirst(pages.count - pagesKept) }
    }

    /// The shown rows may have changed: the kept file follows, at most once every `writeGap` seconds, at once when an account was lost.
    static func shown(_ m: AppModel) {
        dirty = true
        let lost = !lastIds.isSubset(of: Set(m.accountList.map(\.id)))
        let left = writeGap - Date().timeIntervalSince(lastWriteAt)
        if lost || left <= 0 {
            write(m)
        } else if !writeScheduled {
            // unit A2r1.3: a change inside the gap is written at its end, ONE write however many changes come (a device: a refresh 2 s after a
            // write left the file stale until the next change)
            writeScheduled = true
            DispatchQueue.main.asyncAfter(deadline: .now() + left) { MainActor.assumeIsolated { writeScheduled = false; write(AppModel.shared) } }
        }
    }

    /// The page as shown, encoded and written off the main thread; the rows of an account the core no longer lists are left out.
    static func write(_ m: AppModel) {
        guard dirty else { return }
        dirty = false; lastWriteAt = Date()
        let ids = Set(m.accountList.map(\.id))
        let lastLost = lastIds.subtracting(ids)
        lastIds = ids
        let page = m.rows.prefix(Int(WhooshConstants.LIST_PAGE_ROWS)).filter { ids.contains($0.accountId) }
        // A1r1.1, A1.5: an account lost while the counts are still the job's previous ones: no counts kept (they may hold its mail); no counts
        // read yet (the model's first, empty value): none kept either, so a start never draws zeros as kept counts
        let keptCounts = (countsPending && !lastLost.isEmpty) || m.counts.tabs.isEmpty ? nil : KeptCounts(m.counts)
        let kept = KeptFile(version: version, scope: m.phoneScope, rows: page.map { KeptRow($0) }, counts: keptCounts,
                            accounts: m.accountList.map { KeptAccount($0) })
        let url = file
        writes.async {
            guard let data = try? JSONEncoder().encode(kept) else { return }
            try? data.write(to: url, options: .atomic)
        }
    }

    /// The app going to the background writes a page not yet written; a test copy's fixture reset removes the file (its store is reset).
    private static func install() {
        guard observers.isEmpty else { return }
        observers.append(NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { write(AppModel.shared) }
        })
        observers.append(NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { let url = file; dirty = false; pages = []; writes.async { try? FileManager.default.removeItem(at: url) } }
        })
    }

    struct KeptFile: Codable, Sendable {
        var version: Int
        var scope: String
        var rows: [KeptRow]
        var counts: KeptCounts?
        var accounts: [KeptAccount]?
    }

    /// The counts as the model held them when the page was written: every tab's unread and waiting, and the mailboxes' figures.
    struct KeptCounts: Codable, Sendable {
        var tabs: [KeptTab]
        var mailboxes: [String: UInt32]

        struct KeptTab: Codable, Sendable { var tabId: String; var unread, waiting: UInt32 }

        init(_ c: Counts) {
            tabs = c.tabs.map { KeptTab(tabId: $0.tabId, unread: $0.unread, waiting: $0.waiting) }
            mailboxes = c.mailboxes
        }

        var value: Counts { Counts(tabs: tabs.map { TabCounts(tabId: $0.tabId, unread: $0.unread, waiting: $0.waiting) }, mailboxes: mailboxes) }
    }

    /// A2 (version 3): an account as the list shows it (its name, address, colour, icon and unread); its health and backfill are left to the
    /// job's first landing.
    struct KeptAccount: Codable, Sendable {
        var id, name, address, provider, colour, signature: String
        var iconId, group, iconFile: String?
        var unread: UInt32
        var paused: Bool

        init(_ a: AccountSummary) {
            id = a.id; name = a.name; address = a.address; colour = a.colour; signature = a.signature
            iconId = a.iconId; group = a.group; iconFile = a.iconFile; unread = a.unread; paused = a.paused
            switch a.provider {
            case .google: provider = "google"
            case .microsoft: provider = "microsoft"
            case .icloud: provider = "icloud"
            case .fastmail: provider = "fastmail"
            case .imap: provider = "imap"
            }
        }

        var value: AccountSummary {
            let kind: MailProvider
            switch provider {
            case "google": kind = .google
            case "microsoft": kind = .microsoft
            case "icloud": kind = .icloud
            case "fastmail": kind = .fastmail
            default: kind = .imap
            }
            return AccountSummary(id: id, name: name, address: address, provider: kind, colour: colour, iconId: iconId, unread: unread, health: nil,
                                  group: group, paused: paused, backfill: nil, signature: signature, iconFile: iconFile)
        }
    }

    /// One row as the list shows it (the core's InboxRow, its `decidedBy` as a word).
    struct KeptRow: Codable, Sendable {
        var messageId, threadId, accountId, senderName, subject, preview, senderAddress: String
        var receivedAtMs: Int64
        var unread, pinned, reminderFired: Bool
        var labelNames: [String]
        var attachmentCount, threadCount: UInt32
        var decidedBy: String?

        init(_ r: InboxRow) {
            messageId = r.messageId; threadId = r.threadId; accountId = r.accountId; senderName = r.senderName; subject = r.subject
            preview = r.preview; senderAddress = r.senderAddress; receivedAtMs = r.receivedAtMs; unread = r.unread; pinned = r.pinned
            reminderFired = r.reminderFired; labelNames = r.labelNames; attachmentCount = r.attachmentCount; threadCount = r.threadCount
            switch r.decidedBy {
            case .rule(let id)?: decidedBy = "rule:" + id
            case .model(let name)?: decidedBy = "model:" + name
            case .laya?: decidedBy = "laya"
            case .jev?: decidedBy = "jev"
            case .owner?: decidedBy = "owner"
            case .default?: decidedBy = "default"
            case .apple?: decidedBy = "apple"
            case nil: decidedBy = nil
            }
        }

        var row: InboxRow {
            let by: DecidedBy?
            switch decidedBy {
            case let w? where w.hasPrefix("rule:"): by = .rule(ruleId: String(w.dropFirst(5)))
            case let w? where w.hasPrefix("model:"): by = .model(model: String(w.dropFirst(6)))
            case "laya"?: by = .laya
            case "jev"?: by = .jev
            case "owner"?: by = .owner
            case "default"?: by = .default
            case "apple"?: by = .apple
            default: by = nil
            }
            return InboxRow(messageId: messageId, threadId: threadId, accountId: accountId, senderName: senderName, subject: subject, preview: preview,
                            receivedAtMs: receivedAtMs, unread: unread, pinned: pinned, labelNames: labelNames, attachmentCount: attachmentCount,
                            threadCount: threadCount, senderAddress: senderAddress, decidedBy: by, reminderFired: reminderFired)
        }
    }
}

/// UNIT A2.2, A2.5: what the inbox's body reads of the job, observed: whether the rows of the scope on screen are known (no empty words
/// before), and the sync states the job read with the accounts (the sync line, the tiles' sign-in mark, the offline line).
@MainActor @Observable
final class PhoneListFacts {
    static let shared = PhoneListFacts()
    var rowsKnown = false
    private(set) var syncStates: [SyncState] = []

    func take(_ states: [SyncState]) { if states != syncStates { syncStates = states } }
}

/// UNIT A2.6: the job's rest, read by a test copy's socket thread before each verb (Verbs.swift, ControlBootstrap). Busy from the launch until
/// the first read's end, and while a read runs or one more is asked.
final class PhoneJobIdle: @unchecked Sendable {
    static let shared = PhoneJobIdle()
    private let cond = NSCondition()
    private var busy = true
    /// UNIT Q1.6: the search's job (SearchPhoneJob) runs a read or a build.
    private var searchBusy = false

    func set(busy b: Bool) {
        cond.lock()
        busy = b
        if !b { cond.broadcast() }
        cond.unlock()
    }

    func setSearch(busy b: Bool) {
        cond.lock()
        searchBusy = b
        if !b { cond.broadcast() }
        cond.unlock()
    }

    var idle: Bool {
        cond.lock()
        defer { cond.unlock() }
        return !busy && !searchBusy
    }

    /// nil once the job rests within `seconds`; else the refusal's words, which name the wait.
    func wait(seconds: Double) -> String? {
        let end = Date().addingTimeInterval(seconds)
        // Q1.6: the main queue's waiting turns run first (a typed letter's watch and its search start one or two turns after the text's write), so the
        // job they ask is marked busy before the wait reads it
        if !Thread.isMainThread { for _ in 0..<3 { DispatchQueue.main.sync {} } }
        cond.lock()
        defer { cond.unlock() }
        while busy || searchBusy {
            if !cond.wait(until: end) {
                return busy ? "the list's background read did not rest within \(Int(seconds)) s: the verb was not run (PhoneJobIdle)" : nil
            }
        }
        return nil
    }
}
#endif
