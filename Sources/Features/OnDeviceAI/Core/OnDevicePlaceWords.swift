import Foundation

/// UNIT LM1: the sentences the Mac and the iPhone share in the on-device install, each naming the device it runs on (the owner's rule: no Mac
/// word on the phone). One sentence per member; the platform picks the key, so each language reads its own device's word.
enum OnDevicePlaceWords {
    /// The installer's free-space refusal (ModelInstaller.start): what the model needs more and what the device has free.
    static func noSpace(_ need: String, _ free: String) -> String {
        #if os(iOS)
        Words.text("Not enough space: the model needs %@ more and this iPhone has %@ free.", need, free)
        #else
        Words.text("Not enough space: the model needs %@ more and this Mac has %@ free.", need, free)
        #endif
    }

    /// AppleReason.deviceNotEligible (step S2a).
    static var appleNotEligible: String {
        #if os(iOS)
        Words.text("This iPhone does not support Apple Intelligence, so the on-device model is not available here.")
        #else
        Words.text("This Mac does not support Apple Intelligence, so the on-device model is not available here.")
        #endif
    }

    /// AppleReason.notEnabled: the phone's app is Settings, the Mac's System Settings (step S2a).
    static var appleOff: String {
        #if os(iOS)
        Words.text("Apple Intelligence is turned off. Turn it on in Settings, then Apple Intelligence and Siri.")
        #else
        Words.text("Apple Intelligence is turned off. Turn it on in System Settings, then Apple Intelligence and Siri.")
        #endif
    }

    /// AppleReason.other (step S2a).
    static var appleNotNow: String {
        #if os(iOS)
        Words.text("Apple Intelligence is not available on this iPhone right now.")
        #else
        Words.text("Apple Intelligence is not available on this Mac right now.")
        #endif
    }
}
