#if os(iOS)
import CoreGraphics
import Foundation

/// BG3b (the lead's correction of 1 Dec): the phone's own idle line, `touch: idle` with the settings page's word (`page=`), so the line the Mac
/// compiles (PhoneActLog.touchIdle) keeps its text. PhoneTouchRecord.idleJudge calls this under `#if os(iOS)`, the base call under `#else`.
extension PhoneActLog {
    static func touchIdleOnPhone(x: CGFloat, y: CGFloat, surface: String, arrangement: String, by: String, page: String) {
        emit("touch: idle x=\(Int(x.rounded())) y=\(Int(y.rounded())) surface=\(surface) arr=\(arrangement) by=\(by)\(page.isEmpty ? "" : " page=" + page)")
    }
}

/// The page a touch fell on, on a settings surface only: the AI page's own word cut to its first two parts (`search`, `replies`,
/// `decision.which-tab`, `entry.<page>`: never an entry's id), the root's word when no page is pushed; the settings page (`accounts`, ...,
/// `home`); elsewhere none. Letters, digits, `.` and `-` only.
@MainActor
enum PhoneIdlePage {
    static func word(surface: String, overlay: String?) -> String {
        if surface == SettingsAIPhoneState.surface {
            return String((SettingsAIPhoneState.shared.current?.word ?? SettingsAIPhoneState.shared.rootWord).split(separator: ".").prefix(2).joined(separator: "."))
        }
        if surface == "iphone-settings" || overlay == "iphone-settings" { return SettingsPhoneState.shared.current?.rawValue ?? "home" }
        return ""
    }
}
#endif
