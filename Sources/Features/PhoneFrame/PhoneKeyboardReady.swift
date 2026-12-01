#if os(iOS)
import UIKit
#endif
import Foundation

/// UNIT T6.7 (the lead's order of 28 Nov; the devices: a launch's FIRST open of the search pays about half a second once, the system's keyboard
/// made for the first time: 611 ms in a later pass on the closed Duo, 654 ms in the act's own pass on the opened Duo). BEHIND A TEST SWITCH,
/// default off: a test copy launched with `--rig-keyboard-ready` makes the keyboard ready ONCE per launch, at rest, before any press:
/// - when: at the first idle point after the commit that follows the launch's start line (PhoneActLog.writeStart: the list drawn), so never
///   inside the launch's first frame, a touch or a scroll's turn; and only while no field holds the keyboard;
/// - how: a text field of one point, invisible (alpha 0) and off the window's bounds, takes the first responder and gives it back in the same
///   main-thread call, then leaves the window; the system's keyboard is loaded and never laid on the screen (GUESS, the device's film says);
/// - its notices: a show and a hide may reach PhoneKeyboardWatch in that same turn; the frame's keyboard values end where they were (0), so the
///   turn draws no lift (GUESS, the film says);
/// - the field takes the search field's traits (no autocapitalisation, no autocorrection: phoneFindTyping), so the keyboard made is that one.
/// One line on the log: `ui: kbd ready ms=<the call's own time>`. A Release iPhone build reads no test input.
@MainActor
enum PhoneKeyboardReady {
    static let asked: Bool = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return false }
        return info.arguments.contains("--rig-keyboard-ready")
        #else
        return false
        #endif
    }()
    private static var started = false

    /// The launch's start line was written (PhoneActLog.writeStart): once, with the switch, at the next idle point after the commit.
    static func startIfAsked() {
        guard asked, !started else { return }
        started = true
        SearchAfterCommit.run { makeReady() }
        DispatchQueue.main.async {}
    }

    private static func makeReady() {
        #if os(iOS)
        guard UIApplication.shared.applicationState == .active, PhoneFrameState.shared.keyboardHeight == 0, let window = PhoneWindowAnchor.window else { return }
        let t0 = CFAbsoluteTimeGetCurrent()
        let field = UITextField(frame: CGRect(x: -100, y: -100, width: 1, height: 1))
        field.alpha = 0
        field.isAccessibilityElement = false
        field.autocapitalizationType = .none
        field.autocorrectionType = .no
        window.addSubview(field)
        field.becomeFirstResponder()
        field.resignFirstResponder()
        field.removeFromSuperview()
        let ms = Int(((CFAbsoluteTimeGetCurrent() - t0) * 1000).rounded())
        PhoneActLog.searchRest("ui: kbd ready ms=\(ms)")   // the log's one door for a part's own line (PhoneActLog.emit)
        #endif
    }
}
