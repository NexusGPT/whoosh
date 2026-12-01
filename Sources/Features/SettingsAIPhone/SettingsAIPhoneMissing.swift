import Foundation

/// One missing-setup line in the phone's words: what is missing, whether a download is going (with its share), and the machine word of the cause.
struct SAIMissingLine: Equatable {
    let need: AINeed
    let reason: String
    let words: String
    let working: Bool
    let fraction: Double?
}

/// Which AI control has no model, and the one line that says so (SPEC A127, design W1). It reads `AISetupStatus`, the ONE read model of what is
/// missing, and words each cause for the phone: the Mac's sentences say "on this Mac", and a Mac word never stands on the phone. A need that is met
/// draws nothing (nil). The decision model on the phone follows the engine the owner chose: "My Mac decides" needs a paired Mac and no model here.
@MainActor
enum SettingsAIPhoneMissing {
    static func line(_ need: AINeed, _ m: AppModel) -> SAIMissingLine? {
        let x = AISetupStatus.shared.status(need)
        if need == .decision, AISettingsStore.shared.shownEngine == .local {
            guard SettingsPhoneSync.read(m).phase == .unpaired else { return nil }
            return SAIMissingLine(need: need, reason: "mac-unpaired", words: SettingsAIPhoneWords.noMacForModel, working: false, fraction: nil)
        }
        if x.usable { return nil }
        return SAIMissingLine(need: need, reason: x.reason, words: words(need, x), working: x.state == .working, fraction: x.progress)
    }

    /// The sentence for a need that is not ready. Only the causes that name a Mac are re-worded; the others are the shared sentences.
    private static func words(_ need: AINeed, _ x: AINeedStatus) -> String {
        switch x.reason {
        case "meaning-missing": return SettingsAIPhoneWords.searchModelMissing
        case "laya-missing", "laya-failed", "laya-downloading": return SettingsAIPhoneWords.phoneModelMissing
        default: return x.words
        }
    }

    /// Every need with its line, for the socket (`iphone-settings-ai.missing`): the check reads the amber dot and the sentence from here.
    static func all(_ m: AppModel) -> [SAIMissingLine] {
        [AINeed.writing, .decision, .meaning].compactMap { line($0, m) }
    }
}
