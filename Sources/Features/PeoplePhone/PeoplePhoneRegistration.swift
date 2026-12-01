import SwiftUI

/// The people part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"): two screens, People (49, with a person's page 50 after it)
/// and Notes (51), their keys and their grounds. `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it never reads PhoneRouter.shared.
/// The doors are two rows of the Mailboxes screen (iphone-mailboxes.people, iphone-mailboxes.notes); their lines are in docs/lanes/people.md (the patch).
@MainActor
enum PeoplePhoneRegistration {
    static func register() {
        // A screen, then its pages. A person's page is drawn by the root's one stack after the screen's route; PeoplePhoneState.path stays its truth.
        PhoneRegistry.addScreen(surface: "iphone-people", overlay: "iphone-people", door: ["iphone-inbox.back", "iphone-mailboxes.people"], leave: { PeoplePhoneState.shared.reset() }) { _ in
            PeopleListPhone()
        }
        PhoneRegistry.addPages(owner: "iphone-people", read: { PeoplePhoneState.shared.path }, write: { PeoplePhoneState.shared.path = $0 }) { page in
            PeoplePhonePage(page: page)
        }
        PhoneRegistry.addScreen(surface: "iphone-notes", overlay: "iphone-notes", door: ["iphone-inbox.back", "iphone-mailboxes.notes"], leave: { NotesPhoneState.shared.reset() }) { _ in
            NotesListPhone()
        }
        // Each pushed screen's title, read by the frame's top line for the parent's name (the catalogue names).
        PhoneTitles.add(surface: "iphone-people") { PeoplePhoneWords.people }
        PhoneTitles.add(surface: "iphone-notes") { PeoplePhoneWords.notes }
        // The frame draws each screen's keys; the screen draws none (PeoplePhoneKeys). Each ground is declared once, by surface.
        PhoneFrameKeys.add(surface: "iphone-people") { PeoplePhoneKeys.people() }
        PhoneFrameKeys.add(surface: "iphone-notes") { PeoplePhoneKeys.notes() }
        PhoneFrameGrounds.add(surface: "iphone-people", ground: .list) { () -> PhoneScreenGround? in PeoplePhoneState.shared.path.isEmpty ? nil : PhoneScreenGround.grouped }   // PeopleListPhone.swift, PersonPagePhone.swift
        PhoneFrameGrounds.add(surface: "iphone-notes", ground: .list)   // NotesListPhone.swift
    }
}

/// One page of the people screen, as the root's stack draws it after the screen's route.
struct PeoplePhonePage: View {
    let page: PeoplePage

    var body: some View {
        switch page {
        case .contact(let address): PersonPagePhone(address: address)
        }
    }
}
