import Foundation

/// Every line the people and notes screens say, through the catalogue (`Words.text`; the key is the English sentence). The Mac's own names are
/// reused where it has them (LabelsWords: People, Mail, Addresses, "Merge into one card", "%@ looks like the same sender.").
enum PeoplePhoneWords {
    static var people: String { Words.text("People") }
    static var notes: String { Words.text("Notes") }
    static var mailboxes: String { Words.text("Mailboxes") }
    static var compose: String { Words.text("Compose") }
    static var findPerson: String { Words.text("Find a person") }
    static var findNote: String { Words.text("Find a note") }
    static var searchSenderMail: String { Words.text("Search this sender's mail") }
    static var vipsOnly: String { Words.text("VIPs only") }
    static var allPeople: String { Words.text("All people") }
    static var cancel: String { Words.text("Cancel") }
    static var addresses: String { Words.text("Addresses") }
    static var mail: String { Words.text("Mail") }
    static var noMatch: String { Words.text("No match") }
    static var noPeople: String { Words.text("No people yet.") }
    static var noPeopleLine: String { Words.text("People appear here when mail arrives.") }
    static var noVips: String { Words.text("No VIP yet.") }
    static var noMail: String { Words.text("No mail from this sender yet.") }
    static var pickPerson: String { Words.text("Pick a person") }
    static var remindersDue: String { Words.text("Reminders due") }
    static var allNotes: String { Words.text("All notes") }
    static var noNotes: String { Words.text("No notes yet.") }
    static var noNotesLine: String { Words.text("Write one from a mail: More, then Note.") }
    static var noReminders: String { Words.text("No reminder due.") }
    static var noReminderLine: String { Words.text("A reminder shows here when a mail you asked to follow up has no reply.") }
    static var noReply: String { Words.text("No reply yet.") }
    static var notMerged: String { Words.text("Could not merge these two.") }
    static var vip: String { Words.text("VIP") }
    static var block: String { Words.text("Block") }
    static var blocked: String { Words.text("Blocked") }
    static func blockAsk(_ address: String) -> String { Words.text("Block %@?", address) }
    static var notBlocked: String { Words.text("Could not block this sender.") }
    static func signInForVip(_ account: String) -> String { Words.text("Sign in again to %@ to change VIP.", account) }
    static var notVip: String { Words.text("Could not change VIP.") }
    static var mergeInto: String { LabelsWords.mergeInto }
    static func sameSender(_ other: String) -> String { LabelsWords.sameSender(other) }
    static func count(_ n: Int) -> String { n == 1 ? LabelsWords.oneMessage : LabelsWords.messages(n) }
    static func mailWith(_ name: String) -> String { Words.text("Mail with %@", name) }
}
