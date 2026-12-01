import Foundation

/// One line of screen 16 under the chips: a mailbox, a label or a smart folder. The view and the socket's rows are both made from this value,
/// so the picture and the probe cannot say two things (the lead's measure of 18 Nov: a probe that reads another source than the screen proves nothing).
struct MailboxesRow: Identifiable, Equatable {
    enum Kind: String { case mailbox, label, smart, door }
    let kind: Kind
    /// A mailbox's slug ("all-inboxes", "vips"), a label's id, a smart folder's id.
    let key: String
    let title: String
    let symbol: String
    /// nil draws no number (the Mac's rule: a count shows only above zero).
    let count: Int?

    var id: String { kind.rawValue + "." + key }
    /// The id `SidebarState.showInList` takes: the Mac sidebar's own door to the same list ("mailbox.vips", "label.<id>", "smart.<id>").
    var selection: String { id }
    /// The id of the drawn row and of its act. The All inboxes row keeps the door the inbox part registered for it (`iphone-mailboxes.all`).
    var ax: String { id == "mailbox.all-inboxes" ? "iphone-mailboxes.all" : (kind == .door ? "iphone-mailboxes." + key : "iphone-mailboxes." + id) }
}

/// One chip of the row under the title (screen 16): All, the first accounts with their emblems, then "+N" for the rest.
struct MailboxesChip: Identifiable, Equatable {
    let id: String            // "all", an account id, or "more"
    let title: String
    let account: PhoneAccount?
    let on: Bool
    var ax: String { "iphone-mailboxes.chip." + id }
}

/// One account of screen 17: its emblem, its second line and whether it is ticked.
struct MailboxesAccountLine: Identifiable, Equatable {
    let account: PhoneAccount
    /// The second line in two parts: `head` may be shortened in its middle when the line is narrow (the address); `tail` (" · 5 unread") is always drawn whole.
    let head: String
    let tail: String
    let on: Bool
    var sub: String { head + tail }
    var id: String { account.id }
}

/// What screen 16 and 17 show, read from the core by the Mac sidebar's own readers (SidebarData, SidebarState), never counted here.
@MainActor
enum MailboxesModel {
    /// The standard mailboxes in the Mac sidebar's own order and names (`SidebarState.mailboxes`): one list has one order on both devices
    /// (the owner: a phone screen with a Mac twin is drawn from the Mac's screen).
    static var order: [String] { SidebarState.mailboxes.map(\.name) }
    /// The account chips drawn before "+N": docs/CONSTANTS.md row MAILBOXES_CHIP_ACCOUNTS (to be added by the lead: 3, the drawing's Work, Personal, Nordlicht).
    static let chipAccounts = 3
    /// A mailbox the owner may hide in Edit. Outbox and All inboxes stay: the way back to the mail never disappears.
    static func hideable(_ slug: String) -> Bool { slug != "outbox" && slug != "all-inboxes" }

    static func positive(_ n: Int) -> Int? { n > 0 ? n : nil }

    /// Outbox first, and only while a mail waits to leave (the Mac's rule, SidebarOutbox.swift), then the standard mailboxes. `editing` lists the hidden ones too.
    static func mailboxes(_ m: AppModel, hidden: Set<String>, editing: Bool) -> [MailboxesRow] {
        let symbols = Dictionary(SidebarState.mailboxes.map { ($0.name, $0.symbol) }, uniquingKeysWith: { a, _ in a })
        var rows: [MailboxesRow] = []
        let waiting = SidebarState.outboxWaiting(core: m.core)
        if waiting > 0 {
            rows.append(MailboxesRow(kind: .mailbox, key: "outbox", title: Words.text("Outbox"), symbol: SidebarState.outboxSymbol, count: waiting))
        }
        for name in order {
            let slug = SidebarState.slug(name)
            if hidden.contains(slug) && !editing { continue }
            rows.append(MailboxesRow(kind: .mailbox, key: slug, title: Words.text(name), symbol: symbols[name] ?? "tray",
                                     count: SidebarState.shownCount(m.counts.mailboxes[name.lowercased()])))
        }
        return rows
    }

    /// The labels at the top level, as the Mac's Labels section lists them; a folded parent shows its branch's unread.
    static func labels() -> [MailboxesRow] {
        SidebarData.labels().filter { $0.depth == 0 }.map { l in
            MailboxesRow(kind: .label, key: l.id, title: SidebarData.title(l.label), symbol: "tag", count: positive(l.hasChildren ? l.total : l.own))
        }
    }

    /// The doors under the smart folders: People and Notes open the screens of the people part (ids `iphone-mailboxes.people`, `.notes`; their acts are that part's).
    static let doors = [MailboxesRow(kind: .door, key: "people", title: Words.text("People"), symbol: "person.2", count: nil),
                        MailboxesRow(kind: .door, key: "notes", title: Words.text("Notes"), symbol: "note.text", count: nil)]

    static func smartFolders(_ m: AppModel) -> [MailboxesRow] {
        SidebarData.smartFolders(core: m.core).map { f in
            MailboxesRow(kind: .smart, key: f.id, title: f.name, symbol: "folder", count: SidebarData.smartFolderCount(f.id, model: m).flatMap { positive($0) })
        }
    }

    /// All, the first accounts, then "+N". The account behind each chip is the one the probe reports (same colour, same icon).
    static func chips(_ m: AppModel, picked: Set<String>) -> [MailboxesChip] {
        let accounts = PhoneAccounts.all(m)
        let shown = Array(accounts.prefix(chipAccounts))
        var out = [MailboxesChip(id: "all", title: Words.text("All"), account: nil, on: picked.isEmpty)]
        out += shown.map { MailboxesChip(id: $0.id, title: $0.name, account: $0, on: picked == [$0.id]) }
        let rest = accounts.count - shown.count
        if rest > 0 {
            let shownIds = Set(shown.map(\.id))
            out.append(MailboxesChip(id: "more", title: "+\(rest)", account: nil, on: picked.contains { !shownIds.contains($0) } || (picked.count > 1)))
        }
        return out
    }

    /// Screen 17's rows: the account's address and unread, or why it is not live (the core's own words for a sign-in, "Paused").
    static func accountLines(_ m: AppModel, picked: Set<String>) -> [MailboxesAccountLine] {
        let facts = Dictionary(m.core.accounts().map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        return PhoneAccounts.all(m).map { a in
            let f = facts[a.id]
            var head = a.address, tail = ""
            if a.needsAttention { head = Words.text("Needs sign-in") }
            else if f?.paused == true { head = Words.text("Paused") }
            else if let n = f?.unread, n > 0 { tail = " · " + Words.text("%lld unread", Int(n)) }
            return MailboxesAccountLine(account: a, head: head, tail: tail, on: picked.contains(a.id))
        }
    }
}
