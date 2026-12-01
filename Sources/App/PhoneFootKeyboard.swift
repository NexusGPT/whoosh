import SwiftUI
#if os(iOS)
import UIKit
#endif

/// UNIT SC2g (the lead's ruling of 29 Nov 2026 22:2x; DEPARTURE F6 of docs/lanes/duo-skill-apply.md section 10). "A keyboard is under the foot",
/// read in the layout that lays the keyboard's inset: the bottom inset the frame's outer reader is laid with (PhoneFrame.swift, its one
/// listed read) above the window's own bottom inset (the device's, which never holds the keyboard), both on the half point grid the foot's
/// facts use (FootFacts.now). A yes or no, never stored, never applied as a length. Before it the foot read the keyboard's notice, written into
/// the frame's state, so its body ran one layout after the system's: 3 to 4 layouts per keyboard close on the test Duo (sessions s854, s855),
/// one with this rule (the probe _captures/line-press/kbprobe, form 1). While a finger drags the keyboard down, every inset left is above the
/// window's own, so the foot stays at 0 and comes back once, when no keyboard inset is left; with no keyboard on screen the inset never rises
/// and the foot stands. The Mac has no keyboard inset: never.
enum PhoneFootKeyboard {
    @MainActor static func under(laid bottom: CGFloat) -> Bool {
        #if os(iOS)
        let own = PhoneWindowAnchor.window?.safeAreaInsets.bottom ?? bottom
        return (bottom * 2).rounded() / 2 > (own * 2).rounded() / 2
        #else
        return false
        #endif
    }
}

private struct PhoneFootKeyboardKey: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    /// SC2g: a keyboard is laid under the frame's own foot (PhoneFootKeyboard.under). Set by the frame on PhoneOwnFoot only; nothing else reads it.
    var phoneFootKeyboard: Bool {
        get { self[PhoneFootKeyboardKey.self] }
        set { self[PhoneFootKeyboardKey.self] = newValue }
    }
}
