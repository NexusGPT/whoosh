import Foundation
import UserNotifications

/// How hard a notice pushes, in the four words of Settings, Notifications (screen 55): Breaks through, Quiet banner, Badge only, Nothing.
/// The Mac's notch keeps the same choice as five styles (`NotchAlertStyle`); the phone reads that one setting and maps it, so the engine holds one
/// answer per kind. card and opened break through; line is the quiet banner; light is the badge only; nothing posts nothing.
enum NoticeWeight: String, CaseIterable, Sendable {
    case breaksThrough = "breaks-through"
    case quietBanner = "quiet-banner"
    case badgeOnly = "badge-only"
    case nothing = "nothing"

    init(_ style: NotchAlertStyle) {
        switch style {
        case .nothing: self = .nothing
        case .light: self = .badgeOnly
        case .line: self = .quietBanner
        case .card, .opened: self = .breaksThrough
        }
    }

    /// The system's own levels: time sensitive passes a Focus, active is the ordinary banner, passive goes to the list with no banner.
    var interruptionLevel: UNNotificationInterruptionLevel {
        switch self {
        case .breaksThrough: return .timeSensitive
        case .quietBanner: return .active
        case .badgeOnly, .nothing: return .passive
        }
    }

    /// The word the socket serves for the level (`iphone-notices.recorded.<i>.level`).
    var levelWord: String {
        switch self {
        case .breaksThrough: return "time-sensitive"
        case .quietBanner: return "active"
        case .badgeOnly, .nothing: return "passive"
        }
    }

    /// False only for Nothing: no notice, no badge.
    var posts: Bool { self != .nothing }
}
