import Foundation
import Observation

/// "Quick start" › "Show again" (SPEC A170, screen 65): the quick start again from step 1 over the inbox. The seen flag keeps its value, so a later
/// launch still opens it by itself only when it never finished. The flow is the quick start part's (WelcomePhone); this part only calls its door,
/// `WelcomePhoneFlow.showAgain(_:)`, which lands with the quick start part's merge (the hunk is in _captures/settings/outside-owns.patch).
@MainActor @Observable
final class SettingsPhoneQuickStart {
    static let shared = SettingsPhoneQuickStart()
    static let ax = "iphone-settings.general.quick-start"

    private(set) var calls = 0

    /// The seen flag as the welcome part keeps it. Read, never written, by this part.
    var seen: Bool { UserDefaults.standard.bool(forKey: WelcomePhoneFlow.doneKey) }

    /// `fixture reset`: the press counter goes back to none (the seen flag is the welcome part's and stays).
    func fixtureReset() { calls = 0 }

    @discardableResult
    func showAgain(_ m: AppModel) -> Bool {
        calls += 1
        WelcomePhoneFlow.shared.showAgain(m)
        return true
    }
}
