import SwiftUI

/// The duo-column part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the duo-column part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum DuoColumnRegistration {
    private static var resetTokens: [NSObjectProtocol] = []

    static func register() {
        // the closed Duo's column: the open mail's wheel and the Undo key that stands where Send was (the frame's hook, outside-owns-frame.patch)
        PhoneFrameKeys.adjust(DuoColumnKeys.apply)
        PhoneFrameKeys.columnCard = { AnyView(DuoWheelCard(m: AppModel.shared)) }   // M8's card beside the keys while the wheel slides
        // `fixture reset` (a test copy): the counts start again. queue nil: at once, on the posting thread (the main actor).
        resetTokens = [NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { DuoUndoKey.shared.fixtureReset(); DuoWheel.shared.fixtureReset() }
        }]
    }
}
