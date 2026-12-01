import Foundation

/// One pill of the field as the screen draws it and the socket serves it: `kind` is the ax part (`account`, `sender`, `domain`, `date`,
/// `attachment`, or `extra.<…>` for a pill a tapped offer made).
struct SearchPhonePillRow: Identifiable, Equatable, Sendable {
    let kind: String
    let label: String
    var id: String { kind }
}

/// What the socket verb `rows` reads for the field's own parts: the pills, the offers above the field, the commands among the results, the account
/// card of "Move to another account", and the idle screen's lines. Every read settles the search first, as the other rows do.
@MainActor
extension SearchPhoneRows {
    /// The pills of the field: the account, the sender, the domain, the date, the file, then the tapped offers, each with its × beside it.
    static var pills: [SearchPhonePillRow] {
        let f = s.filters
        var out: [SearchPhonePillRow] = []
        if s.folderId != nil { out.append(SearchPhonePillRow(kind: "folder", label: s.folderName)) }
        if let a = f.accountId { out.append(SearchPhonePillRow(kind: "account", label: PhoneAccounts.of(a, in: s.app).name)) }
        if let n = f.sender { out.append(SearchPhonePillRow(kind: "sender", label: Words.text("From %@", n))) }
        if let d = f.domain { out.append(SearchPhonePillRow(kind: "domain", label: Words.text("From %@", "@" + d))) }
        if let m = f.beforeMonth { out.append(SearchPhonePillRow(kind: "date", label: Words.text("Before %@", m))) }
        if f.attachment { out.append(SearchPhonePillRow(kind: "attachment", label: Words.text("Has a file"))) }
        return out + f.extra.map { SearchPhonePillRow(kind: $0.id, label: $0.label) }
    }

    static var field: [String: (AppModel) throws -> [ControlRow]] { [
        "iphone-search.pill": { _ in
            s.settle()
            return pills.map { p in ["ax": "iphone-search.pill.\(p.kind)", "kind": p.kind, "label": p.label, "clear": "iphone-search.pill.\(p.kind).remove"] }
        },
        // the offers above the field (SPEC A142, A153): a tap makes the pill; none while the keyboard is down or a card is open
        "iphone-search.suggest": { _ in
            s.settle()
            return s.suggestions.enumerated().map { i, o in
                ["ax": "iphone-search.suggest.\(i)", "id": o.id, "kind": o.kind.rawValue, "title": o.title, "detail": o.detail, "replaces": o.replaces, "value": o.value]
            }
        },
        // "From domain <domain>" for the letters typed last, the Mac's own rows (SPEC A153)
        "iphone-search.domain": { _ in
            s.settle()
            return s.domainOffers.map { o in ["ax": "iphone-search.domain", "domain": o.chip?.value ?? o.title, "title": Words.text("From domain"), "people": o.detail, "chip": o.chip?.title ?? ""] }
        },
        // the commands the typed words name, listed first among the results
        "iphone-search.commands": { _ in
            s.settle()
            return s.commands.enumerated().map { i, c in ["ax": "iphone-search.commands.\(i)", "id": c.id, "title": c.title, "detail": c.detail, "says": s.commandSays] }
        },
        // "Move to another account": the accounts of the card, only while it is open
        "iphone-search.move": { _ in
            guard s.moving else { return [] }
            return PhoneAccounts.all(s.app).enumerated().map { i, a in ["ax": "iphone-search.move.\(i)", "id": a.id, "title": a.name, "detail": a.address, "says": s.commandSays] }
        },
        "iphone-search.folder": { _ in s.folders.enumerated().map { i, f in ["ax": "iphone-search.folder.\(i)", "id": f.id, "title": f.name, "rule": f.ruleWords] } },
        "iphone-search.person": { _ in s.idlePeople.enumerated().map { i, n in ["ax": "iphone-search.person.\(i)", "title": n, "initials": SearchPhoneModel.initials(n)] } },
        // screen 18: the three lists before any letter
        "iphone-search.idle": { _ in
            s.settle()
            guard s.phase == .idle else { return [] }
            return [["ax": "iphone-search.idle", "recent": s.recents.count, "folders": s.folders.count, "people": s.idlePeople.count]]
        },
        // the quiet line under the closed one while the meaning index is still being made: "Search by meaning: N of M mails ready"
        "iphone-search.index": { _ in
            guard let line = SearchPhoneIndex.line else { return [] }
            return [["ax": "iphone-search.index", "text": line]]
        },
    ] }
}
