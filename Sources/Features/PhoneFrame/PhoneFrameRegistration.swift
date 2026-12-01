import SwiftUI

/// The phoneframe part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the phoneframe part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum PhoneFrameRegistration {
    // fixture-reset: none, PhoneFrameState holds only geometry the frame measures from the drawn screen on every layout (context, origin, scale, content, the field's text width); no choice of the person is kept, and a reset that cleared it would leave the frame wrong until the next layout
    static func register() {
        // The frame: once, around the whole root (its one NavigationStack stays the root's).
        PhoneRegistry.setFrame { content in PhoneFrame(content: content) }
        // the day and date words in the app's language, read at each use (a language chosen later follows), "Yesterday" from the catalogue
        PhoneTime.language = { Words.current }
        PhoneTime.yesterday = { Words.text("Yesterday") }
        // The inbox's keys are the inbox part's own (InboxPhoneKeys, registered in InboxPhoneRegistration; lead's note 1 of 19 Nov).
        // The grounds the screens draw edge to edge, for the system's column beside them (red 4, fault 1); every other screen draws the list
        // ground. Each line names the file whose ground it repeats; IP-phoneframe-src.column-ground reads both and turns red when they differ.
        // A part may take its line over into its own registration (docs/lanes/phoneframe.md).
        PhoneFrameGrounds.add(surface: "iphone-mailboxes", ground: .grouped)          // MailboxesPhone/MailboxesPhone.swift
        PhoneFrameGrounds.add(surface: "iphone-settings", ground: .grouped)           // SettingsPhone/SettingsPhoneHome.swift, SettingsPhoneKit.swift
        PhoneFrameGrounds.add(surface: "iphone-labels-contacts", ground: .grouped) {  // LabelsPhone/LabelsListPhone.swift; a label's mail: list
            if case .mail? = LabelsContactsPhoneState.shared.path.last { return .list }
            return nil
        }
    }
}
