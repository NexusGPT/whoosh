import Foundation
import Observation

/// The two lists of the notes screen: the reminders that are due, and every note.
enum NotesTab: String, Sendable {
    case due, all
}

/// The notes screen's one state object. Notes stay in the core (`notes(target:)`); a note is written from its mail (More, then Note), so this screen
/// reads and opens, and writes nothing. The tab is chosen by the person, else by what is there: reminders due first when one is due, else every note.
@MainActor @Observable
final class NotesPhoneState {
    static let shared = NotesPhoneState()
    static let surface = PeopleIds.notes

    private(set) var picked: NotesTab?
    var finding = false
    var query = ""

    @ObservationIgnored private var resetToken: NSObjectProtocol?

    private init() {
        // `fixture reset` clears what a person left on this screen (the chosen tab, the find and its words); notes stay in the core.
        resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { NotesPhoneState.shared.fixtureReset() }
        }
    }

    func fixtureReset() { reset() }

    func reset() { picked = nil; finding = false; query = "" }

    func pick(_ t: NotesTab) { picked = t }

    func beginFind() { finding = true }

    func endFind() { finding = false; query = "" }

    /// The tab on screen: the picked one, else reminders due when there are any, else every note.
    func tab(dueCount: Int) -> NotesTab { picked ?? (dueCount > 0 ? .due : .all) }

    /// The plus key: opens the newest mail's thread over this screen with its Note sheet up. False, and nothing changes, when there is no mail.
    @discardableResult
    func newNote(_ m: AppModel) -> Bool {
        guard let newest = PhoneNotesReader.newest(m), PhoneMailDoor.open(newest.messageId, in: m) else { return false }
        ThreadPhoneState.shared.openNote(m)
        return true
    }

    @discardableResult
    func back(_ m: AppModel) -> Bool { PhoneRouter.shared.showMailboxes(); return true }
}
