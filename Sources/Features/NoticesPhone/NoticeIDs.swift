import Foundation

/// The identifiers a notice carries. The notification extension (apps/ios/NotificationService/NotificationCategories.swift) holds the same literals,
/// because it is a separate module; checks/noticesphone-check.py reads both files and fails when they differ.
enum NoticeIDs {
    static let category = "io.nexus.whoosh.message"
    static let codeCategory = "io.nexus.whoosh.code"
    static let reply = "reply"
    static let done = "done"
    static let snooze = "snooze"
    static let copy = "copy"
    /// The keys of a notice's `userInfo`: the mail's id is `NotificationTap.messageKey`; these three ride beside it.
    static let accountKey = "whoosh.account-id"
    static let threadKey = "whoosh.thread-id"
    static let codeKey = "whoosh.code"
    #if os(iOS)
    /// unit N1d: a failed send's notice and its one act (Retry: the engine's SendNow on the same entry); the keys of its outbox entry and of a tap's place
    static let sendFailedCategory = "io.nexus.whoosh.send-failed"
    static let retry = "retry"
    static let outboxKey = "whoosh.outbox-id"
    static let openKey = "whoosh.open"
    #endif

    /// The words of the four acts, from the catalogue (Words.text); the same words as the Mac's buttons.
    static func title(of action: String) -> String {
        switch action {
        case reply: return Words.text("Reply")
        case done: return Words.text("Mark done")
        case snooze: return Words.text("Snooze")
        #if os(iOS)
        case retry: return Words.text("Retry")
        #endif
        default: return Words.text("Copy")
        }
    }
}
