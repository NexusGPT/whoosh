import SwiftUI

/// UNIT LM1 S1: the provider card's FIRST line on the AI and agents page (drawing 58's card, the design of 29 Nov): "On this iPhone", the phone's
/// own model, and at the right its state in two words at most (SAIPhoneModelWords.value). A tap opens the page "Language model". Said in words,
/// never faded. The Mac draws nothing here (its provider row is its own, OnDeviceRows).
struct SAIPhoneModelLine: View {
    /// True where the line is drawn (the phone): the provider lines under it then draw their hairline from the first one on.
    static var shown: Bool {
        #if os(iOS)
        return true
        #else
        return false
        #endif
    }

    var body: some View {
        #if os(iOS)
        Button { guard PhoneLinePress.allowed() else { return }; SAIPhoneModelClicks.open() } label: {
            SAILineBody(title: SAIPhoneModelWords.onThisPhone, trail: .value(Self.value), chevron: true) { SAITile(symbol: "iphone") }
                .contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .whooshAx("iphone-settings-ai.agents.lm")
        #else
        EmptyView()
        #endif
    }

    /// The Writer's menu entry "On this iPhone" (step S2), while the phone can write (Apple Intelligence or the downloaded model); none on the Mac.
    static var writerChoices: [AISettingsStore.ModelChoice] {
        #if os(iOS)
        guard PhoneLanguageModel.shared.canAnswer else { return [] }
        return [AISettingsStore.ModelChoice(provider: AiProvider(id: "local", name: SAIPhoneModelWords.onThisPhone, models: ["on-device"], connected: true, keychain: nil), model: "on-device")]
        #else
        return []
        #endif
    }

    #if os(iOS)
    static var value: String {
        let lm = PhoneLanguageModel.shared
        return SAIPhoneModelWords.value(appleReady: lm.appleReady, state: lm.state)
    }
    #endif
}
