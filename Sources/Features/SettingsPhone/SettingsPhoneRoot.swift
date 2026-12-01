import SwiftUI

/// The iPhone Settings: the Mailboxes screen's foot sets `overlay = "iphone-settings"`, and the host draws this view for that slot
/// (`SettingsPhoneFeature.view(for:)`, slot id "iphone-settings"). It is the home list only: each page is drawn by the phone's ONE stack after
/// this screen's route (SettingsPhoneRegistration, `PhoneRegistry.addPages`; docs/IPHONE-CONTRACT.md section 1). No NavigationStack here.
public struct SettingsPhoneRoot: View {
    private let m = AppModel.shared

    public init() {}

    public var body: some View {
        SettingsPhoneSchemed { SettingsPhoneHome() }
            .onAppear { SettingsPhoneState.shared.appeared(m) }
    }
}

/// Appearance is applied on the home and on each page: `GeneralStore.apply` restyles the Mac's windows only, so the phone's screens take the
/// pick themselves. The home and its pages are separate screens of the one stack, so each carries it.
struct SettingsPhoneSchemed<Content: View>: View {
    @State private var store = GeneralStore.shared
    @ViewBuilder var content: Content

    var body: some View { content.preferredColorScheme(scheme) }

    private var scheme: ColorScheme? {
        switch store.appearance { case .auto: return nil; case .light: return .light; case .dark: return .dark }
    }
}
