import Foundation

/// `fixture reset` (the test engine's verb): the panes forget the mail they kept, so the right pane opens the list's focused row again, as at
/// launch. The boxes and `drawn` are the view's and stay as drawn.
@MainActor
enum DuoPanesReset {
    private static var token: NSObjectProtocol?

    /// Once, from the part's registration. queue nil: the block runs on the posting thread at once, the main actor (FixtureEvents posts there).
    static func register() {
        guard token == nil else { return }
        token = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { DuoPanesState.shared.kept = nil; DuoPanesState.shared.listHidden = false; DuoPanesState.shared.heldFor = nil
                DuoPanesState.shared.sideMailboxes = false; DuoPanesState.shared.resets += 1 }
        }
    }
}
