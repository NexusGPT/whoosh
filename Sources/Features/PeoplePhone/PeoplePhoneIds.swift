import Foundation

/// Every ax id of the people and notes screens, typed once (docs/IPHONE-CONTRACT.md "Ids"). A line marked `act` is a control: the screen draws it with
/// `.whooshAx(PeopleIds.<name>)` AND the feature serves its click (PeoplePhoneFeature), so a tap and the socket's `click` are one act. A line marked
/// `content` is drawn and read, never clicked. The frame's keys (`<surface>.key.<slot>`) are the frame's own ids (PhoneKeySet.id). The two `door` lines are
/// rows of the Mailboxes screen, drawn by MailboxesPhone (the patch in docs/lanes/people.md); checks/peoplephone-check.py reads this file.
enum PeopleIds {
    static let people = "iphone-people"
    static let notes = "iphone-notes"

    static let doorPeople = "iphone-mailboxes.people"                          // act (door)
    static let doorNotes = "iphone-mailboxes.notes"                            // act (door)

    static let vips = "iphone-people.vips"                                     // act
    static func person(_ i: Int) -> String { "iphone-people.list.person.\(i)" }          // act
    static let merge = "iphone-people.contact.merge"                           // act
    static let vip = "iphone-people.contact.vip"                               // act
    static let block = "iphone-people.contact.block"                           // act
    static let blockConfirm = "iphone-people.contact.block.confirm"            // act
    static let blockCancel = "iphone-people.contact.block.cancel"              // act
    static func contactMail(_ i: Int) -> String { "iphone-people.contact.messages.\(i)" }   // act

    static func tab(_ t: NotesTab) -> String { "iphone-notes.tab.\(t.rawValue)" }       // act
    static func note(_ i: Int) -> String { "iphone-notes.list.note.\(i)" }              // act
}
