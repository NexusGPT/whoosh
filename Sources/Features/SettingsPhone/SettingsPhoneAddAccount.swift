import Foundation
import Observation

/// The door to the add-account screen, written by the quick start part (`PhoneRouter.shared.openPart("iphone-add-account")`): "Add your mail",
/// which returns when the engine lists the new account. Settings draws no second add-account screen. `opened` is false while that screen is not
/// registered (it lands in the next merge): the click then answers no, so a build without it fails the check instead of showing a dead row.
@MainActor @Observable
final class SettingsPhoneAddAccount {
    static let shared = SettingsPhoneAddAccount()
    static let surface = "iphone-add-account"
    static let ax = "iphone-settings.row.add-account"

    private(set) var calls = 0
    private(set) var opened = false

    /// True when a part registered the screen.
    static var offered: Bool { PhoneRegistry.screen(surface: surface) != nil }

    /// `fixture reset`: the counters of the row go back to none.
    func fixtureReset() { calls = 0; opened = false }

    @discardableResult
    func open() -> Bool {
        calls += 1
        opened = PhoneRouter.shared.openPart(Self.surface)
        return opened
    }
}
