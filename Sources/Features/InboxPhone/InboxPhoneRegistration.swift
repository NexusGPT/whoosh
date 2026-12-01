import SwiftUI

/// The inbox part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the inbox part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum InboxPhoneRegistration {
    static func register() {
        // The inbox: the stack's first push (PhoneRoute.inbox). Its emblems key shows Mailboxes, the stack's root.
        // `leave`: the stack drops the inbox (system Back, a link over it): select mode, the peek and the menus end with it.
        PhoneRegistry.addScreen(surface: "iphone-inbox", overlay: nil, door: ["iphone-inbox.back", "iphone-mailboxes.all"], leave: { InboxPhoneState.shared.endModes() }) { _ in InboxPhoneScreen { PhoneRouter.shared.showMailboxes() } }
        // The inbox's keys for the frame (lead's note 1): this part's own set. The frame's first set leaves with the outside-owns patch;
        // until it is applied, the frame's set is registered first and this one is named in PhoneRegistry.conflicts.
        PhoneFrameKeys.add(surface: InboxPhoneActs.surface) { InboxPhoneKeys.set() }
        // The inbox's own ground for the system's column beside it (lead's note 5): the list's paper, as InboxPhoneScreen draws it.
        PhoneFrameGrounds.add(surface: InboxPhoneActs.surface, ground: .list)
        // The inbox's title for the top line of a screen pushed on it (the frame's registry, PhoneTopLine.swift): the same words its title draws.
        PhoneTitles.add(surface: InboxPhoneActs.surface) { InboxPhoneState.shared.title(AppModel.shared) }
        // The one undo capsule is the frame's (PhoneUndoHost, root/frame 991cd36b5): the inbox's state is its source.
        PhoneRegistry.setUndoSource(InboxPhoneState.shared)
        // `fixture reset` (a test copy only) puts the inbox's own view state back, as the mailboxes part does for its own (MailboxesPhoneState).
        // queue nil: the block runs on the posting thread at once, the main actor (FixtureEvents posts there).
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { InboxPhoneState.shared.fixtureReset() }
        }
    }
}

/// The inbox's undo state as the frame's capsule reads it (PhoneUndoHost.swift): the note, the refusal, Undo, its end, the refusal's end.
extension InboxPhoneState: PhoneUndoSource {
    var undoNote: PhoneUndoNote? { undo.map { PhoneUndoNote(verb: $0.verb, sender: $0.sender, at: $0.at) } }
    var undoFailure: String? { failure }
    func undoLastAct() { _ = undoLast(AppModel.shared) }
    func expireUndoNote() { expireUndo() }
    func clearUndoFailure() { clearFailure() }
}
