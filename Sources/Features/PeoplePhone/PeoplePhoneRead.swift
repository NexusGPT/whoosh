import Foundation

/// What the people list draws: one row per person, filtered by what was typed and by "VIPs only", capped at `PhoneContactReader.peopleMax`.
struct PeopleRow: Equatable, Sendable, Identifiable {
    let id: String
    let name: String
    let address: String
    let addresses: [String]
    let mail: Int
    let vip: Bool
}

@MainActor
enum PeopleReader {
    /// The VIPs the core knows: every sender of a mail in its VIPs mailbox, by address. Capped, like every loop over mail.
    static let vipScanMax = 500   // PHONE_VIP_SCAN_MAX, for the constants ledger (docs/lanes/people.md)

    static func vipAddresses(_ m: AppModel) -> Set<String> {
        let q = InboxQuery(tabId: "primary", accountId: nil, labelId: nil, mailbox: .vips, accountIds: [], filters: [], smartFolderId: nil)
        return Set(m.core.inboxRows(query: q, rows: UInt32(vipScanMax)).map { $0.senderAddress.lowercased() })
    }

    /// The people to draw. The filter runs over the whole address book and stops at the cap, so a name typed far down the book is still found.
    static func rows(_ m: AppModel, query: String, vipsOnly: Bool) -> [PeopleRow] {
        let vips = vipAddresses(m)
        let needle = query.trimmingCharacters(in: .whitespaces).lowercased()
        var out: [PeopleRow] = []
        let own = Set(PhoneAccounts.all(m).map { $0.address.lowercased() })
        for p in m.core.contacts() {
            // The owner is not one of their people: a person whose every address is one of the owner's own accounts is not listed.
            if !p.addresses.isEmpty && p.addresses.allSatisfy({ own.contains($0.lowercased()) }) { continue }
            let vip = p.addresses.contains { vips.contains($0.lowercased()) }
            if vipsOnly && !vip { continue }
            if !needle.isEmpty && !(p.name.lowercased().contains(needle) || p.addresses.contains { $0.lowercased().contains(needle) }) { continue }
            out.append(PeopleRow(id: p.id, name: PeopleReader.shownName(p.name, p.addresses), address: p.addresses.first ?? "", addresses: p.addresses,
                                 mail: p.mailCountPerAccount.values.reduce(0) { $0 + Int($1) }, vip: vip))
            if out.count >= PhoneContactReader.peopleMax { break }
        }
        return out
    }

    /// True when the core lists this exact sender address as blocked (a blocked domain is not read here).
    static func isBlocked(_ address: String, _ m: AppModel) -> Bool {
        let a = address.lowercased()
        return m.core.blocks().contains { b in
            if case .sender(let x) = b.target { return x.lowercased() == a }
            return false
        }
    }

    static func isVip(_ c: PhoneContactRead, _ m: AppModel) -> Bool {
        let vips = vipAddresses(m)
        return c.addresses.contains { vips.contains($0.lowercased()) }
    }

    /// True when the person is the owner: one of their addresses is an address of the owner's own accounts. A VIP mark on oneself has no mail to hang on
    /// (the engine refuses it: "Could not change VIP."), so the page draws no VIP row for them.
    static func isOwner(_ c: PhoneContactRead, _ m: AppModel) -> Bool {
        let own = Set(PhoneAccounts.all(m).map { $0.address.lowercased() })
        return c.addresses.contains { own.contains($0.lowercased()) }
    }

    /// The account that cannot write a VIP mark for this person: the account of their newest mail, when its sync says it needs a new sign-in. The engine
    /// answers "needs you to sign in again" there, so the page says so in a sentence instead of offering a switch that does nothing.
    static func vipBlocker(_ c: PhoneContactRead, _ m: AppModel) -> PhoneAccount? {
        guard let id = c.messages.first?.accountId, PhoneAccounts.failingIds(m).contains(id) else { return nil }
        return PhoneAccounts.of(id, in: m)
    }

    /// A person with no name is shown by their address, never as an empty line with an empty disc.
    static func shownName(_ name: String, _ addresses: [String]) -> String {
        name.trimmingCharacters(in: .whitespaces).isEmpty ? (addresses.first ?? "") : name
    }

    /// "LS" for Linea Supply: the first letter of the first two words (the Mac's sender card).
    static func initials(_ name: String) -> String {
        name.split(separator: " ").prefix(2).compactMap(\.first).map { String($0).uppercased() }.joined()
    }
}
