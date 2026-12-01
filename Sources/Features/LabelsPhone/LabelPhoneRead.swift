import Foundation

/// What the pages read of a label that the Mac's inspector model does not hold: its mail, its scope in words.
/// Nothing is stored here.
@MainActor
enum PhoneLabelReader {
    /// Every message that carries the label, across tabs and accounts, newest first.
    static func mail(_ id: String, _ m: AppModel) -> [InboxRow] {
        var seen = Set<String>()
        return m.tabIds.flatMap { m.core.inbox(query: InboxQuery(tabId: $0, accountId: nil, labelId: id)) }
            .filter { seen.insert($0.messageId).inserted }
            .sorted { $0.receivedAtMs > $1.receivedAtMs }
    }

    /// "All mailboxes", or the account the label applies to.
    static func scope(_ s: LabelScope) -> String {
        switch s {
        case .all: return Words.text("All mailboxes")
        case .account(let a): return AccountBook.shared.account(a)?.name ?? a
        }
    }

    /// What the AI said of one picked mail, from its filing (`message/<id>/filing`): a refused or unavailable answer is "could not sort", never a "no".
    static func couldNotSort(_ messageId: String, _ m: AppModel) -> Bool {
        guard let f = StoredRules.object(m.core.state(path: "message/\(messageId)/filing")) as? [String: Any] else { return false }
        let ai = f["ai"] as? String
        return ai == "refused" || ai == "no_provider"
    }
}

/// What the AI said of one picked mail.
enum PhoneVerdict: String, Sendable { case yes, no, couldNot = "could_not_sort" }

/// One mail step 1 picked, with the AI's ruling.
struct PhoneRuling: Equatable, Sendable, Identifiable {
    let id: String
    let sender: String
    let subject: String
    let verdict: PhoneVerdict
}

extension PhoneLabelReader {
    /// The mails the draft's entry rules catch, each with the AI's ruling: in the label (yes), not in it (no), or the AI could not answer (never a no).
    /// At most `LabelsPhoneLimits.listRows` rows.
    static func rulings(_ id: String, _ m: AppModel) -> [PhoneRuling] {
        let rows = LabelsContactsPhoneState.shared.editor.proof.rows.prefix(LabelsPhoneLimits.listRows)
        let kept = Set(mail(id, m).map(\.messageId))
        return rows.map { r in
            let verdict: PhoneVerdict = couldNotSort(r.id, m) ? .couldNot : (kept.contains(r.id) ? .yes : .no)
            return PhoneRuling(id: r.id, sender: r.senderName, subject: r.subject, verdict: verdict)
        }
    }
}
