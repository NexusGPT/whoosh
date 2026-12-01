import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// The keyboard's top edge, read from the system's own notice (UIResponder.keyboardDidChangeFrameNotification, its end frame), never from a safe
/// area inset (the frame reads none, IP-phoneframe-src.no-inset-read). 20 Nov (lead, the search pictures `open` and `offers`): the raised find field
/// was drawn behind the keyboard while in `pill` it stood above it. The top is served by the state row (`keyboard_top`, global points; the
/// screen's height while the keyboard is down), so a driven case compares it with the field's box (`find_field_y` + `find_field_h`).
///
/// `PhoneKeyboardWatch.pass`: when on, the frame's body reads the keyboard's top, so each change of the keyboard's frame asks for one more layout
/// pass of the frame and its foot bar (no timer). OFF until a phone run shows it moves the bar: the hypothesis that the bar takes the keyboard's
/// inset only at a later pass is not decided.
enum PhoneKeyboardWatch {
    static let pass = false
    /// N6.1 (unit N6): the notices not taken (their frame was no place on this screen) and the last of them (y, height), served as
    /// `keyboard_notices_ignored` and `keyboard_ignored_last`.
    @MainActor static var ignored = 0
    @MainActor static var ignoredLast: (y: Double, height: Double) = (0, 0)

    #if os(iOS)
    /// The keyboard's end frame from its notice: the device's height (the window scene's screen) and the keyboard's own box in device points; a
    /// box at or below the screen's bottom is a keyboard that is down: 0 and 0 (lead, 20 Nov: `keyboard_y`, `keyboard_h`, `device_h`).
    @MainActor static func take(_ note: Notification) {
        let end = (note.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue ?? .zero
        // N6.1 (unit N6; the door's ring of s214a: a keyboard top 85.76 points above the screen during the hinge's screen change, then the foot's
        // bar 128.5 points taller than the screen): a keyboard whose top is above the screen's top, or that lies wholly above the screen, is no place on this
        // screen. It writes nothing: the keyboard's place stays what the last notice on the screen said
        if end.height > 0, end.minY < 0 || end.maxY <= 0 { ignored &+= 1; ignoredLast = (Double(end.minY), Double(end.height)); return }
        // the height of the screen the app is drawn on: its key window's (the lead, local45 on the real closed Duo: the first scene's screen is
        // not the closed screen there, the keyboard at 374 read as down, keyboard_h 0, the reply's tools placed by the keyboard-down rule)
        let device = window?.height ?? UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first?.screen.bounds.height ?? 0
        let up = end.height > 0 && (device == 0 || end.minY < device)
        PhoneFrameState.shared.setKeyboard(y: up ? end.minY : 0, height: up ? end.height : 0, device: device)
    }
    #endif

    /// The whole screen's box in global points: the app's window (global coordinates are the window's), its home area included. The hidden run
    /// on the build of 20:38 (56b67c643): a clear layer `ignoresSafeArea` in the frame's background still ended on the home area's line (the
    /// foot read 8 above it, not 42 above the screen's bottom), so the box comes from the window itself. Nil off the phone (the Mac: the layer).
    @MainActor static var window: CGRect? {
        #if os(iOS)
        return PhoneWindowAnchor.window?.bounds   // the window the phone's root sits in (WindowControl.swift), never through the shared application
        #else
        return nil
        #endif
    }
}

extension View {
    @ViewBuilder
    func phoneKeyboardWatch() -> some View {
        #if os(iOS)
        // the keyboard's WILL notice, in an animation of its own duration (D2, lead m11: the closed Duo's raised tools line came on the last
        // frame): what stands on the keyboard rides up and down with it; the DID notice confirms the end
        onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)) { note in
            let seconds = note.userInfo?[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0
            PhoneActLog.mark(.kbdNote)   // T6.1
            withAnimation(seconds > 0 ? .spring(duration: seconds, bounce: 0) : nil) { PhoneKeyboardWatch.take(note) }
            // going DOWN (a send, a Cancel): a key's box reported while the keyboard carries it away is not kept (keptKeyFrame); going up, the
            // box the key reports is where it will stand, and is kept
            if PhoneFrameState.shared.keyboardHeight == 0 { PhoneFrameState.shared.keyboardMoves(for: seconds) }
        }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardDidChangeFrameNotification)) { note in PhoneKeyboardWatch.take(note) }
        #else
        self
        #endif
    }
}

extension View {
    /// A find field's keyboard: lowercase, no autocorrection (the drawn keyboard of frames 18 and 19 is lowercase; a sender's name or an address
    /// must not be "corrected"). iOS only: the Mac's field takes no such setting.
    @ViewBuilder
    func phoneFindTyping() -> some View {
        #if os(iOS)
        textInputAutocapitalization(.never).autocorrectionDisabled()
        #else
        autocorrectionDisabled()
        #endif
    }
}
