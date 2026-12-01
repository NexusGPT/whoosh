import Foundation
import QuartzCore

/// What the app's own act of attaching the sender's picture did: `UNNotificationContent.updating(from:)` held, or threw (the error's own words and code).
enum PictureOutcome: Sendable, Equatable {
    case attached
    case refused(domain: String, code: Int, words: String)
}

/// The test copy's record of what the phone would post (docs/IPHONE-CONTRACT.md: a simulator's lock screen cannot be read). One row per notice, in the
/// order posted; the badge value last set; the code last copied; the reply field of the notice that holds one. Nothing here reaches the system.
final class NoticeRecorder: @unchecked Sendable {
    static let shared = NoticeRecorder()

    struct Recorded: Sendable {
        let plan: NoticePlan
        let atMs: Double
    }

    private let lock = NSLock()
    private var notices: [Recorded] = []
    private var badgeValue: Int?
    private var badgeBasis = NoticeBadgeBasis.needsReply
    private var copiedValue: String?
    private var replyNotice: Int?
    private var replyWords = ""
    private var pictureTries: [(id: String, outcome: PictureOutcome)] = []

    var all: [Recorded] { lock.lock(); defer { lock.unlock() }; return notices }
    var badge: (count: Int, basis: NoticeBadgeBasis)? {
        lock.lock(); defer { lock.unlock() }
        return badgeValue.map { (count: $0, basis: badgeBasis) }
    }
    var pictures: [(id: String, outcome: PictureOutcome)] { lock.lock(); defer { lock.unlock() }; return pictureTries }
    var copied: String? { lock.lock(); defer { lock.unlock() }; return copiedValue }
    var reply: (notice: Int, text: String)? {
        lock.lock(); defer { lock.unlock() }
        return replyNotice.map { (notice: $0, text: replyWords) }
    }

    func record(_ plan: NoticePlan) {
        lock.lock(); defer { lock.unlock() }
        notices.append(Recorded(plan: plan, atMs: CACurrentMediaTime() * 1000))
    }

    func recordPicture(messageId: String, _ outcome: PictureOutcome) {
        lock.lock(); defer { lock.unlock() }
        pictureTries.append((id: messageId, outcome: outcome))
    }

    /// A notice the owner acted on (Done, Snooze) leaves the list, as it leaves the lock screen.
    func remove(messageId: String) {
        lock.lock(); defer { lock.unlock() }
        notices.removeAll { $0.plan.messageId == messageId }
        replyNotice = nil
    }

    func setBadge(_ n: Int, basis: NoticeBadgeBasis) {
        lock.lock(); defer { lock.unlock() }
        badgeValue = n
        badgeBasis = basis
    }

    func setCopied(_ code: String) { lock.lock(); copiedValue = code; lock.unlock() }

    func openReply(notice index: Int) { lock.lock(); replyNotice = index; replyWords = ""; lock.unlock() }
    func typeReply(_ text: String) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard replyNotice != nil else { return false }
        replyWords += text
        return true
    }
    func closeReply() { lock.lock(); replyNotice = nil; replyWords = ""; lock.unlock() }

    func clear() {
        lock.lock(); defer { lock.unlock() }
        notices = []; pictureTries = []; badgeValue = nil; copiedValue = nil; replyNotice = nil; replyWords = ""
    }
}
