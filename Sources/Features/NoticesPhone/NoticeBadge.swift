import Foundation
import UserNotifications

/// The count on the app's icon (screen 74). It counts what Settings, Notifications says: mail to answer, or unread.
/// Both come from the All view's own figure (`inboxViewId(view: .all)`): the engine sums EVERY category there, a category the owner switched off (Social)
/// included, so the badge never undercounts. Mail to answer is that figure's `waiting` (threads awaiting the owner's reply), unread its `unread`.
/// Summing the tabs the strip shows missed the switched-off ones (driven run, Red 1: 219 against the All view's 228). With no All view in the counts,
/// the tabs are summed without VIPs (a mailbox) and without the views.
enum NoticeBadge {
    static func count(_ counts: Counts, basis: NoticeBadgeBasis) -> Int {
        let allId = inboxViewId(view: .all)
        if let all = counts.tabs.first(where: { $0.tabId == allId }) {
            return Int(basis == .needsReply ? all.waiting : all.unread)
        }
        let tabs = counts.tabs.filter { $0.tabId != "vips" && $0.tabId != "primary" }
        switch basis {
        case .needsReply: return tabs.map { Int($0.waiting) }.reduce(0, +)
        case .unread: return tabs.map { Int($0.unread) }.reduce(0, +)
        }
    }

    /// Sets the icon's badge from the core's own counts. A test copy records the value (NoticeRecorder) and touches no system centre.
    @MainActor static func refresh(core: WhooshCore) {
        #if os(iOS)
        NoticeLive.badgeAgain(core: core)   // unit N1a: the one function below, from the last counts (one read off the main thread when none came yet)
        #else
        let n = count(core.counts(), basis: NoticeSettings.badge)
        NoticeRecorder.shared.setBadge(n, basis: NoticeSettings.badge)
        guard CoreHost.shared.kind != .fixture else { return }
        UNUserNotificationCenter.current().setBadgeCount(n) { _ in }
        #endif
    }

    #if os(iOS)
    /// unit N1a: THE badge's one function: the count from the counts in hand (no engine read), recorded in a test copy, set on the icon of a real
    /// phone, its ui.log line written when the number changes (never per event).
    @MainActor static func refresh(counts: Counts) {
        let basis = NoticeSettings.badge, n = count(counts, basis: basis)
        NoticeRecorder.shared.setBadge(n, basis: basis)
        guard n != NoticeLive.badgeShown else { return }
        NoticeLive.badgeShown = n
        PhoneActLog.searchRest("ui: badge n=\(n) basis=\(basis.rawValue)")
        guard CoreHost.shared.kind != .fixture else { return }
        UNUserNotificationCenter.current().setBadgeCount(n) { _ in }
    }
    #endif
}
