import Foundation

/// The identifiers of a mail notice. The categories themselves (their acts and their words) are registered by the app, which has the catalogue of words:
/// `NoticeCategories` in Sources/Features/NoticesPhone. This module is a separate target, so the literals are held twice; checks/noticesphone-check.py
/// reads both files and fails when one differs from the other.
public enum NotificationIDs {
    public static let category = "io.nexus.whoosh.message"
    public static let codeCategory = "io.nexus.whoosh.code"
    public static let reply = "reply"
    public static let done = "done"
    public static let snooze = "snooze"
    public static let copy = "copy"
    /// The keys a notice's `userInfo` carries beside the push's own dictionary (the app's tap and act handlers read them).
    public static let messageKey = "whoosh.message-id"
    public static let accountKey = "whoosh.account-id"
    public static let codeKey = "whoosh.code"
    public static let threadKey = "whoosh.thread-id"
    /// unit N1d: the app's failed-send notice (the app posts it; the literals stay equal here, checks/noticesphone-check.py)
    public static let sendFailedCategory = "io.nexus.whoosh.send-failed"
    public static let retry = "retry"
    public static let outboxKey = "whoosh.outbox-id"
    public static let openKey = "whoosh.open"
}
