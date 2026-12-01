import Foundation

/// One line of the notes list: a note on its mail, or a mail whose reminder fired. `writtenAtMs` is 0 for a reminder (the core keeps its time on the
/// draft that set it, not on the mail row), and the line draws no time then.
struct PhoneNoteRow: Equatable, Sendable, Identifiable {
    let id: String
    let text: String
    let writtenAtMs: Int64
    let messageId: String
    let subject: String
    let sender: String
    let due: Bool
}

/// Reads the notes from the core: the core lists a note by its target (a thread or a message), never all at once, so the reader walks the newest mail
/// up to `scanMax` rows and asks for each thread's and each message's notes. Nothing is stored here.
@MainActor
enum PhoneNotesReader {
    static let scanMax = 400   // PHONE_NOTES_SCAN_MAX, for the constants ledger (docs/lanes/people.md)

    private static func mail(_ m: AppModel, _ box: Mailbox) -> [InboxRow] {
        let q = InboxQuery(tabId: "primary", accountId: nil, labelId: nil, mailbox: box, accountIds: [], filters: [], smartFolderId: nil)
        return m.core.inboxRows(query: q, rows: UInt32(scanMax))
    }

    /// The newest mail of all mail: the one the plus key writes a note on.
    static func newest(_ m: AppModel) -> InboxRow? { mail(m, .allMail).first }

    /// Every note, newest written first, each on the newest mail of its thread.
    static func notes(_ m: AppModel) -> [PhoneNoteRow] {
        var out: [PhoneNoteRow] = []
        var threads = Set<String>()
        var seen = Set<String>()
        for r in mail(m, .allMail) {
            var found: [Note] = []
            if threads.insert(r.threadId).inserted { found += m.core.notes(target: .thread(threadId: r.threadId)) }
            found += m.core.notes(target: .message(messageId: r.messageId))
            for n in found where seen.insert(n.id).inserted {
                out.append(PhoneNoteRow(id: n.id, text: n.text, writtenAtMs: n.writtenAtMs, messageId: r.messageId, subject: r.subject, sender: r.senderName, due: false))
            }
        }
        return out.sorted { $0.writtenAtMs > $1.writtenAtMs }
    }

    /// The mails whose "remind me if no reply" fired (the core's Reminders view); a note on the thread is the line's text, else the plain "No reply yet."
    static func reminders(_ m: AppModel) -> [PhoneNoteRow] {
        mail(m, .reminders).map { r in
            let note = m.core.notes(target: .thread(threadId: r.threadId)).first?.text
            return PhoneNoteRow(id: "due-" + r.messageId, text: note ?? PeoplePhoneWords.noReply, writtenAtMs: 0, messageId: r.messageId,
                                subject: r.subject, sender: r.senderName, due: true)
        }
    }

    static func filtered(_ rows: [PhoneNoteRow], query: String) -> [PhoneNoteRow] {
        let needle = query.trimmingCharacters(in: .whitespaces).lowercased()
        guard !needle.isEmpty else { return rows }
        return rows.filter { $0.text.lowercased().contains(needle) || $0.subject.lowercased().contains(needle) || $0.sender.lowercased().contains(needle) }
    }
}
