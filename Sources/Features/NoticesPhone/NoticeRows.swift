import Foundation

/// What the socket reads of the notices part (`rows iphone-notices.<region>`). Each row is a fact the app serves about itself; a check never reads a
/// picture of the lock screen, which a simulator cannot give.
@MainActor
enum NoticeRows {
    static let region = "iphone-notices"

    /// One row per recorded notice, in the order posted.
    static func recorded(_ m: AppModel) -> [ControlRow] {
        NoticeRecorder.shared.all.enumerated().map { (i, r) -> ControlRow in
            let p = r.plan
            var row: ControlRow = ["ax": "\(region).recorded.\(i)", "id": p.messageId, "kind": p.kind, "sender": p.title, "subtitle": p.subtitle, "body": p.body,
                                   "account": PhoneAccounts.of(p.accountId, in: m).name, "account_id": p.accountId, "weight": p.weight.rawValue,
                                   "level": p.weight.levelWord, "actions": p.actions.map { $0.title }, "action_ids": p.actions.map { $0.id },
                                   "image": p.image.word, "copy": p.copyCode ?? "", "sound": p.sound, "category": p.categoryId]
            if case .accountEmblem(let id) = p.image { row["image_account"] = id }
            return row
        }
    }

    /// The icon's badge as last set (none before a notice or the refresh door): the count and what it counts.
    static func badge() -> [ControlRow] {
        guard let b = NoticeRecorder.shared.badge else { return [] }
        return [["ax": "\(region).badge", "count": b.count, "basis": b.basis.rawValue]]
    }

    static func settings() -> [ControlRow] {
        [["ax": "\(region).settings", "icon": NoticeSettings.icon.rawValue, "badge": NoticeSettings.badge.rawValue]]
    }

    /// What the app's own act of attaching the picture did, one row per try, in the order tried: `result` is `attached` (updating(from:) held) or `refused`
    /// (it threw: `error` is the error's own words, `error_domain` and `error_code` its domain and code). No row: the act was not tried (no emblem to draw).
    static func picture() -> [ControlRow] {
        NoticeRecorder.shared.pictures.enumerated().map { (i, p) -> ControlRow in
            var row: ControlRow = ["ax": "\(region).picture.\(i)", "id": p.id, "capability": NoticeCapability.name]
            switch p.outcome {
            case .attached: row["result"] = "attached"
            case .refused(let domain, let code, let words):
                row["result"] = "refused"; row["error"] = words; row["error_domain"] = domain; row["error_code"] = code
            }
            return row
        }
    }

    static func copied() -> [ControlRow] {
        guard let code = NoticeRecorder.shared.copied else { return [] }
        return [["ax": "\(region).copied", "code": code]]
    }

    /// The reply field open on a notice, with the words typed into it.
    static func reply() -> [ControlRow] {
        guard let r = NoticeRecorder.shared.reply else { return [] }
        return [["ax": "\(region).reply", "notice": r.notice, "text": r.text]]
    }

    /// The outbox as the notice's reply fills it: who it is from (the mailbox's address), its words, its state.
    static func outbox(_ m: AppModel) -> [ControlRow] {
        m.core.outbox().enumerated().map { (i, e) -> ControlRow in
            let account = PhoneAccounts.of(e.draft.fromAccountId, in: m)
            return ["ax": "\(region).outbox.\(i)", "id": e.id, "from_account": e.draft.fromAccountId, "from_address": account.address,
                    "thread": e.draft.replyToThreadId ?? "", "body": e.draft.body, "state": stateWord(e.state)]
        }
    }

    static func stateWord(_ s: OutboxState) -> String {
        switch s {
        case .undoable: return "undoable"
        case .sent: return "sent"
        case .cancelled: return "cancelled"
        case .sending: return "sending"
        case .scheduled: return "scheduled"
        case .failed: return "failed"
        case .late: return "late"
        case .waitingForNetwork: return "waiting_for_network"
        }
    }
}
