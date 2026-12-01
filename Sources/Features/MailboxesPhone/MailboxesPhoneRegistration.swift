import SwiftUI

/// The mailboxes part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Mailboxes is the stack's root, drawn by PhoneStack
/// (Sources/App/PhoneRootStack.swift), so it registers no screen: it hands the frame its keys and its ground, once.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum MailboxesPhoneRegistration {
    static func register() {
        // Back, Edit, Go to…, Settings (screen 16); Back, Done, Find an account, Settings (screen 17). The frame draws them: the foot bar or the Duo's column.
        PhoneFrameKeys.add(surface: MailboxesKeys.surface) { MailboxesKeys.set() }
        // The paper this screen draws edge to edge, for the system's column beside it on the closed Duo (grey, as the screen's own ground). This line was the
        // frame's own (PhoneFrameRegistration.swift) until this part took it over: the patch in _captures/mailboxes/outside-owns.patch removes that one.
        // The title the top line names as the PARENT of a screen pushed from here: "Accounts" while screen 17 is up, else "Mailboxes" (catalogue keys).
        PhoneTitles.add(surface: MailboxesKeys.surface) { MailboxesPhoneState.shared.mode == .accounts ? "Accounts" : "Mailboxes" }
        PhoneFrameGrounds.add(surface: MailboxesKeys.surface, ground: .grouped)
    }
}
