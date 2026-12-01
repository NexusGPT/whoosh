import Foundation

/// What waits for the one stack's page to ARRIVE (the undo capsule, M3): runs `then` when no stack transition runs, else at its end (the
/// navigation controller's own coordinator, PhoneBackSwipe.coordinator). On the Mac and with no stack found: at once.
@MainActor
enum PhoneStackSettle {
    /// `then` is told which way it ran (PhoneCapsuleTrace: "transition-ended", "animate-false", "no-coordinator"), so a row can name it.
    static func after(_ then: @escaping @MainActor (String) -> Void) {
        #if os(iOS)
        // `animate` answers false and runs NOTHING when it cannot queue (a transition already ending): then is run at once (the lead, local43
        // and local46: the capsule stood 4 above the foot for 12, its rise of UNDO_RISE_PX never ended: `arrived` was never set)
        if let c = PhoneBackSwipe.shared.coordinator {
            if !c.animate(alongsideTransition: nil, completion: { _ in then("transition-ended") }) { then("animate-false") }
            return
        }
        #endif
        then("no-coordinator")
    }
}
