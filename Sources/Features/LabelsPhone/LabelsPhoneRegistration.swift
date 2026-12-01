import SwiftUI

/// The labels part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The screen, its pages and its keys are registered here
/// and nowhere else; no root file is edited to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum LabelsPhoneRegistration {
    static func register() {
        // Labels (PhoneRoute.labelsContacts: the surface word stays `iphone-labels-contacts` until the root renames the built-in route), until the people part draws its own screen.
        PhoneRegistry.addScreen(surface: "iphone-labels-contacts", overlay: "iphone-labels-contacts", door: ["iphone-inbox.back", "iphone-mailboxes.labels"], leave: { LabelsContactsPhoneState.shared.setPath([]) }) { _ in
            LabelsContactsPhoneRoot()
        }
        // A label, its three steps, the preview, a label's mail, a person: drawn by the root's one stack after the screen's route; LabelsContactsPhoneState.path stays their truth.
        PhoneRegistry.addPages(owner: "iphone-labels-contacts", read: { LabelsContactsPhoneState.shared.path },
                               write: { LabelsContactsPhoneState.shared.setPath($0) }) { page in LabelsContactsPhonePage(page: page) }
        // `fixture reset` clears the screen's own state (queue nil: it runs at once on the main actor, so the next click finds it clean).
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { LabelsContactsPhoneState.shared.fixtureReset() }
        }
        // The title the frame's top line shows as the parent's name on a page pushed from here (the screen's own title, one name).
        PhoneTitles.add(surface: LabelsContactsPhoneState.surface) { LabelsContactsPhoneState.shared.parentTitle(AppModel.shared) }
        // The keys: the way out, the act (Save, Done), the tools (Edit), the field and the field's key, one set per page on top (LabelsPhoneKeys).
        PhoneFrameKeys.add(surface: LabelsContactsPhoneState.surface) { LabelsPhoneKeys.set() }
    }
}
