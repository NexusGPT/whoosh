import Foundation
import UserNotifications
#if canImport(UIKit)
import UIKit
#endif

/// The acts of a notice, run in the core in the background: Done archives, Snooze holds it until later today, Reply sends from the mailbox the mail came to,
/// Copy puts the sign-in code on the pasteboard. The notification centre's delegate calls this on a real phone (outside-owns.patch, SystemPorts.swift);
/// the test copy's doors (NoticesPhoneFeature) call the same function, so the act that is judged is the act that ships.
@MainActor
enum NoticeActionRunner {
    enum Outcome: Equatable {
        case done, snoozed, replied(outboxId: String), copied(String)
        /// The act did not happen; the words say why (empty when there is nothing to say, such as an empty reply).
        case refused(String)
    }

    static func run(_ action: String, messageId: String, accountId: String, threadId: String, code: String?, text: String?, in m: AppModel) -> Outcome {
        switch action {
        case NoticeIDs.done:
            guard m.perform(.archive(messageIds: [messageId])) else { return .refused(m.lastFailure?.reasonWords ?? "") }
            leave(messageId, in: m)
            return .done
        case NoticeIDs.snooze:
            guard m.perform(.snooze(messageIds: [messageId], when: .laterToday)) else { return .refused(m.lastFailure?.reasonWords ?? "") }
            leave(messageId, in: m)
            return .snoozed
        case NoticeIDs.reply:
            let words = (text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !words.isEmpty else { return .refused("") }
            // from the notice's own account, never the first account: the reply is written to the mailbox the mail came to
            let sent = try? m.core.run(command: .quickSendFrom(threadId: threadId, body: words, fromAccountId: accountId))
            guard let id = sent?.createdId else { return .refused("") }
            m.refresh()
            leave(messageId, in: m)
            return .replied(outboxId: id)
        case NoticeIDs.copy:
            guard let code, !code.isEmpty else { return .refused("") }
            #if canImport(UIKit)
            UIPasteboard.general.string = code
            #endif
            NoticeRecorder.shared.setCopied(code)
            return .copied(code)
        default:
            return .refused("")
        }
    }

    /// The notification centre's delegate calls this for an act on a real phone (outside-owns.patch, SystemPorts.swift). A key the notice did not carry
    /// is read from the core: the thread and the account of the mail.
    static func runFromNotice(_ action: String, messageId: String, accountId: String?, threadId: String?, code: String?, text: String?) {
        let m = AppModel.shared
        let message = m.core.message(messageId: messageId)
        _ = run(action, messageId: messageId, accountId: accountId ?? message?.accountId ?? "", threadId: threadId ?? message?.threadId ?? "",
                code: code, text: text, in: m)
    }

    #if os(iOS)
    /// unit N1d (the lead's ruling 1 of 29 Nov 12:49): Retry on a failed send's notice, with the app on screen or launched in the background for it
    /// (the core opens through CoreHost, as `runFromNotice`'s AppModel.shared does for Reply, Mark done and Snooze): the engine's SendNow on the SAME
    /// entry, the notice removed, and a background task held until the entry is sent (the outbox lists it no more) or fails again (one more try
    /// counted), or 20 s; the delegate's act, and so the notice's completion, ends only then.
    nonisolated static func retry(outboxId: String) async {
        let core = CoreHost.shared.core
        let held = await MainActor.run { () -> NoticeRetryTask in
            let t = NoticeRetryTask()
            t.begin()
            NoticeKinds.retried(outboxId)
            return t
        }
        UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: ["send-failed." + outboxId])
        let tries: (OutboxEntry) -> UInt32 = { e in if case .failed(_, let n) = e.state { return n }; return 0 }
        let before = core.outbox().first { $0.id == outboxId }.map(tries) ?? 0
        _ = try? core.run(command: .sendNow(outboxId: outboxId))
        let until = Date().addingTimeInterval(20)
        while Date() < until {
            guard let e = core.outbox().first(where: { $0.id == outboxId }) else { break }   // sent: no longer open
            if case .failed = e.state, tries(e) > before { break }                          // failed again
            try? await Task.sleep(nanoseconds: 500_000_000)
        }
        await MainActor.run { held.end() }
    }

    /// unit N1d: a tap on a notice that names no mail: an account's notice opens that account's page; the morning count the inbox on Needs Reply;
    /// any other (a failed new message, which has no thread) leaves the app as it was.
    static func openFromNotice(account: String?, open: String?) {
        if let account, !account.isEmpty { PhoneRouter.shared.openSettings(); SettingsPhoneState.shared.openAccount(account); return }
        if open == "needs-reply" { PhoneRouter.shared.showInbox(); let m = AppModel.shared; m.tab = "needs-reply"; m.accountFilter = nil; m.refreshNow() }
    }
    #endif

    /// The notice leaves the list once its act is done (the system drops it itself on a real phone when the act ends; the record drops it here).
    private static func leave(_ messageId: String, in m: AppModel) {
        NoticeRecorder.shared.remove(messageId: messageId)
        NoticeBadge.refresh(core: m.core)
        guard m.host.kind != .fixture else { return }
        UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: [messageId])
    }
}

#if os(iOS)
/// unit N1d: the background time a Retry holds, ended once (by the retry's end or by the system's expiry).
@MainActor
final class NoticeRetryTask {
    private var id: UIBackgroundTaskIdentifier = .invalid
    func begin() { id = UIApplication.shared.beginBackgroundTask(withName: "whoosh.retry") { [weak self] in self?.end() } }
    func end() {
        guard id != .invalid else { return }
        UIApplication.shared.endBackgroundTask(id)
        id = .invalid
    }
}
#endif
