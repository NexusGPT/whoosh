#if os(iOS)
import Foundation
import UserNotifications

/// UNIT N1c (the lead's page iphone-notices-r1, "Whoosh tells you"): the notices that are not a new mail, each from what the engine says today, with no
/// contract change, each by its own strength (NoticeStrengths, the iPhone's Settings pane):
/// - A SEND FAILED: the outbox stream's entry in state Failed: "Not sent", the first recipient and the server's words, once per outbox entry. No Retry
///   on the notice: the contract holds no retry command (the unit's plan, p6-commands.txt).
/// - AN ACCOUNT NEEDS YOU: the sync stream's state with an error: the account and the error's words, at most once a day per account. "Sign in again"
///   waits on an error kind the contract does not hold.
/// - A REPLY DRAFT IS WAITING: the thread stream's ReplyDraftReady: "AI draft".
/// - A SNOOZED MAIL IS BACK and THE MORNING COUNT are planned by the phone itself (NoticeLater): no engine event exists at a snooze's return.
/// A strength set to Off posts nothing; while the permission is not determined or denied nothing is posted. A test copy records the word and counts.
@MainActor
enum NoticeKinds {
    private static var failedSent: Set<String> = []
    private static var listening: (sink: NoticeEventsSink, subscriptions: [UInt64])?
    private(set) static var recorded: [String] = []
    private static let dayKey = "notices.account-day"
    /// unit N1d: failed sends retried once from their notice (a second failure posts once more; one after a second retry posts nothing)
    private static var retriedOnce: Set<String> = []
    /// unit N1d (the lead's ruling 2): the sign-in refusals (RFC 5530 codes the engine keeps, sync-imap adapter.rs `sign_in_code`); any other code posts nothing
    static let signInCodes: Set<String> = ["AUTHENTICATIONFAILED", "AUTHORIZATIONFAILED", "EXPIRED"]

    /// unit N1d: the failed send's category, with its one act, Retry (no foreground: the act runs in the background, NoticeActionRunner.retry).
    static func categories() -> Set<UNNotificationCategory> {
        [UNNotificationCategory(identifier: NoticeIDs.sendFailedCategory, actions: [UNNotificationAction(identifier: NoticeIDs.retry, title: NoticeIDs.title(of: NoticeIDs.retry), options: [])], intentIdentifiers: [], options: [])]
    }

    /// The Retry of this entry's notice: the entry may notify once more (only after its first retry).
    static func retried(_ id: String) {
        if retriedOnce.insert(id).inserted { failedSent.remove(id) }
    }

    /// A tap's place for a thread: the thread (the stack's name) and its newest mail (the tap opens it).
    nonisolated static func tap(_ thread: MailThread?) -> [String: String] {
        guard let t = thread, let last = t.messageIds.last else { return [:] }
        return [NoticeIDs.threadKey: t.id, NotificationTap.messageKey: last]
    }

    /// The outbox, sync and thread streams, subscribed once (NoticeLive.start).
    static func listen(_ core: WhooshCore) {
        guard listening == nil else { return }
        let sink = NoticeEventsSink()
        listening = (sink, [core.subscribe(stream: .outbox, sink: sink), core.subscribe(stream: .syncStatus, sink: sink), core.subscribe(stream: .thread, sink: sink)])
    }

    /// One event of the outbox, sync or thread stream, with the thread it names (read off the main thread by the sink).
    static func landed(_ event: CoreEvent, thread: MailThread?) {
        switch event {
        case .outboxTick(let entry):
            guard case .failed(let failure, _) = entry.state, failedSent.insert(entry.id).inserted else { return }
            let to = entry.draft.to.first ?? ""
            var info = [NoticeIDs.outboxKey: entry.id]   // unit N1d: Retry's entry, and the thread it answers for the tap (a new mail: none)
            info.merge(tap(thread)) { a, _ in a }
            post(id: "send-failed." + entry.id, word: "send_failed", title: Words.text("Not sent"), body: to.isEmpty ? failure.reasonWords : to + " · " + failure.reasonWords,
                 category: NoticeIDs.sendFailedCategory, info: info)
        case .syncStateChanged(let state):
            guard let failure = state.lastError, signInCodes.contains(failure.code ?? ""), onceToday(state.accountId) else { return }
            post(id: "account." + state.accountId, word: "account_needs_you", title: Words.text("Sign in again"), body: failure.accountName, info: [NoticeIDs.accountKey: state.accountId])
        case .replyDraftReady(let threadId, _):
            post(id: "draft." + threadId, word: "draft_waiting", title: Words.text("AI draft"), body: thread?.subject ?? "", info: tap(thread))
        default:
            return
        }
    }

    /// At most once a calendar day per account (the day kept in the app group).
    private static func onceToday(_ account: String) -> Bool {
        let store = UserDefaults(suiteName: NoticeShared.suite) ?? .standard
        let today = Calendar.current.ordinality(of: .day, in: .era, for: Date()) ?? 0
        var days = store.dictionary(forKey: dayKey) as? [String: Int] ?? [:]
        guard days[account] != today else { return false }
        days[account] = today
        store.set(days, forKey: dayKey)
        return true
    }

    /// A notice of one of these kinds, by its strength: Off posts nothing; posted only with the permission granted (or recorded in a test copy).
    static func post(id: String, word: String, title: String, body: String, category: String = "", info: [String: String] = [:]) {
        let weight = NoticeStrengths.weight(word)
        guard weight.posts, ["authorized", "provisional", "ephemeral", "test"].contains(NoticeLive.status) else { return }
        PhoneActLog.searchRest("ui: notice posted kind=\(word) weight=\(weight.rawValue) auth=\(NoticeLive.status)")
        if CoreHost.shared.kind == .fixture { recorded.append(word); return }
        let c = content(title: title, body: body, weight: weight, info: info)
        c.categoryIdentifier = category
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: id, content: c, trigger: nil)) { _ in }
    }

    /// The system's content of such a notice: its words, the strength's level, a sound when it breaks through.
    nonisolated static func content(title: String, body: String, weight: NoticeWeight, info: [String: String]) -> UNMutableNotificationContent {
        let c = UNMutableNotificationContent()
        c.title = title
        c.body = body
        c.interruptionLevel = weight.interruptionLevel
        if weight == .breaksThrough { c.sound = .default }
        c.userInfo = info
        if let thread = info[NoticeIDs.threadKey] { c.threadIdentifier = thread }   // unit N1d: one conversation's notices stack together
        return c
    }
}

/// The three streams, to the main thread (only the kinds NoticeKinds reads cross).
final class NoticeEventsSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        switch event {
        case .outboxTick, .syncStateChanged, .replyDraftReady: break
        default: return
        }
        // unit N1d: the thread an event names, read here, off the main thread: a failed reply's, a draft's (its subject and its newest mail)
        let core = CoreHost.shared.core
        let thread: MailThread? = {
            switch event {
            case .outboxTick(let entry): if case .failed = entry.state, let id = entry.draft.replyToThreadId { return core.thread(threadId: id) }; return nil
            case .replyDraftReady(let threadId, _): return core.thread(threadId: threadId)
            default: return nil
            }
        }()
        DispatchQueue.main.async { MainActor.assumeIsolated { NoticeKinds.landed(event, thread: thread) } }
    }
}

/// UNIT N1c: the two notices the phone plans itself, as local requests the system delivers at their time with the app closed (documented by Apple):
/// a snoozed mail back at its return (one request per snooze, `snooze.<message id>`, the nearest first, within Apple's bound of 64 pending requests
/// per app: `plannedMax` snoozes beside the morning count), and the morning count (`morning`, every day at the pane's hour, its figures those of the
/// last planning). Planned again at each counts landing, off the main thread: requests for snoozes that are gone are removed.
enum NoticeLater {
    /// Apple's bound of 64 pending requests per app, the morning count's one apart (docs: UNUserNotificationCenter).
    static let plannedMax = 63

    nonisolated static func plan(core: WhooshCore, counts: Counts) {
        let now = Int64(Date().timeIntervalSince1970 * 1000)
        let back = NoticeStrengths.weight("snooze_back"), morning = NoticeStrengths.weight("morning_count")
        let snoozes = back.posts ? Array(core.snoozedMessages().filter { $0.returnAtMs > now }.sorted { $0.returnAtMs < $1.returnAtMs }.prefix(plannedMax)) : []
        var requests: [UNNotificationRequest] = snoozes.compactMap { s in
            guard let m = core.message(messageId: s.messageId) else { return nil }
            let when = Calendar.current.dateComponents([.year, .month, .day, .hour, .minute], from: Date(timeIntervalSince1970: Double(s.returnAtMs) / 1000))
            let content = NoticeKinds.content(title: m.senderName, body: Words.text("Back from snooze") + " · " + m.subject, weight: back, info: [NotificationTap.messageKey: m.id])
            return UNNotificationRequest(identifier: "snooze." + s.messageId, content: content, trigger: UNCalendarNotificationTrigger(dateMatching: when, repeats: false))
        }
        if morning.posts {
            let answer = NoticeBadge.count(counts, basis: .needsReply), vips = Int(counts.tabs.first { $0.tabId == "vips" }?.unread ?? 0)
            let content = NoticeKinds.content(title: "", body: Words.text("%lld to answer, %lld from VIPs", answer, vips), weight: morning, info: [NoticeIDs.openKey: "needs-reply"])   // its tap: the inbox on Needs Reply
            requests.append(UNNotificationRequest(identifier: "morning", content: content, trigger: UNCalendarNotificationTrigger(dateMatching: DateComponents(hour: NoticeStrengths.morningHour, minute: 0), repeats: true)))
        }
        let center = UNUserNotificationCenter.current()
        center.getPendingNotificationRequests { pending in
            let keep = Set(requests.map(\.identifier))
            let gone = pending.map(\.identifier).filter { ($0.hasPrefix("snooze.") || $0 == "morning") && !keep.contains($0) }
            if !gone.isEmpty { center.removePendingNotificationRequests(withIdentifiers: gone) }
            for r in requests { center.add(r) { _ in } }
        }
    }
}
#endif
