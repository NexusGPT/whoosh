import SwiftUI

/// What the AI model rows say, once: the Settings part's home and probe read these (the hub page that drew them is gone).
@MainActor
enum SettingsPhoneAI {
    static let needs: [AINeed] = [.writing, .decision]

    static func title(_ n: AINeed) -> String { n == .writing ? SettingsPhoneWords.writingModel : SettingsPhoneWords.decisionModel }

    /// Which model does the job: the connected provider for writing, Laya, Jev or the rules for deciding.
    static func name(_ n: AINeed, _ m: AppModel) -> String {
        switch n {
        case .writing: return AISetupStatus.shared.status(.writing).detail
        default:
            switch m.core.decisionModel()?.provider {
            case .jev?: return SettingsPhoneWords.jev
            case .rules?: return SettingsPhoneWords.rules
            default: return SettingsPhoneWords.laya
            }
        }
    }

    /// True while every model the phone shows is usable: the home row shows Ready, else the dot.
    static func allReady() -> Bool { needs.allSatisfy { AISetupStatus.shared.status($0).usable } }
}
