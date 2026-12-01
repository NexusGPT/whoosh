import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// The door to Whoosh's page in the iPhone's own Settings (screen 73): one row in General, one call of the system's open-settings address.
/// A test copy (WHOOSH_SOCKET_DIR set, the rig's socket) records the call and does not leave the app, so the drive keeps its screen.
/// The check reads `calls` and `url` through `iphone-settings.outside` (checks/systemsettingsphone-check.py).
@MainActor
final class SettingsPhoneOutside {
    static let shared = SettingsPhoneOutside()
    private(set) var calls = 0
    private(set) var url = ""
    #if os(macOS) || DEBUG   // root round 15e: no test name and no test engine in a Release iPhone build
    private let testCopy = !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty
    #else
    private let testCopy = false
    #endif

    /// `fixture reset`: the recorded calls and address go back to none.
    func fixtureReset() { calls = 0; url = "" }

    func open() {
        #if canImport(UIKit)
        let target = UIApplication.openSettingsURLString
        #else
        let target = "app-settings:"
        #endif
        calls += 1
        url = target
        #if canImport(UIKit)
        if !testCopy, let u = URL(string: target) { UIApplication.shared.open(u) }
        #endif
    }
}

/// The row after General's pages: the same row as theirs, with the arrow that leaves the app in place of the chevron.
struct SettingsPhoneOutsideRow: View {
    var body: some View {
        Button { guard PhoneLinePress.allowed() else { return }; SettingsPhoneOutside.shared.open() } label: {
            HStack(spacing: WhooshSpacing.s12) {
                PhonePaneIcon(symbol: "gearshape")
                Text(SettingsPhoneWords.iphoneSettings).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                Image(systemName: "arrow.up.forward").font(.system(size: PhoneType.footnote.size, weight: .semibold)).foregroundStyle(WhooshPalette.tertiaryLabel)
            }
            .phoneGroupRow().contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .accessibilityIdentifier("iphone-settings.row.outside")
    }
}

extension SettingsPhoneProbe {
    /// The row's facts: its word in the language the app speaks now, its group, its place after the pages, how often the door was called, the last address.
    static func outside(_ m: AppModel) -> [ControlRow] {
        let o = SettingsPhoneOutside.shared
        return [["ax": "iphone-settings.outside", "title": SettingsPhoneWords.iphoneSettings, "group": "general",
                 "index": SettingsPhoneGroup.items.count, "calls": o.calls, "url": o.url]]
    }
}
