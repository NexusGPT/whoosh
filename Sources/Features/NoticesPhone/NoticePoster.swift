import Foundation
import UserNotifications

/// The phone's notification poster: it asks the engine what kind of mail this is and what the owner chose for that kind, builds the plan, and either
/// posts it to the system (a real phone) or records it (the test copy). A kind set to Nothing posts nothing. Everything it reads comes from the core.
/// The work runs on the main actor: the words of the acts come from the catalogue and the emblem is drawn there.
final class NoticesPhonePoster: NotificationPoster, @unchecked Sendable {
    static let shared = NoticesPhonePoster()

    func post(_ notification: LocalNotification) {
        #if os(iOS)
        NoticeLive.queue.async { NoticeLive.reads(notification) { r in DispatchQueue.main.async { MainActor.assumeIsolated { NoticeLive.decide(notification, r) } } } }   // unit N1a: the core read off the main thread
        #else
        Task { @MainActor in NoticeSystem.decide(notification) }
        #endif
    }
}

@MainActor
enum NoticeSystem {
    static func decide(_ notification: LocalNotification) {
        let core = CoreHost.shared.core
        let message = core.message(messageId: notification.id)
        let info = ArrivalInfo(messageId: notification.id, accountId: notification.accountId, senderName: notification.title,
                               subject: notification.body, loginCode: message?.loginCode)
        guard let plan = NoticePlanner.make(info, kind: core.notchKind(messageId: notification.id), alerts: core.notchAlerts(),
                                            icon: NoticeSettings.icon, threadId: message?.threadId ?? "", preview: message?.preview ?? "") else { return }
        deliver(plan)
    }

    static func deliver(_ plan: NoticePlan) {
        let core = CoreHost.shared.core
        if CoreHost.shared.kind == .fixture {
            NoticeRecorder.shared.record(plan)
            _ = systemContent(plan)     // the same act a phone does, built and dropped: records whether the picture attached; nothing is posted
        } else {
            UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: plan.messageId, content: systemContent(plan), trigger: nil)) { _ in }
        }
        NoticeBadge.refresh(core: core)
        #if os(iOS)
        NoticeLive.delivered(plan)   // unit N1a: the count and the ui.log line; the weights were published from the reads, off the main thread
        #else
        NoticeSettings.publishWeights(core.notchAlerts())
        #endif
    }

    /// The plan as the system shows it. With the mailbox's emblem chosen and the emblem drawable, a communication notice; otherwise the plain one.
    private static func systemContent(_ plan: NoticePlan) -> UNNotificationContent {
        let plain = plan.content()
        #if os(iOS)
        if case .accountEmblem(let id) = plan.image,
           let account = PhoneAccounts.all(AppModel.shared).first(where: { $0.id == id }),
           let png = NoticeImages.emblemPNG(for: account) {
            return NoticeImages.communication(plain, plan: plan, png: png)
        }
        #endif
        return plain
    }
}
