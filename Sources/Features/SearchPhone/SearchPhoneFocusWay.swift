import Foundation

/// UNIT T6.2, T6.3 (the lead's order of 28 Nov; the owner; the search's open: one pass of 422 to 511 ms, the keyboard
/// asked inside it): when the search OPENS, its field's focus (the keyboard) is asked after the press's frame is committed, through the app's own
/// after-commit helper as MessageBodyHost does (SearchAfterCommit: a main-queue block that falls due in the act's own turn runs before the commit;
/// the empty block gives the loop one more turn). A test copy launched with `--rig-focus-same-turn` asks it in the press's pass as before, so one
/// build measures both. A Release iPhone build reads no test input.
@MainActor
enum SearchPhoneFocusWay {
    static let sameTurnSwitch: Bool = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return false }
        return info.arguments.contains("--rig-focus-same-turn")
        #else
        return false
        #endif
    }()

    /// "commit" (the focus after the press's frame) or "turn" (the test switch: in the press's pass).
    static var word: String { sameTurnSwitch ? "turn" : "commit" }

    /// The way of THIS field: only the search's own field, without the switch, waits for the commit.
    static func sameTurn(_ surface: String) -> Bool { surface != SearchPhoneKeys.surface || sameTurnSwitch }

    /// A find field appears: `apply` sets its focus from the screen's flag, at once for every other field (the field's own `.task` asks again
    /// after a yield), after the commit for the search's, and `again` once more in the turn after that ask, if the first was lost (the field
    /// not yet in its window: the opened Duo's first open, 23 Nov).
    static func ask(_ surface: String, _ apply: @escaping @MainActor () -> Void, again: @escaping @MainActor () -> Void) {
        guard !sameTurn(surface) else { PhoneActLog.mark(.focusAsked); apply(); return }
        SearchAfterCommit.run { PhoneActLog.mark(.focusAsked); apply(); DispatchQueue.main.async { again() } }
        DispatchQueue.main.async {}
    }
}
