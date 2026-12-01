import Foundation

/// Why Apple Intelligence cannot answer, with the one sentence the Settings pane shows for each reason.
/// The real backend and the rig's armed backend read these same sentences, so what a test sees is what an owner sees.
public enum AppleReason: String, CaseIterable, Sendable {
    case osTooOld = "os_too_old"
    case deviceNotEligible = "device_not_eligible"
    case notEnabled = "not_enabled"
    case modelNotReady = "model_not_ready"
    case other = "other"

    public var words: String {
        switch self {
        case .osTooOld: return Words.text("Apple Intelligence needs macOS 26 or iOS 26. Update this device to use the on-device model.")
        case .deviceNotEligible: return OnDevicePlaceWords.appleNotEligible   // the device's own word (UNIT LM1 S2a)
        case .notEnabled: return OnDevicePlaceWords.appleOff
        case .modelNotReady: return Words.text("Apple Intelligence is still downloading its model. Try again in a few minutes.")
        case .other: return OnDevicePlaceWords.appleNotNow
        }
    }
}
