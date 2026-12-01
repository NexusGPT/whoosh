import SwiftUI

/// The swipes part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). This part has no screen of its own: the swipe row
/// is a piece every screen wraps its lines in, and the Snooze sheet is a sheet the row presents (a sheet holds no stack, section 0). Its socket
/// rows and doors are a FeatureModule (SwipesPhoneFeature), listed in FeatureRegistry.all by the lead.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum SwipesPhoneRegistration {
    static func register() {
        // No screen, arrangement or settings page to add: Settings, Swipes (screen 64) is the settings part's page; it calls SwipeRow.
        // `fixture reset` puts the swipe state back: no Snooze sheet open, no row held in a pose. queue nil: the block runs at once on the main
        // actor (FixtureEvents posts there), so the next click after the reset finds it clean.
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated {
                SnoozeRequest.shared.fixtureReset()
                SwipePeek.shared.fixtureReset()
            }
        }
    }
}
