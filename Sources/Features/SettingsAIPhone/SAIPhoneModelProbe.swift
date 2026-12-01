import Foundation

/// UNIT LM1 S1: the socket's row `iphone-settings-ai.lm`: the language model as PhoneLanguageModel holds it (a read answers what is held; it never
/// reads the disk): its state's code, the line's value, the state area's sentence, the controls the state draws, the facts and the "More models" line.
@MainActor
enum SAIPhoneModelProbe {
    static func rows(_ m: AppModel) -> [ControlRow] {
        #if os(iOS)
        let lm = PhoneLanguageModel.shared
        let s = lm.state
        var row: ControlRow = ["ax": "iphone-settings-ai.lm", "state": SAIPhoneModelWords.key(s), "value": SAIPhoneModelLine.value, "words": SAIPhoneModelWords.sentence(s),
                               "controls": SettingsAIPhoneModelPage.controls(s), "owner_paused": lm.ownerPaused, "apple_ready": lm.appleReady, "apple_words": lm.appleWords, "can_answer": lm.canAnswer,
                               "model": lm.shownSpec.name, "size": ModelInstallState.size(lm.shownSpec.totalBytes), "licence": lm.shownSpec.licence,
                               "stays": SAIPhoneModelWords.onThisPhone, "more": [["name": SAIPhoneModelWords.inkling, "value": SettingsAIPhoneWords.comingSoon, "control": false]]]
        switch s {
        case .downloading(let r, let t), .paused(let r, let t): row["received"] = r; row["total"] = t
        default: row["received"] = 0; row["total"] = lm.shownSpec.totalBytes
        }
        return [row]
        #else
        return []
        #endif
    }
}
