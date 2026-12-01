import Foundation

/// The filter's read: the engine's own query for every filter it gives (InboxPhoneFilter), read from the local store (no read waits on the
/// network), kept once per list change (AppModel.mailRevision) so the screen and the socket read the same rows without a second read.
@MainActor
final class InboxPhoneFilterRead {
    static let shared = InboxPhoneFilterRead()
    private var kept: (key: String, rows: [InboxRow])?

    private init() {}

    /// The rows the list shows under `filter`; `scoped` is the list without it (the With files filter keeps from those).
    #if os(iOS)
    /// ST5 PD2b, PD2b-2 (the lead's orders of 29 Nov; the owner's rules: no screen path waits on a store read; a tap answers at once): the
    /// phone reads the filter's rows in the list's job (PhoneFirstRows.ask, reads.async), never here. The tap turns the filter on in its own
    /// turn (pick); the LINES change at the landing. Until then the lines held at the tap stay (the unfiltered ones when no filter was on, the
    /// filtered ones when one was), else the last filtered rows (a filter already on whose scope moved), else the loaded rows: never an empty
    /// set of its own.
    private var held: [InboxRow]?

    func rows(_ m: AppModel, _ filter: InboxPhoneFilter, account frozen: String?, picked: Set<String>, scoped: [InboxRow]) -> [InboxRow] {
        if filter == .files { return scoped.filter { $0.attachmentCount > 0 } }
        if filter == .thisAccount && frozen == nil { return scoped }   // never drawn so: the menu offers the row only with an account
        if let kept, kept.key == Self.key(m, filter, frozen, picked) { return kept.rows }   // landed for what is on now
        return held ?? kept?.rows ?? scoped
    }

    /// pick, before the choice changes: the lines shown in this turn are held until the landing.
    func tapped(_ m: AppModel) { held = InboxPhoneState.shared.rows(m) }

    /// What a read was asked for: the filter, the list's scope, the accounts.
    static func key(_ m: AppModel, _ filter: InboxPhoneFilter, _ frozen: String?, _ picked: Set<String>) -> String {
        let account = filter == .thisAccount ? frozen : nil
        let accounts = account.map { [$0] } ?? (picked.count > 1 ? picked.sorted() : [])
        return [filter.rawValue, m.tab, m.accountFilter ?? "", m.labelId ?? "", m.smartFolderId ?? "",
                String(describing: m.mailbox), accounts.joined(separator: ",")].joined(separator: "|")
    }

    /// Main, at the job's ask: the query of the filter on when it needs the store; nil otherwise.
    static func jobQuery(_ m: AppModel) -> (key: String, query: InboxQuery, account: String?)? {
        let s = InboxPhoneState.shared
        guard let filter = s.filter, filter != .files, !(filter == .thisAccount && s.filterAccount == nil) else { return nil }
        let account = filter == .thisAccount ? s.filterAccount : nil
        let accounts = account.map { [$0] } ?? (s.picked.count > 1 ? s.picked.sorted() : [])
        let query = InboxQuery(tabId: m.tab, accountId: account == nil ? m.accountFilter : nil, labelId: m.labelId,
                               mailbox: filter.engineMailbox ?? m.mailbox, accountIds: accounts,
                               filters: filter.engineFilter.map { [$0] } ?? [], smartFolderId: m.smartFolderId)
        return (key(m, filter, s.filterAccount, s.picked), query, account)
    }

    /// Main, the job's landing (before the list's own, PhoneFirstRows.ask): the rows kept when they answer the filter still on; the held lines
    /// dropped. It never turns a filter on: a choice taken back before the landing leaves nothing to answer, and the landing changes nothing.
    static func landed(_ read: [InboxRow]?, _ asked: (key: String, query: InboxQuery, account: String?)?) {
        guard let read, let asked, let now = jobQuery(AppModel.shared), now.key == asked.key else { return }
        shared.kept = (asked.key, asked.account.map { a in read.filter { $0.accountId == a } } ?? read)
        shared.held = nil
    }
    #else
    func rows(_ m: AppModel, _ filter: InboxPhoneFilter, account frozen: String?, picked: Set<String>, scoped: [InboxRow]) -> [InboxRow] {
        if filter == .files { return scoped.filter { $0.attachmentCount > 0 } }
        if filter == .thisAccount && frozen == nil { return scoped }   // never drawn so: the menu offers the row only with an account
        let account = filter == .thisAccount ? frozen : nil
        let accounts = account.map { [$0] } ?? (picked.count > 1 ? picked.sorted() : [])
        let key = [filter.rawValue, m.tab, String(m.mailRevision), m.accountFilter ?? "", m.labelId ?? "", m.smartFolderId ?? "",
                   String(describing: m.mailbox), accounts.joined(separator: ",")].joined(separator: "|")
        if let kept, kept.key == key { return kept.rows }
        let query = InboxQuery(tabId: m.tab, accountId: account == nil ? m.accountFilter : nil, labelId: m.labelId,
                               mailbox: filter.engineMailbox ?? m.mailbox, accountIds: accounts,
                               filters: filter.engineFilter.map { [$0] } ?? [], smartFolderId: m.smartFolderId)
        // The engine keeps a pinned row through an account filter (FixtureCore.inboxRows `passes`: pinned rows ignore the account set). This
        // account only keeps that account's mail and nothing else (lead's ruling of 19 Nov): the other accounts' pinned rows are left out here.
        let read = m.core.inboxRows(query: query, rows: m.rowBudget)
        let rows = account.map { a in read.filter { $0.accountId == a } } ?? read
        kept = (key, rows)
        return rows
    }
    #endif

    /// This account only (lead's ruling of 19 Nov): the account of the mail the person is looking at, never a hidden default. The one account
    /// ticked on Mailboxes, else the account of the first row shown (`shown`: the list as drawn now). Nil: the menu draws no such row.
    static func candidate(picked: Set<String>, shown: [InboxRow]) -> String? {
        if picked.count == 1 { return picked.first }
        return shown.first?.accountId
    }

    /// The account's own name, as the Mac names it (AccountBook, AccountNames.display).
    static func name(_ m: AppModel, _ id: String) -> String {
        InboxPhoneProbe.mark(id, m).name
    }

    /// The filter's word in the menu and on the chip: This account only names its account ("Only Work").
    static func word(_ m: AppModel, _ filter: InboxPhoneFilter, account: String?) -> String {
        guard filter == .thisAccount, let account else { return filter.word }
        return Words.text("Only %@", name(m, account))
    }

    /// The line under the title while `filter` is on.
    static func line(_ m: AppModel, _ filter: InboxPhoneFilter, account: String?) -> String {
        switch filter {
        case .unread: Words.text("Show only unread")
        case .needsReply: Words.text("Show only mail that needs a reply")
        case .files: Words.text("Show only mail with files")
        case .vips: Words.text("Show only mail from VIPs")
        case .thisAccount:
            account.map { Words.text("Show only %@", name(m, $0)) } ?? filter.word
        }
    }
}
