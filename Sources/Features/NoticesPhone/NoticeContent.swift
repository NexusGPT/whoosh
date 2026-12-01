import Foundation
import UserNotifications

extension NoticePlan {
    /// What the system shows for this notice. Pure: it builds a value and asks the system for nothing. It carries the mail's id
    /// (`NotificationTap.messageKey`), so a tap on it opens that mail's thread, and the account, thread and code its acts need.
    func content() -> UNMutableNotificationContent {
        let c = UNMutableNotificationContent()
        c.title = title
        c.subtitle = subtitle
        c.body = body
        c.categoryIdentifier = categoryId
        c.threadIdentifier = threadId.isEmpty ? accountId : threadId   // unit N1d: one conversation's notices stack together
        c.interruptionLevel = weight.interruptionLevel
        if sound { c.sound = .default }
        var info: [String: Any] = NotificationTap.userInfo(messageId: messageId)
        info[NoticeIDs.accountKey] = accountId
        info[NoticeIDs.threadKey] = threadId
        if let code = copyCode { info[NoticeIDs.codeKey] = code }
        c.userInfo = info
        return c
    }
}

/// The long-press acts of a notice, registered once at launch on a real phone: `UNUserNotificationCenter.current().setNotificationCategories(...)`.
/// None of them opens the app (no `.foreground` option): the act runs in the core in the background (NoticeActionRunner).
enum NoticeCategories {
    static func make() -> Set<UNNotificationCategory> {
        let reply = UNTextInputNotificationAction(identifier: NoticeIDs.reply, title: NoticeIDs.title(of: NoticeIDs.reply), options: [],
                                                  textInputButtonTitle: Words.text("Send"), textInputPlaceholder: Words.text("Reply"))
        let done = UNNotificationAction(identifier: NoticeIDs.done, title: NoticeIDs.title(of: NoticeIDs.done), options: [])
        let snooze = UNNotificationAction(identifier: NoticeIDs.snooze, title: NoticeIDs.title(of: NoticeIDs.snooze), options: [])
        let copy = UNNotificationAction(identifier: NoticeIDs.copy, title: NoticeIDs.title(of: NoticeIDs.copy), options: [])
        return [UNNotificationCategory(identifier: NoticeIDs.category, actions: [reply, done, snooze], intentIdentifiers: [], options: []),
                UNNotificationCategory(identifier: NoticeIDs.codeCategory, actions: [copy], intentIdentifiers: [], options: [])]
    }
}
