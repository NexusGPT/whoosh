import Foundation

/// Every word the open mail shows, from the catalogue through `Words.text` (the app's language, switchable without a restart). A key the
/// catalogue lacks shows as its English text until the i18n lane adds it; the new keys are listed in docs/lanes/openmail.md. A name the
/// Mac already uses is reused ("Original colours", "Full mail", "Its words", "Why here?", "Snooze").
enum ThreadPhoneWords {
    static var notDownloaded: String { Words.text("Not downloaded yet") }
    static var copy: String { Words.text("Copy") }
    static var copied: String { Words.text("Copied") }
    static var signInCode: String { Words.text("Sign-in code") }
    static var reply: String { Words.text("Reply") }
    static var archive: String { Words.text("Archive") }
    static var snooze: String { Words.text("Snooze") }
    static var pin: String { Words.text("Pin") }
    static var unpin: String { Words.text("Unpin") }
    static var more: String { Words.text("More") }
    static var allInboxes: String { Words.text("All inboxes") }
    /// Ruling R11: the Back key names where Back lands, read when it is drawn: the search still up under the mail (the router's path holds
    /// it): the Mac's own word for that list, "Results" (SearchMacRows.swift:130); else the list's own title (the inbox's, InboxPhoneState).
    @MainActor static func backWord(_ m: AppModel) -> String {   // reads PhoneRouter.shared and InboxPhoneState.shared, both main-actor
        PhoneRouter.shared.nav.searching ? Words.text("Results") : InboxPhoneState.shared.title(m)
    }
    static var save: String { Words.text("Save") }
    static var done: String { Words.text("Done") }
    static var unread: String { Words.text("Unread") }
    static var markUnread: String { Words.text("Mark unread") }
    static var label: String { Words.text("Label") }
    static var labels: String { Words.text("Labels") }
    static var whyHere: String { Words.text("Why here?") }
    static var note: String { Words.text("Note") }
    static var files: String { Words.text("Files") }
    static var theMail: String { Words.text("The mail") }
    static var notePlaceholder: String { Words.text("A private note on this thread") }
    static var unavailableTitle: String { Words.text("This message is not here") }
    static var unavailableLine: String { Words.text("It may have left the inbox. Go back to the list.") }
    static var copyAddress: String { Words.text("Copy the address") }
    static var showRest: String { Words.text("Show the rest of the mail") }
    static var hideRest: String { Words.text("Hide the rest of the mail") }
    static var noTrackers: String { Words.text("No trackers") }
    static var snoozeUntil: String { Words.text("Snooze until") }
    static var pickDate: String { Words.text("Pick a date…") }
    static var openLabel: String { Words.text("Open the label") }
    static var wrongMoveIt: String { Words.text("Wrong? Move it") }
    static var noLabels: String { Words.text("No labels yet.") }
    static var onThisPhone: String { Words.text("on this iPhone") }
    static var notOnThisPhone: String { Words.text("not on this iPhone yet") }
    static var picturesAndVideos: String { Words.text("Pictures and videos") }
    static var otherFiles: String { Words.text("Other files") }
    static var replyAll: String { Words.text("Reply all") }
    static var forward: String { Words.text("Forward") }
    static var newMessage: String { Words.text("New message") }
    static var junk: String { Words.text("Junk") }
    static var blockSender: String { Words.text("Block sender") }
    static var block: String { Words.text("Block") }
    static var cancel: String { Words.text("Cancel") }
    static func blockTitle(_ address: String) -> String { Words.text("Block %@?", address) }
    static var blockLine: String { Words.text("New mail from this address goes to Junk when it arrives. This mail stays where it is.") }
    /// Unit A1: the preview page's wait, the quick start's own key (WelcomePhoneWords.swift:106).
    static var downloading: String { Words.text("Downloading…") }
    static var tryAgain: String { Words.text("Try again") }
    /// Unit A1 (ruling A1.6, the owner's words): the one sentence of a failed fetch, in the app's language only; the
    /// engine's reason never shows (the socket's row keeps it for the check).
    static var downloadFailed: String { Words.text("The download failed. Tap Try again.") }
    static func to(_ names: String) -> String { Words.text("To %@", names) }
    static func toMe(_ time: String) -> String { Words.text("to me · %@", time) }
    static func replyTo(_ name: String) -> String { Words.text("Reply to %@…", name) }
    /// The field while a draft of this mail is kept (drawing 38 "Continue draft…"): the Mac's catalogue word, the field's trailing dots.
    static var continueDraft: String { Words.text("Continue draft") + "…" }
    static func position(_ i: Int, _ n: Int) -> String { Words.text("%@ of %@", i, n) }
    static func create(_ name: String) -> String { Words.text("Create “%@”", name) }   // the catalogue's key (curly quotes), as the Mac's
    static func fileCount(_ n: Int) -> String { n == 1 ? Words.text("1 file") : Words.text("%@ files", n) }
    static func inLabel(_ name: String) -> String { Words.text("This mail is in %@.", name) }
    /// A mail is placed by at most three steps (entry, AI, exit): one whole sentence each, as frame 31 writes "Three steps put it there.".
    static func steps(_ n: Int) -> String {
        switch n {
        case ...1: Words.text("One step put it there.")
        case 2: Words.text("Two steps put it there.")
        default: Words.text("Three steps put it there.")
        }
    }
    static func codeLine(_ code: String) -> String { signInCode + " " + code }
    // the header's keys (`.kv b`)
    static var from: String { Words.text("From") }
    static var toKey: String { Words.text("To") }
    static var cc: String { Words.text("Cc") }
    static var date: String { Words.text("Date") }
    static var on: String { Words.text("On") }
}
