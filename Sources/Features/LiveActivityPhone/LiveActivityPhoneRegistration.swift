import SwiftUI

/// The liveactivity part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"): the preview host of screen 69 as a
/// screen of the one stack (it opens no NavigationStack of its own), and the controller that starts the send's activity.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum LiveActivityPhoneRegistration {
    static func register() {
        #if os(iOS)
        PhoneRegistry.addScreen(surface: "iphone-live-activity", overlay: "iphone-live-activity", door: ["iphone-live-activity.preview.open"]) { _ in LiveActivityPhonePreview() }
        // the controller listens to the outbox from the next turn on, so the router has started first
        Task { @MainActor in SendCountdownController.shared.start(AppModel.shared) }
        #endif
    }
}
