import Foundation

/// The `rows` answers of the people and notes screens: the same facts the screens draw, in the order they draw them.
/// People: `iphone-people.page` (where the screen stands), `.people`, `.contact`, `.contact.messages`. Notes: `iphone-notes.page`, `.notes`.
@MainActor
enum PeoplePhoneProbe {
    private static var people: PeoplePhoneState { .shared }
    private static var notes: NotesPhoneState { .shared }
    static let ax = PeopleIds.people
    static let notesAx = PeopleIds.notes

    static func page(_ m: AppModel) -> [ControlRow] {
        let kind = people.currentAddress != nil ? "contact" : (m.overlay == ax || m.surface == ax ? "list" : "closed")
        // Built field by field: one heterogeneous literal of this size is slow for the type checker (the frame's probe says the same).
        var row: ControlRow = ["ax": "\(ax).page", "kind": kind, "depth": people.path.count]
        row["overlay"] = m.overlay ?? NSNull(); row["surface"] = m.surface
        row["contact"] = people.currentAddress ?? NSNull(); row["finding"] = people.finding; row["query"] = people.query
        row["vips_only"] = people.vipsOnly; row["merge_failure"] = people.mergeFailure ?? NSNull()
        return [row]
    }

    static func list(_ m: AppModel) -> [ControlRow] {
        PeopleReader.rows(m, query: people.query, vipsOnly: people.vipsOnly).enumerated().map { i, p in
            ["ax": "\(ax).list.person.\(i)", "id": p.id, "name": p.name, "address": p.address, "addresses": p.addresses, "mail": p.mail, "vip": p.vip] as ControlRow
        }
    }

    static func contact(_ m: AppModel) -> [ControlRow] {
        guard let a = people.currentAddress, let c = PhoneContactReader.read(address: a, m) else { return [] }
        var row: ControlRow = ["ax": "\(ax).contact", "id": c.id, "name": c.name, "initials": PeopleReader.initials(c.name), "addresses": c.addresses]
        row["mail"] = c.messages.count; row["mark"] = c.logoId ?? "none"; row["look_alike"] = c.lookAlike?.address ?? NSNull()
        row["vip"] = PeopleReader.isVip(c, m); let blocker = PeopleReader.vipBlocker(c, m)
        row["vip_offered"] = !PeopleReader.isOwner(c, m) && blocker == nil; row["vip_note"] = blocker.map { PeoplePhoneWords.signInForVip($0.name) } ?? NSNull(); row["blocked"] = PeopleReader.isBlocked(c.addresses.first ?? "", m)
        row["confirming_block"] = people.confirmBlock ?? NSNull(); row["act_failure"] = people.actFailure ?? NSNull()
        return [row]
    }

    static func contactMessages(_ m: AppModel) -> [ControlRow] {
        guard let a = people.currentAddress, let c = PhoneContactReader.read(address: a, m) else { return [] }
        return c.messages.enumerated().map { i, r in
            ["ax": "\(ax).contact.messages.\(i)", "id": r.messageId, "sender": r.senderName, "address": r.senderAddress, "subject": r.subject,
             "account": r.accountId, "received_ms": Int(r.receivedAtMs)] as ControlRow
        }
    }

    // MARK: notes

    static func notesPage(_ m: AppModel) -> [ControlRow] {
        let due = PhoneNotesReader.reminders(m).count
        var row: ControlRow = ["ax": "\(notesAx).page", "tab": notes.tab(dueCount: due).rawValue, "due": due, "all": PhoneNotesReader.notes(m).count]
        row["picked"] = notes.picked?.rawValue ?? NSNull(); row["finding"] = notes.finding; row["query"] = notes.query
        row["overlay"] = m.overlay ?? NSNull(); row["surface"] = m.surface
        return [row]
    }

    /// The lines of the tab on screen, with the find words applied: the rows the screen draws.
    static func noteLines(_ m: AppModel) -> [ControlRow] {
        let due = PhoneNotesReader.reminders(m)
        let on = notes.tab(dueCount: due.count)
        let rows = PhoneNotesReader.filtered(on == .due ? due : PhoneNotesReader.notes(m), query: notes.query)
        return rows.enumerated().map { i, n in
            ["ax": "\(notesAx).list.note.\(i)", "id": n.id, "text": n.text, "message": n.messageId, "subject": n.subject, "sender": n.sender,
             "due": n.due, "written_ms": Int(n.writtenAtMs)] as ControlRow
        }
    }
}
