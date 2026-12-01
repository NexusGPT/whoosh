import SwiftUI

/// The search part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The search is drawn in place in the inbox (the router's
/// own `searching` state, `InboxPhoneScreen` mounts `SearchPhoneScreen`), so no screen is registered here: the part registers what the frame draws
/// for it, once. `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum SearchPhoneRegistration {
    static func register() {
        // The keys of the closed Duo's column (Cancel, Filter, Save); the provider answers nil while the keys stand in the phone's own foot.
        PhoneFrameKeys.add(surface: SearchPhoneKeys.surface) { SearchPhoneKeys.set() }
    }
}
