import SwiftUI

/// The reply part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The screen is a push on the root's one stack
/// (`iphone-reply`, opened by `PhoneRouter.shared.openPart` with the message it answers); its keys are registered once with the frame.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it never reads PhoneRouter.shared (the router calls it).
@MainActor
enum ReplyPhoneRegistration {
    static func register() {
        // The full-screen reply. The door: the inbox's first row opens the mail, the mail's reply field opens this screen. Dropped by the stack, it keeps its words as the draft.
        PhoneRegistry.addScreen(surface: "iphone-reply", overlay: "iphone-reply", door: ["iphone-inbox.list.row.0", "iphone-thread.reply"], leave: { ReplyPhoneState.shared.dismissed() }) { argument in ReplyPhoneScreen(argument: argument) }
        PhoneTitles.add(surface: ReplyPhoneIds.surface) { "Reply" }   // the catalogue key the screen's title draws (ReplyPhoneWords.title); read through Words.text by the top line
        ReplyPhoneState.registerReset()
        PhoneRegistry.setUndoSource(ReplyPhoneState.shared)   // the send in its window shows in the frame's one capsule (no capsule of the reply's own)
        // Not read here (the router builds this registration): the watch starts one turn later, when the router exists.
        DispatchQueue.main.async { MainActor.assumeIsolated { ReplyPhoneState.shared.watchRoute() } }
        PhoneFrameKeys.add(surface: ReplyPhoneIds.surface) { ReplyPhoneKeys.set() }
        PhoneBackCounts.coverBack[ReplyPhoneIds.surface] = { ReplyPhoneState.shared.cancel(AppModel.shared) }   // KS1-D: a finger's back on the reply is its Cancel
    }
}
