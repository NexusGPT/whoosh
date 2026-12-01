import Foundation

struct NoticeAction: Equatable, Sendable {
    let id: String
    let title: String
}

/// The small picture of a notice: the mailbox's emblem (the account's id picks it) or the app icon.
enum NoticeImage: Equatable, Sendable {
    case accountEmblem(String)
    case appIcon

    var word: String {
        switch self {
        case .accountEmblem: return NoticeIconChoice.accountEmblem.rawValue
        case .appIcon: return NoticeIconChoice.appIcon.rawValue
        }
    }
}

/// Everything one notice says, decided once and as a value: the same plan is posted on a device and recorded in the test copy.
struct NoticePlan: Equatable, Sendable {
    let messageId: String
    let accountId: String
    let threadId: String
    let kind: String
    let title: String
    /// What the notice says under the sender: the mail's subject (nothing for a sign-in code, whose notice is the code alone).
    let subtitle: String
    /// The mail's own first words (the engine's preview, cut at its PREVIEW_CHARS: core/crates/parse/src/tuning.rs:21; the system cuts the banner to two lines).
    /// For a sign-in code: the code, in groups.
    let body: String
    let weight: NoticeWeight
    let actions: [NoticeAction]
    let image: NoticeImage
    /// The sign-in code, when the mail is one: the notice carries Copy and its body is the code.
    let copyCode: String?
    let sound: Bool

    var categoryId: String { copyCode == nil ? NoticeIDs.category : NoticeIDs.codeCategory }
}

enum NoticePlanner {
    /// The style the engine holds for a kind of mail (the notch's setting: one answer per kind for the Mac and the phone).
    static func style(of kind: NotchKind, in alerts: NotchAlerts) -> NotchAlertStyle {
        switch kind {
        case .signInCode: return alerts.signInCodes
        case .vip: return alerts.vip
        case .needsReply: return alerts.needsReply
        case .updates: return alerts.updates
        case .promotions: return alerts.promotions
        case .primary: return alerts.primary
        }
    }

    /// A six-digit code is read in two groups of three, as the drawing shows it (screen 67: "482 913"); any other code is shown as it is.
    static func spaced(_ code: String) -> String {
        let t = code.trimmingCharacters(in: .whitespaces)
        guard t.count == 6, t.allSatisfy({ $0.isNumber }) else { return t }
        return String(t.prefix(3)) + " " + String(t.suffix(3))
    }

    /// nil when the setting for this kind says Nothing (a promotion by default): no notice and no badge.
    static func make(_ info: ArrivalInfo, kind: NotchKind, alerts: NotchAlerts, icon: NoticeIconChoice, threadId: String, preview: String = "") -> NoticePlan? {
        let weight = NoticeWeight(style(of: kind, in: alerts))
        guard weight.posts else { return nil }
        var code: String?
        if kind == .signInCode, let raw = info.loginCode {
            let trimmed = raw.trimmingCharacters(in: .whitespaces)
            if !trimmed.isEmpty { code = trimmed }
        }
        let ids = code == nil ? [NoticeIDs.reply, NoticeIDs.done, NoticeIDs.snooze] : [NoticeIDs.copy]
        let actions = ids.map { NoticeAction(id: $0, title: NoticeIDs.title(of: $0)) }
        let image: NoticeImage = icon == .appIcon ? .appIcon : .accountEmblem(info.accountId)
        return NoticePlan(messageId: info.messageId, accountId: info.accountId, threadId: threadId, kind: notchKindWord(kind: kind),
                          title: info.senderName, subtitle: code == nil ? info.subject : "", body: code.map { spaced($0) } ?? preview, weight: weight, actions: actions,
                          image: image, copyCode: code, sound: alerts.sound && weight == .breaksThrough)
    }
}
