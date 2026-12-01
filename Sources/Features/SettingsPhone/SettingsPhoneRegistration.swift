import SwiftUI

/// The settings part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). `register()` runs once, from PhoneRegistry.registerAll, on the
/// main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum SettingsPhoneRegistration {
    static func register() {
        // `fixture reset` puts the screen's state back (queue nil: it runs at once, on the main actor, so the next click finds it clean).
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated {
                SettingsPhoneState.shared.fixtureReset(); SettingsPhoneAddAccount.shared.fixtureReset()
                SettingsPhoneOutside.shared.fixtureReset(); SettingsPhoneQuickStart.shared.fixtureReset(); SettingsPhoneBoxes.shared.fixtureReset()
            }
        }
        // Settings (PhoneRoute.settings) and its pages but AI (SettingsAIPhone registers that one). Order = the pages' order in the registry.
        PhoneRegistry.addScreen(surface: "iphone-settings", overlay: "iphone-settings", door: ["iphone-inbox.back", "iphone-mailboxes.settings"], leave: { SettingsPhoneState.shared.path = [] }) { _ in SettingsPhoneRoot() }
        // Its pages, drawn by the root's one stack after the Settings route; SettingsPhoneState.path stays their truth.
        PhoneRegistry.addPages(owner: "iphone-settings", read: { SettingsPhoneState.shared.path }, write: { SettingsPhoneState.shared.path = $0 }) { page in
            SettingsPhoneSchemed { PhoneRegistry.settingsPageView(page.rawValue) }
        }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.accounts.rawValue, order: 10) { SettingsPhoneAccountsPage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.account.rawValue, order: 15) { SettingsPhoneAccountPage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.sync.rawValue, order: 20) { SettingsPhoneSyncPage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.swipes.rawValue, order: 35) { SettingsPhoneSwipesPage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.general.rawValue, order: 38) { SettingsPhoneGeneralPage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.language.rawValue, order: 40) { SettingsPhoneLanguagePage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.appearance.rawValue, order: 50) { SettingsPhoneAppearancePage() }
        PhoneRegistry.addSettingsPage(id: SettingsPhonePage.about.rawValue, order: 60) { SettingsPhoneAboutPage() }
        // The way out and the field "Find a setting" are the frame's keys: registered once here, drawn once by the frame (foot bar or Duo column).
        // The title the top line names as the parent of each pushed page: the home's own word.
        PhoneTitles.add(surface: SettingsPhoneKeys.surface) { SettingsPhoneWords.title }
        PhoneFrameKeys.add(surface: SettingsPhoneKeys.surface) { SettingsPhoneKeys.set() }
    }
}

/// The screen's keys. The way out keeps the id `iphone-settings.back` the other parts' checks click (docs/IPHONE-CONTRACT.md section 3 names
/// `iphone-<surface>.key.way-out`; this id is the one deviation, listed in docs/lanes/settings.md). The field opens the finder on the home list.
@MainActor
enum SettingsPhoneKeys {
    static let surface = "iphone-settings"
    static let back = "iphone-settings.back"

    static func set() -> PhoneKeySet? {
        PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: back, slot: .wayOut, symbol: "chevron.left", word: "Back") { SettingsPhoneState.shared.leave(AppModel.shared) },
            PhoneKey(id: PhoneKeySet.id(surface, .field), slot: .field, symbol: "magnifyingglass", word: "Find a setting") { SettingsPhoneState.shared.startFinder() },
        ])
    }
}
