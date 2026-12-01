#if os(macOS) || DEBUG   // a Release iPhone build holds no test door (the same guard as WelcomeTestCopy)
import Foundation
import UserNotifications

/// TEST COPY ONLY. The door `iphone-notices.test-provisional` asks the system for PROVISIONAL authorization: iOS then delivers quietly (the Lock Screen's
/// list and the Notification Centre, no banner) without putting a question to the person, so a hidden simulator can receive a `simctl push`. The row
/// `iphone-notices.auth` serves the resulting status. Nothing here runs unless the door is clicked, and the door exists only in a test copy.
@MainActor
enum NoticeAuth {
    private static var status = "undetermined"

    static var enabled: Bool { WelcomeTestCopy.on }

    static func ask() -> Bool {
        guard enabled else { return false }
        Task { @MainActor in
            _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.provisional, .alert, .badge, .sound])
            await refresh()
        }
        return true
    }

    static func refresh() async {
        let s = await UNUserNotificationCenter.current().notificationSettings().authorizationStatus
        switch s {
        case .provisional: status = "provisional"
        case .authorized: status = "authorized"
        case .denied: status = "denied"
        default: status = "undetermined"
        }
    }

    static func rows() -> [ControlRow] {
        guard enabled else { return [] }
        Task { @MainActor in await refresh() }      // the next read sees the system's answer
        return [["ax": "iphone-notices.auth", "auth": status]]
    }
}
#endif
