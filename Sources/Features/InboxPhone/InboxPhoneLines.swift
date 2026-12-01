import SwiftUI

/// The line beside the inbox's title and the tab strip, read by the screen and by the socket from one place. The inbox draws no sign-in line
/// (drawn on no board; an account that needs a sign-in shows on the accounts list, drawing 17, and its emblem's dashed ring).
@MainActor
enum InboxPhoneLines {
    /// The tab strip, ONE list for the header that draws it and the doors that press it (`iphone-inbox.tabs.<i>`): index i names one tab
    /// everywhere (the frame draws each segment with that index, root/frame fd7788937). The Mac's own strip (PinnedTabs), in m.tabIds' order.
    /// Unit M2.1: the category tabs belong to the inbox views. A mailbox's list (AppModel.mailbox: "a value ignores `tab`") and a smart folder's
    /// (both engines ignore the tab there: smart_folder_cmds.rs, FixtureCore) are lists of their own, with no strip. A label's list keeps it: the
    /// tab filters a label's rows (the store's tab test applies with a label).
    static func tabStrip(_ m: AppModel) -> [PinnedTab] { ownList(m) ? [] : InboxTabStrip.tabs(m) }   // unit I2.3: the kept value, read from the engine at a new key only

    /// A list of its own, not the inbox's: a mailbox or a smart folder is open. Two fields read, no engine read.
    static func ownList(_ m: AppModel) -> Bool { m.mailbox != nil || m.smartFolderId != nil }

    /// An empty list's words (unit M2.3). The inbox's: "All done", "Nothing waits for your reply." (drawing 14). A list of its own takes the
    /// Mac's line for an empty list, "Nothing in %@." (InboxList StateWords.swift, EmptyStateWords.make), named by the title the head draws;
    /// its title stays the Mac's "All done": the catalogue holds no other title for an empty mailbox (the lead's word, unit M2 notes).
    static func emptyWords(_ m: AppModel, title: String) -> (title: String, line: String) {
        ownList(m) ? (Words.text("All done"), Words.text("Nothing in %@.", title)) : (Words.text("All done"), Words.text("Nothing waits for your reply."))
    }

    /// The line beside the title; empty with no account (drawing 8c, g0.mjs:70: `ttl("All inboxes")`, no count).
    static func headerLine(_ m: AppModel) -> String { m.accountList.isEmpty ? "" : InboxPhoneState.shared.line(m) }

}

/// UNIT I2.3: the tab strip is a value the phone keeps, built again only at a new key: the tabs in order, their counts, the language and the names
/// the job read off the main thread at its last landing (ruling (a); a rename shows at the next landing). The body observes all four.
@MainActor
enum InboxTabStrip {
    private struct Key: Equatable { let ids: [String]; let counts: [String]; let language: String; let names: InboxTabFacts? }
    private static var key: Key?
    private static var kept: [PinnedTab] = []
    private static var facts: InboxTabFacts?
    /// PinnedTabs.all calls on the main thread since launch (served `inbox_tab_engine_reads`).
    private(set) static var engineReads = 0

    static func tabs(_ m: AppModel) -> [PinnedTab] {
        let _ = InboxTabNames.shared.revision   // observed: a landing of new names runs the body
        let k = Key(ids: m.tabIds, counts: m.counts.tabs.map { "\($0.tabId):\($0.unread):\($0.waiting)" }, language: Words.selected, names: facts)
        if k != key { key = k; kept = built(m) }
        return kept
    }

    /// At the counts' landing (PhoneFirstRows.landCounts).
    static func take(_ f: InboxTabFacts) { guard f != facts else { return }; facts = f; InboxTabNames.shared.revision &+= 1 }

    /// From the job's names when they cover every tab; else (before the first landing) the engine's reader, counted.
    private static func built(_ m: AppModel) -> [PinnedTab] {
        guard !m.tabIds.isEmpty else { return [] }
        if let f = facts, let tabs = f.tabs(m) { return tabs }
        engineReads &+= 1
        return PinnedTabs.all(m)
    }
}

/// Moved when the job's names differ: what the body observes of them.
@MainActor @Observable
final class InboxTabNames {
    static let shared = InboxTabNames()
    var revision = 0
}

/// The tab names, read off the main thread in the phone's job with PinnedTabs.all's own reads (PinnedTabs.swift:27-49, StateWords.swift:112-121).
struct InboxTabFacts: Equatable, Sendable {
    let ids: [String]
    let labels: [MailLabel]
    let kinds: [String: Bool]
    let viewNames: [String: String]
    let tabNames: [String: String]

    nonisolated static func read(_ core: WhooshCore, _ tabIds: [String]) -> InboxTabFacts {
        func value(_ path: String) -> String? {
            guard let raw = core.state(path: path) else { return nil }
            let t = raw.trimmingCharacters(in: CharacterSet(charactersIn: "\""))
            return t.isEmpty || t == "null" ? nil : t
        }
        var kinds: [String: Bool] = [:]
        if let raw = core.state(path: "inbox/tabs"), let data = raw.data(using: .utf8), let rows = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] {
            for r in rows { if let id = r["id"] as? String, let kind = r["kind"] as? String { kinds[id] = kind == "view" } }
        }
        var ids: [String] = [], views: [String: String] = [:], names: [String: String] = [:]
        for id in tabIds where !ids.contains(id) {
            ids.append(id)
            if let v = value("view/\(id)/name") { views[id] = v }
            if let n = value("split_tab/\(id)/name") { names[id] = n }
        }
        return InboxTabFacts(ids: ids, labels: core.pinnedLabels(), kinds: kinds, viewNames: views, tabNames: names)
    }

    /// PinnedTabs.all's rule (PinnedTabs.swift:30-38) on these names, held equal to it by framelook FL440; nil when a tab is not among them.
    @MainActor func tabs(_ m: AppModel) -> [PinnedTab]? {
        guard m.tabIds.allSatisfy(ids.contains) else { return nil }
        let byId = Dictionary(labels.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return m.tabIds.map { id in
            let c = m.counts.tabs.first { $0.tabId == id }
            let view = kinds[id] ?? (viewNames[id] != nil)
            let l = byId[id]
            let name = view ? Words.text(viewNames[id] ?? id) : l.map { $0.kind == .builtIn ? Words.text($0.name) : $0.name } ?? Words.text(tabNames[id] ?? id)
            return PinnedTab(id: id, name: name, unread: Int(c?.unread ?? 0), waiting: Int(c?.waiting ?? 0), isView: view)
        }
    }
}

/// The title's line, the Mailboxes ticks and the filter's pick: InboxPhoneState's own fields, kept here so that file stays under its line cap.
extension InboxPhoneState {
    /// The title while several accounts are ticked on Mailboxes. The lead's default of 19 Nov is option (a), "Inboxes"; THIS is the one line the
    /// owner's later choice changes: (b) `Words.text("All inboxes")`, (c) the ticked accounts' names (docs/lanes/inbox.md, Q-I1).
    static var severalTitle: String { Words.text("Inboxes") }

    /// The line under the title: the filter's; with several accounts ticked "3 of 30 shown" (screen 17's words); else "23 unread" (screen 9).
    public func line(_ m: AppModel) -> String {
        if let filter { return InboxPhoneFilterRead.line(m, filter, account: filterAccount) }
        if picked.count > 1 { return MailboxesScope.shown(picked.count, of: max(m.accountList.count, picked.count)) }
        // unit M2.2: a mailbox's or a smart folder's title stands alone, never with the inbox's unread count (the catalogue holds no words for
        // a mailbox's own count: Counts.mailboxes carries no defined meaning, counts.rs)
        if InboxPhoneLines.ownList(m) { return "" }
        let unread = Int(m.counts.tabs.first { $0.tabId == m.tab }?.unread ?? 0)
        // nothing unread: no line (drawing 14, g1.mjs:13 `ttl("All inboxes")` over the empty Needs Reply tab; drawing 9 "23 unread")
        return unread == 0 ? "" : Words.text("%lld unread", unread)
    }

    /// Applies the Mailboxes ticks: one account filters in the core, several narrow the list here.
    public func apply(_ m: AppModel) {
        m.accountFilter = picked.count == 1 ? picked.first : nil
        m.refresh()
    }

    /// Picks a filter from its menu (the same filter again clears it) and closes the menu. `account`: This account only's account.
    public func pick(_ f: InboxPhoneFilter?, account: String? = nil) {
        #if os(iOS)
        InboxPhoneFilterRead.shared.tapped(AppModel.shared)   // ST5 PD2b-2: the lines shown now stay until the filter's rows land
        #endif
        filter = filter == f ? nil : f
        filterAccount = filter == .thisAccount ? account : nil
        filterMenu = false
        #if os(iOS)
        if InboxPhoneFilterRead.jobQuery(AppModel.shared) != nil { PhoneFirstRows.ask(AppModel.shared) }   // the chip answered; the read is the job's
        #endif
    }
}

/// The list's head (unit M2.1). With tabs, the frame's PhoneHeader: the title line, then the strip. With none (a mailbox's or a smart folder's
/// list), the frame's title line alone, so no room is kept for a strip: PhoneHeader keeps its 40 tall strip frame even with no tab in it.
/// `failing` is drawn by PhoneHeader only; the inbox passes none (no board draws a sign-in line on the inbox, lead 20 Nov).
/// UNIT I2.2 (the lead's order of 29 Nov; unit I1: the head held the screen's `open` as a stored closure, so it ran at every run of the screen,
/// `tabs 9` at a mail's open on the opened Duo): THE HEAD IS A VALUE, its tabs comparable, drawn `.equatable()`; it runs when its words, tabs,
/// chosen tab, form or reserve change. The tab's act is resolved here, as S9.3 and S11 did.
struct InboxHeadTab: Equatable { let id: String; let title: String; let unread: Int }

struct InboxPhoneHead: View, Equatable {
    let title: String
    let syncWords: String
    let failing: String?
    let tabs: [InboxHeadTab]
    let current: String
    var tabsOnly = false
    var reserve: CGFloat = 0

    var body: some View {
        let _ = PhoneBodies.ran(.tabs)   // unit S9.5: this body's runs in the turn
        if tabs.isEmpty {
            if !tabsOnly { PhoneTitleLine(title: title, line: (syncWords, "iphone-inbox.line"), reserve: reserve).equatable() }
        } else {
            PhoneHeader(title: title, syncWords: syncWords, failing: failing, tabs: tabs.map { (id: $0.id, title: $0.title, unread: $0.unread) }, current: current, onTab: Self.open, tabsOnly: tabsOnly, reserve: reserve)
        }
    }

    /// A tab pressed (it was InboxPhoneScreen's `open`): the tab, the focus at its top, the rows read again.
    static func open(_ id: String) { let m = AppModel.shared; m.tab = id; m.focusIndex = 0; m.refresh() }
}
