import SwiftUI

/// The duo-fold part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the duo-fold part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
/// No arrangement of its own (ruling D1.1, the lead, 24 Nov: a partly open Duo draws the opened layout of its space); nothing to reset.
@MainActor
enum DuoFoldRegistration {
    static func register() {
        // THE ONE HINGE READER, always in the app (the root's ambient views, root/frame 593081849: drawn behind every arrangement, the closed
        // stack and the upright split included): the band and the arriving half's veil read what it reports; behind the side panes alone it
        // never existed where the half fold had to be read (upright-u5 on the real Duo: the app read none at 85.4 degrees)
        PhoneRegistry.addAmbient { Color.clear.duoFoldHinge() }
    }
}
