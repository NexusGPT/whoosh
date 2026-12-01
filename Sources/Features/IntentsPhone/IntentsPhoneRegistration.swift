import SwiftUI

/// The intents part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The part has no screen of its own: Siri, Shortcuts and the
/// Focus settings are the system's, and an intent opens the search or the composer through the router's doors (IntentsPhoneDoors.swift).
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
/// It installs the test copy's intent door (IntentsPhoneRig.swift), the one hook the router's start gives a part.
@MainActor
enum IntentsPhoneRegistration {
    static func register() {
        #if os(iOS)
        IntentsPhoneRig.install()
        #endif
    }
}
