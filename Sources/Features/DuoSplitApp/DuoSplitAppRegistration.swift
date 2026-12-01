import SwiftUI

/// The duo-splitapp part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the duo-splitapp part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum DuoSplitAppRegistration {
    static func register() {
        // No screen yet: the duo-splitapp part adds its own here.
    }
}
