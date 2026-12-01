import SwiftUI

/// Round 21: while the quick start is up, the stack drawn under the veil writes its own word when it appears (InboxPhoneScreen.swift:75
/// writes "iphone-inbox" while the stack's top is the inbox). That word is false then: the frame would draw the inbox's keys over the welcome
/// (PhoneFrame.swift draws its keys OVER the app) and the socket would name the wrong screen. The welcome takes its word back in the same
/// update, for the stack's words only.
/// Attached to the step host, a sibling of the stack and present only while the quick start is up: a write of the screen word redraws the
/// host, never the stack's parent (round 17 read the word in WelcomePhoneRoot's body, so every push redrew the stack's parent; trial C).
struct WelcomeWordGuard: ViewModifier {
    let m: AppModel

    func body(content: Content) -> some View {
        content.onChange(of: m.surface) { _, word in
            if WelcomePhoneRoot.stackWords.contains(word), WelcomePhoneRoot.shows(m) { m.surface = WelcomePhoneFeature.surface }
        }
    }
}
