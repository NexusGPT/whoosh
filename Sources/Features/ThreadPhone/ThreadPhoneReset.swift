import Foundation

/// `fixture reset` (the test engine's verb): the open mail's screen state back to launch. The stack itself is the router's: its reset pops every
/// pushed screen (the open mail, a reply screen over or under it, the Files page) and each popped screen's `leave` runs. This hook clears what
/// stays when no screen is popped, or what the pop does not clear. It clears nothing the engine owns (notes, labels, flags are the engine's).
extension ThreadPhoneState {
    /// The frozen message, the header, the three-dot fold, the colour flip, the sheet up (More, Label, Snooze, Why here?, Note, Block), the
    /// label sheet's typed text, the pages (Files, preview), the refusal line, the drive seam's sample, the paper's measure, the note's unsaved words.
    func fixtureReset() {
        reset()
        noteDraft = ""
    }
}

extension ThreadCardFrames {
    /// The reply cards last seen (a change after the reset is a first sight) and the count of scrolls they made.
    func fixtureReset() {
        forget()
        scrolls = 0
    }
}

@MainActor
enum ThreadPhoneReset {
    private static var token: NSObjectProtocol?

    /// Once, from the part's registration. queue nil: the block runs on the posting thread at once, the main actor (FixtureEvents posts there),
    /// so a click right after `fixture reset` cannot land before it.
    static func register() {
        guard token == nil else { return }
        token = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated {
                ThreadPhoneState.shared.fixtureReset()
                ThreadCardFrames.shared.fixtureReset()
            }
        }
    }
}
