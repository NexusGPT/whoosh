import Foundation

/// The one place the app and the notification extension agree on: the app group's suite. The extension reads the icon choice and the emblem pictures
/// from it, the app writes them. The group's name is a capability of the signed build (apps/ios/App/Config/Whoosh.entitlements, outside-owns.patch).
enum NoticeShared {
    static let suite = "group.io.nexus.whoosh"
    static let iconKey = "notices.icon"
    static let badgeKey = "notices.badge"
    static let emblemFolder = "notice-emblems"
    /// kind word (the engine's `notchKindWord`) -> weight word: the owner's choice per kind, published for the extension to read.
    static let weightsKey = "notices.weights"
}

/// Which picture a notice carries (Settings, Notifications, "Icon on a notice"): the mailbox's emblem, or the app's icon for every mail.
enum NoticeIconChoice: String, Sendable {
    case accountEmblem = "account-emblem"
    case appIcon = "app-icon"
}

/// What the app icon's badge counts (Settings, Notifications, "The badge counts"): mail to answer, or unread.
enum NoticeBadgeBasis: String, Sendable {
    case needsReply = "needs-reply"
    case unread = "unread"
}

/// The two choices of the Notifications page that no engine row holds yet. Stored in the app group so the extension reads the same answer.
/// The Settings part's rows write them through these two properties; a value that is missing or unknown reads as the default.
enum NoticeSettings {
    private static var store: UserDefaults { UserDefaults(suiteName: NoticeShared.suite) ?? UserDefaults.standard }

    static var icon: NoticeIconChoice {
        get { store.string(forKey: NoticeShared.iconKey).flatMap { NoticeIconChoice(rawValue: $0) } ?? .accountEmblem }
        set { store.set(newValue.rawValue, forKey: NoticeShared.iconKey) }
    }

    #if os(iOS)
    static var badge: NoticeBadgeBasis { get { NoticeStrengths.badge } set { NoticeStrengths.badge = newValue } }   // unit N1b: the iPhone's Settings pane's key
    #else
    static var badge: NoticeBadgeBasis {
        get { store.string(forKey: NoticeShared.badgeKey).flatMap { NoticeBadgeBasis(rawValue: $0) } ?? .needsReply }
        set { store.set(newValue.rawValue, forKey: NoticeShared.badgeKey) }
    }
    #endif

    /// Publishes the owner's weight per kind of mail to the app group, so the notification extension draws a push as the setting says.
    static func publishWeights(_ alerts: NotchAlerts) {
        let kinds: [(NotchKind, NotchAlertStyle)] = [(.vip, alerts.vip), (.needsReply, alerts.needsReply), (.primary, alerts.primary),
                                                      (.updates, alerts.updates), (.promotions, alerts.promotions), (.signInCode, alerts.signInCodes)]
        var table: [String: String] = [:]
        for (kind, style) in kinds { table[notchKindWord(kind: kind)] = NoticeWeight(style).rawValue }
        store.set(table, forKey: NoticeShared.weightsKey)
    }

    /// `fixture reset`: both choices back to their defaults.
    static func reset() {
        store.removeObject(forKey: NoticeShared.iconKey)
        store.removeObject(forKey: NoticeShared.badgeKey)
        #if os(iOS)
        UserDefaults.standard.removeObject(forKey: NoticeStrengths.badgeKey)   // unit N1b: the pane's key back to its start value
        #endif
    }
}

/// The Communication Notifications capability (SPEC A188). A notice with the sender's picture needs it. Whether a build holds it is not read from a file:
/// the app tries the act itself (`NoticeImages.communication`, `UNNotificationContent.updating(from:)`) and records what happened (PictureOutcome).
enum NoticeCapability {
    static let name = "Communication Notifications"
}
