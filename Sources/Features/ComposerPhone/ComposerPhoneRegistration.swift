import SwiftUI

/// The newmessage part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the newmessage part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum ComposerPhoneRegistration {
    static func register() {
        // New message is a full page pushed on the root's one stack, as the reply is (the drawing shows it so: white to the top; the lead, 21 Nov): opened by
        // PhoneRouter.compose() / reply() through `openPart`. It opens no NavigationStack of its own. The page needs root's patch (_captures/newmessage/outside-owns-composer-as-page.patch):
        // without it the router still presents the old sheet beside this page. On the phone it has no foot bar (screen 40, docs/lanes/newmessage.md, question 1): its own keys (Cancel, the
        // file mark, the camera, the microphone, Send) are drawn by the screen. On the Duo its key set (ComposerPhoneKeys, unit D4) hands Cancel, Send and the tools to the frame.
        // The ground it draws edge to edge: the list ground (PhoneGround.list in ComposerPhoneScreen), declared once for the frame's column.
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { ComposerPhoneState.shared.fixtureReset(AppModel.shared) }
        }
        PhoneRegistry.addScreen(surface: ComposerPhoneIds.surface, overlay: ComposerPhoneIds.surface, door: [ComposerPhoneIds.doorKey],
                                leave: { ComposerPhoneState.shared.close(AppModel.shared) },
                                canLeave: { !ComposerModel.shared.isCounting }) { _ in ComposerPhoneScreen() }      // a send counting down holds the page: no swipe back, no system back (root/frame c2cdf4f01)      // dropped by the stack: the draft stays, as Cancel leaves it
        PhoneFrameGrounds.add(surface: ComposerPhoneIds.surface, ground: .list)   // ComposerPhone/ComposerPhoneScreen.swift
        // Rule K1: registered ONCE, as the reply's; nil wherever the frame draws no column (the plain phone): no foot bar there, as before
        PhoneFrameKeys.add(surface: ComposerPhoneIds.surface) { ComposerPhoneKeys.set() }
    }
}
