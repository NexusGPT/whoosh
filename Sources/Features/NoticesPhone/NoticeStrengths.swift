#if os(iOS)
import Foundation

/// UNIT N1b (the lead's page iphone-notices-r1; the owner, 29 Nov 09:53). The phone's own strengths, set in Whoosh's page of the iPhone's Settings (Settings.bundle/Notifications.plist, one row
/// per type, the four strengths) and read here: the Mac's notch keeps its own setting (NotchAlerts), which the phone no longer reads for a weight.
/// - The pane writes the app's STANDARD defaults, and writes nothing until the owner changes a row: `register` gives the same start values.
/// - The notification extension reads the app group, never the app's defaults: `mirror` copies the table there (`notices.weights`, the words the
///   extension already reads, NoticeStyle.swift) and the badge's basis, at launch, at each return to the screen and at each change of the defaults;
///   it writes only a change, so its own write starts no second round. The extension sees a change made in Settings after the app next runs.
enum NoticeStrengths {
    /// Each type's word and its start strength: the six kinds of mail (the engine's `notchKindWord`, the Mac's start values) and the five notices
    /// Whoosh tells (the lead's page). The pane's DefaultValues are these (checks/iphone/lib/framelook.py FL547 holds them equal).
    static let defaults: [(word: String, weight: NoticeWeight)] = [
        ("sign_in_codes", .breaksThrough), ("vip", .breaksThrough), ("needs_reply", .breaksThrough), ("primary", .quietBanner), ("updates", .badgeOnly),
        ("promotions", .nothing), ("snooze_back", .quietBanner), ("send_failed", .breaksThrough), ("account_needs_you", .quietBanner),
        ("draft_waiting", .badgeOnly), ("morning_count", .nothing)]
    static let badgeKey = "notices.badge"
    static let hourKey = "notices.morning_hour"
    static let hourDefault = 8
    private static let kinds: [NotchKind] = [.signInCode, .vip, .needsReply, .primary, .updates, .promotions]

    static func key(_ word: String) -> String { "notices.weight." + word }

    /// The start values for the pane's keys, before the owner changed a row.
    static func register() {
        var start: [String: Any] = [badgeKey: NoticeBadgeBasis.needsReply.rawValue, hourKey: hourDefault]
        for d in defaults { start[key(d.word)] = d.weight.rawValue }
        UserDefaults.standard.register(defaults: start)
    }

    static func weight(_ word: String) -> NoticeWeight {
        UserDefaults.standard.string(forKey: key(word)).flatMap(NoticeWeight.init(rawValue:)) ?? defaults.first { $0.word == word }?.weight ?? .quietBanner
    }

    static var badge: NoticeBadgeBasis {
        get { UserDefaults.standard.string(forKey: badgeKey).flatMap(NoticeBadgeBasis.init(rawValue:)) ?? .needsReply }
        set { UserDefaults.standard.set(newValue.rawValue, forKey: badgeKey) }
    }

    static var morningHour: Int { (UserDefaults.standard.object(forKey: hourKey) as? Int) ?? hourDefault }

    /// The phone's strengths as the planner reads them (NoticePlanner takes the notch's styles): each kind of mail's style from its strength
    /// (breaks through: card, banner: line, badge only: light, off: nothing); a strength that breaks through rings (the system's own Sounds switch
    /// decides whether it is heard). The other fields stay the base's.
    static func alerts(base: NotchAlerts) -> NotchAlerts {
        var a = base
        for k in kinds { a = notchAlertsWith(alerts: a, kind: k, style: style(weight(notchKindWord(kind: k)))) }
        a.sound = true
        return a
    }

    static func style(_ w: NoticeWeight) -> NotchAlertStyle {
        switch w {
        case .breaksThrough: return .card
        case .quietBanner: return .line
        case .badgeOnly: return .light
        case .nothing: return .nothing
        }
    }

    /// The table and the basis into the app group, for the notification extension; only when they changed.
    static func mirror() {
        guard let group = UserDefaults(suiteName: NoticeShared.suite) else { return }
        var table: [String: String] = [:]
        for d in defaults { table[d.word] = weight(d.word).rawValue }
        guard group.dictionary(forKey: NoticeShared.weightsKey) as? [String: String] != table || group.string(forKey: NoticeShared.badgeKey) != badge.rawValue else { return }
        group.set(table, forKey: NoticeShared.weightsKey)
        group.set(badge.rawValue, forKey: NoticeShared.badgeKey)
    }
}
#endif
