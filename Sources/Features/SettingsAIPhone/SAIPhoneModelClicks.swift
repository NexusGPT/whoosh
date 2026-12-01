import SwiftUI

/// UNIT LM1 S1: the click doors of the language model's line and page, by id. Each calls the act its drawn control calls (PhoneLanguageModel), and
/// answers false when its control is not on screen now (the page's acts answer on the page only, each in the state that draws it).
@MainActor
enum SAIPhoneModelClicks {
    private static let P = "iphone-settings-ai."

    /// The line's tap: the page "Language model".
    static func open() { SettingsAIPhoneState.shared.open(.lm) }

    static func all() -> [String: (AppModel) -> Bool] {
        #if os(iOS)
        let lm = PhoneLanguageModel.shared
        let onPage = { SettingsAIPhoneState.shared.current == .lm }
        return [
            P + "agents.lm": { _ in open(); return true },
            P + "lm.download": { _ in onPage() && lm.download() },
            P + "lm.pause": { _ in onPage() && lm.pause() },
            P + "lm.resume": { _ in onPage() && lm.resume() },
            P + "lm.cancel": { _ in onPage() && lm.cancel() },
            P + "lm.remove": { _ in onPage() && lm.remove() },
            P + "lm.retry": { _ in onPage() && lm.retry() },
        ]
        #else
        return [:]
        #endif
    }
}
