import Foundation

/// The people and notes screens on the socket (docs/IPHONE-CONTRACT.md "Ids"). Listed in FeatureRegistry.all by the lead (this part's outside-owns patch).
/// - rows: `iphone-people.page|people|contact|contact.messages`, `iphone-notes.page|notes`.
/// - clicks: every drawn control carries the id of its act. The Mailboxes rows `iphone-mailboxes.people` and `.notes` open the screens (the rows are
///   drawn by MailboxesPhone, in the patch); `iphone-people.vips`, `.list.person.<i>`, `.find.cancel`, `.contact.merge`, `.contact.messages.<i>`;
///   `iphone-notes.tab.due|all`, `.list.note.<i>`. The foot is the frame's, from this part's key sets (`iphone-people.key.way-out|field|field-key`, `iphone-notes.key.*`; the way-out reads Cancel while the find holds the keyboard); the frame draws the typing field (`.foot.field`, `.find.field`, `.find.clear`).
/// - type: the words go to the find field of the screen on top while its field is open; the effect is its `query`.
public enum PeoplePhoneFeature: FeatureModule {
    public static let id = "peoplephone"
    public static let surfaces: [String] = [PeoplePhoneState.surface, NotesPhoneState.surface]

    private typealias Probe = PeoplePhoneProbe
    private static var people: PeoplePhoneState { .shared }
    private static var notes: NotesPhoneState { .shared }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        let ax = Probe.ax, nx = Probe.notesAx
        return [
            "\(ax).page": { m in Probe.page(m) },
            "\(ax).people": { m in Probe.list(m) },
            "\(ax).contact": { m in Probe.contact(m) },
            "\(ax).contact.messages": { m in Probe.contactMessages(m) },
            "\(nx).page": { m in Probe.notesPage(m) },
            "\(nx).notes": { m in Probe.noteLines(m) },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        let ax = Probe.ax, nx = Probe.notesAx
        var c: [String: (AppModel) -> Bool] = [
            PeopleIds.doorPeople: { _ in guard PhoneRouter.shared.onMailboxes else { return false }; return PhoneRouter.shared.openPart("iphone-people") },
            PeopleIds.doorNotes: { _ in guard PhoneRouter.shared.onMailboxes else { return false }; return PhoneRouter.shared.openPart("iphone-notes") },
            // The frame's top link is a drawn view, not a key: nothing serves its id but this part. It answers on a person's page (the only place the link is drawn, `people.currentAddress`), and runs the way-out's act, the one the link is wired to.
            ax + ".top.back": { m in guard m.surface == ax, people.currentAddress != nil else { return false }; return people.back(m) },
            PeopleIds.vips: { m in guard m.surface == ax, people.path.isEmpty else { return false }; people.toggleVips(); return true },
            PeopleIds.tab(.due): { m in guard m.surface == nx else { return false }; notes.pick(.due); return true },
            PeopleIds.tab(.all): { m in guard m.surface == nx else { return false }; notes.pick(.all); return true },
            PeopleIds.vip: { m in
                guard m.surface == ax, let a = people.currentAddress, let r = PhoneContactReader.read(address: a, m), !PeopleReader.isOwner(r, m), PeopleReader.vipBlocker(r, m) == nil else { return false }
                return people.toggleVip(r, m)
            },
            PeopleIds.block: { m in
                guard m.surface == ax, let a = people.currentAddress, let r = PhoneContactReader.read(address: a, m), let first = r.addresses.first else { return false }
                return people.askBlock(first)
            },
            PeopleIds.blockConfirm: { m in m.surface == ax && people.confirmBlockNow(m) },
            PeopleIds.blockCancel: { m in m.surface == ax && people.cancelBlock() },
            PeopleIds.merge: { m in
                guard m.surface == ax, let a = people.currentAddress, let r = PhoneContactReader.read(address: a, m), r.lookAlike != nil else { return false }
                return people.merge(r, m)
            },
        ]
        let m = AppModel.shared
        if m.surface == ax, people.path.isEmpty {
            for (i, p) in PeopleReader.rows(m, query: people.query, vipsOnly: people.vipsOnly).enumerated() {
                c[PeopleIds.person(i)] = { _ in people.push(address: p.address); return true }
            }
        }
        if m.surface == ax, let a = people.currentAddress, let card = PhoneContactReader.read(address: a, m) {
            for (i, r) in card.messages.enumerated() {
                c[PeopleIds.contactMail(i)] = { m in PhoneMailDoor.open(r.messageId, in: m) }
            }
        }
        if m.surface == nx {
            for (i, n) in Probe.noteLines(m).enumerated() {
                guard let id = n["message"] as? String else { continue }
                c[PeopleIds.note(i)] = { m in PhoneMailDoor.open(id, in: m) }
            }
        }
        return c
    }

    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        if m.surface == PeoplePhoneState.surface, people.finding { people.query += text; return true }
        if m.surface == NotesPhoneState.surface, notes.finding { notes.query += text; return true }
        return false
    }

    public static func emptyState(_ m: AppModel) -> [String: Any]? {
        var words: (title: String, line: String)?
        if m.surface == PeoplePhoneState.surface, people.path.isEmpty,
           PeopleReader.rows(m, query: people.query, vipsOnly: people.vipsOnly).isEmpty {
            if !people.query.trimmingCharacters(in: .whitespaces).isEmpty { words = (PeoplePhoneWords.noMatch, "") }
            else if people.vipsOnly { words = (PeoplePhoneWords.noVips, "") }
            else { words = (PeoplePhoneWords.noPeople, PeoplePhoneWords.noPeopleLine) }
        } else if m.surface == NotesPhoneState.surface {
            let due = PhoneNotesReader.reminders(m)
            let on = notes.tab(dueCount: due.count)
            if PhoneNotesReader.filtered(on == .due ? due : PhoneNotesReader.notes(m), query: notes.query).isEmpty {
                if !notes.query.trimmingCharacters(in: .whitespaces).isEmpty { words = (PeoplePhoneWords.noMatch, "") }
                else if on == .due { words = (PeoplePhoneWords.noReminders, PeoplePhoneWords.noReminderLine) }
                else { words = (PeoplePhoneWords.noNotes, PeoplePhoneWords.noNotesLine) }
            }
        }
        guard let words else { return nil }
        return ["title": words.title, "line": words.line, "key_hint": ""]
    }
}
