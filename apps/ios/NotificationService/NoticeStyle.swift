import Foundation
import UserNotifications

/// How hard a notice pushes (Settings, Notifications, screen 55). The four words are the app's `NoticeWeight` raw values; the app publishes the owner's
/// choice per kind of mail to the app group (`NoticeShared`, Sources/Features/NoticesPhone/NoticeSettings.swift) and this reads it, so a push is drawn as
/// the setting says even when the app is not running. The kind words are the engine's (`notchKindWord`).
public enum NoticeStyle {
    public static let suite = "group.io.nexus.whoosh"
    public static let weightsKey = "notices.weights"
    public static let iconKey = "notices.icon"
    public static let emblemFolder = "notice-emblems"

    /// The start values (the engine's `notch_alerts_default`, the picked set "By weight"); a published choice replaces each.
    public static let defaults: [String: String] = [
        "vip": "breaks-through", "needs_reply": "breaks-through", "primary": "quiet-banner",
        "updates": "badge-only", "promotions": "nothing", "sign_in_codes": "breaks-through"]

    public static func weightWord(forKind kind: String?, store: UserDefaults? = UserDefaults(suiteName: suite)) -> String {
        let key = kind ?? "primary"
        let published = store?.dictionary(forKey: weightsKey) as? [String: String]
        return published?[key] ?? defaults[key] ?? "quiet-banner"
    }

    public static func level(forWeight word: String) -> UNNotificationInterruptionLevel {
        switch word {
        case "breaks-through": return .timeSensitive
        case "quiet-banner": return .active
        default: return .passive
        }
    }

    public static func usesEmblem(store: UserDefaults? = UserDefaults(suiteName: suite)) -> Bool {
        (store?.string(forKey: iconKey) ?? "account-emblem") == "account-emblem"
    }

    /// The emblem the app wrote for an account, or nil (no file: the plain notice stands and the system draws the app icon).
    public static func emblemData(accountRoutingID: String) -> Data? {
        guard let root = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: suite) else { return nil }
        return try? Data(contentsOf: root.appendingPathComponent(emblemFolder).appendingPathComponent("\(accountRoutingID).png"))
    }

    /// A six-digit code is read in two groups of three, as the drawing shows it.
    public static func spaced(_ code: String) -> String {
        let t = code.trimmingCharacters(in: .whitespaces)
        guard t.count == 6, t.allSatisfy({ $0.isNumber }) else { return t }
        return String(t.prefix(3)) + " " + String(t.suffix(3))
    }
}
