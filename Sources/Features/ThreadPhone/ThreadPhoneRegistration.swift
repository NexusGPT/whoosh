import SwiftUI

/// The openmail part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the openmail part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum ThreadPhoneRegistration {
    static func register() {
        // The open mail (PhoneRoute.thread); dropped by the stack, it forgets its message as its own Back does.
        PhoneRegistry.addScreen(surface: "iphone-thread", overlay: "iphone-thread", door: ["iphone-inbox.list.row.0"], leave: { ThreadPhoneState.shared.dismissed() }) { _ in ThreadPhoneScreen() }
        // Its pages (screens 26 and 27), drawn by the root's one stack after the mail's route; ThreadPhoneState.pages stays their truth.
        PhoneRegistry.addPages(owner: "iphone-thread", read: { ThreadPhoneState.shared.pages }, write: { ThreadPhoneState.shared.pages = $0 }) { page in
            ThreadPhonePage(page: page)
        }
        // Its keys, once: the frame draws Done, the field, More (the foot bar on a phone, the side column on a closed Duo).
        PhoneFrameKeys.add(surface: ThreadPhoneKeys.surface) { ThreadPhoneKeys.set() }
        // Its ground: the mail and its Files page are on the list's paper (screen 26 is a plain `.scr`, its card outlined: 3cd29547d).
        // A file's preview (screen 27) stands on the grouped ground (ThreadPreviewPage), so the frame lays that ground under the whole screen, the
        // closed Duo's column included, as Mailboxes does (9a7fc0349: the page grey to the column, the column white, a hard edge between).
        PhoneFrameGrounds.add(surface: ThreadPhoneKeys.surface, ground: .list) {
            if case .preview? = ThreadPhoneState.shared.pages.last { return .grouped }
            return nil
        }
        // Its title for the frame's top line: what a screen pushed over the open mail (Files, a preview) names as its parent. The catalogue's
        // "The mail", the word the Files page's back already says (ThreadPhoneWords.theMail); no new sentence.
        PhoneTitles.add(surface: ThreadPhoneKeys.surface) { "The mail" }
        // Its test reset hook (ThreadPhoneReset.swift): the screen state back to launch on `fixture reset`.
        ThreadPhoneReset.register()
    }
}
