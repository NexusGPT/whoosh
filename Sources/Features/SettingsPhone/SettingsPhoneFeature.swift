import SwiftUI

/// The iPhone Settings' registrations: rows, clicks and the screen's slot register here, never in a hub.
/// ax ids follow `<surface>.<region>[.<element>...][.<index>]` (checks/settingsphone-check.py). Every drawn control carries the id of its act.
/// Reached from the Mailboxes screen's foot (`overlay = "iphone-settings"`); the host draws `view(for: SurfaceSlot("iphone-settings"))`.
public enum SettingsPhoneFeature: FeatureModule {
    public static let id = "settingsphone"
    public static let surfaces: [String] = ["iphone-settings"]

    static var state: SettingsPhoneState { .shared }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-settings.nav": { m in SettingsPhoneProbe.nav(m) },
            "iphone-settings.title": { m in SettingsPhoneProbe.title(m) },
            "iphone-settings.pages": { m in SettingsPhoneProbe.pages(m) },
            "iphone-settings.find": { m in SettingsPhoneProbe.find(m) },
            "iphone-settings.sync": { m in SettingsPhoneProbe.sync(m) },
            "iphone-settings.accounts": { m in SettingsPhoneProbe.accounts(m) },
            "iphone-settings.account": { m in SettingsPhoneProbe.account(m) },
            "iphone-settings.notices": { m in SettingsPhoneProbe.notices(m) },
            "iphone-settings.swipes": { m in SettingsPhoneProbe.swipes(m) },
            "iphone-settings.general": { m in SettingsPhoneProbe.general(m) },
            "iphone-settings.about": { m in SettingsPhoneProbe.about(m) },
            "iphone-settings.language": { m in SettingsPhoneProbe.language(m) },
            "iphone-settings.appearance": { m in SettingsPhoneProbe.appearance(m) },
            "iphone-settings.outside": { m in SettingsPhoneProbe.outside(m) },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] { SettingsPhoneClicks.all() }

    /// The finder's field takes the socket's `type` while it is open, as a real keyboard would: the text is added to what was typed.
    public static func hasFocus(_ m: AppModel) -> Bool { m.surface == SettingsPhoneKeys.surface && (state.finding || signatureFocused) }
    private static var signatureFocused: Bool { if case .signature? = AccountsSession.shared.fieldFocus { return state.current == .account }; return false }
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        guard hasFocus(m) else { return false }
        if state.finding { state.query += text; return true }
        return AccountsSession.shared.typeIntoField(text)
    }

    public static func view(for slot: SurfaceSlot) -> AnyView? {
        slot.id == "iphone-settings" ? AnyView(SettingsPhoneRoot()) : nil
    }
}
