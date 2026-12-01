import Foundation

/// One offer on the line above the field (screen 19). A tap makes a pill in the field and takes the typed word it stood for out of the text
/// (SPEC A142: a word typed alone never becomes a pill; only a tapped offer does), or, for a new message, runs the one act.
struct SearchPhoneSuggestion: Identifiable, Equatable {
    enum Kind: String { case sender, domain, label, file, year, message }
    /// the ax part: `suggest.<index>` is the control, this id is the offer's own (`sender.<slug>`, `file`, `year` ...)
    let id: String
    let kind: Kind
    /// the offer as drawn: "From Linea Supply", "Label Suppliers", "Has a file", "This year", "From domain linea-example.test"
    let title: String
    /// the number of people behind a domain, the address behind a person; "" for the rest
    let detail: String
    /// the typed word the offer stands for; "" when it stands for none
    let replaces: String
    /// the pill a tap makes; nil for a domain (the domain filter), a file (the attachment filter) and a message (an act)
    let pill: SearchPhonePill?
    /// a person's address, a domain, a label's name
    let value: String
}

/// The offers for the typed words. People and domains come from the Mac's own reads (`PeopleRead`, `DomainRead`), the label match from the Mac's
/// `SearchSuggest.match`: nothing is worked out again on the phone. Read with each search turn, never in a key's frame.
@MainActor
extension SearchPhoneModel {
    func resetField() {
        #if os(iOS)
        // FR2 A (the frame check's focus-of on 492ec9d7e): the flag up belongs to an OPENING. open() runs this before `active = true`, close()
        // before `active = false`: at a close the field leaves with its flag down, so its leave write (PhoneFootFind, N4.4) clears the focus record
        filtersOpen = false; keyboardUp = !active; suggestions = []; commands = []; moving = false; commandSays = ""
        #else
        filtersOpen = false; keyboardUp = true; suggestions = []; commands = []; moving = false; commandSays = ""
        #endif
        downByReturn = false   // N2.2: an open starts with the keyboard up
    }

    /// The domain offers keep their own list: the socket row `iphone-search.domain` reads it (SPEC A153).
    func readSuggestions() {
        let typed = app.typed
        let plain = typed.trimmingCharacters(in: .whitespaces)
        guard !naming, !plain.isEmpty else { suggestions = []; domainOffers = []; return }
        let words = typed.split(whereSeparator: \.isWhitespace).map(String.init)
        if typed.last?.isWhitespace == false, let last = words.last, !DomainRead.letters(last).isEmpty {
            // UNIT Q1.3: the people and the domains are read by the search's job (the newest letters win); the offers land after, never in the letter's turn
            let core = app.core
            SearchPhoneJob.ask("offers") {
                let people = PeopleRead.people(core: core, prefix: last), domains = DomainRead.domains(core: core, prefix: last)
                return { SearchPhoneModel.shared.offersLanded(typed, words, last, people, domains) }
            }
            return
        }
        domainOffers = []
        suggestions = plainOffers()
    }

    /// The offers' landing: only for the text still in the field.
    func offersLanded(_ typed: String, _ words: [String], _ last: String, _ people: [PersonSuggestion], _ domains: [SenderDomain]) {
        guard active, typed == app.typed, !naming else { return }
        let found = self.people(last, people)
        suggestions = found.senders + domainOffer(last, domains) + labelOffers(words) + plainOffers() + found.message
    }

    private func plainOffers() -> [SearchPhoneSuggestion] {
        var out: [SearchPhoneSuggestion] = []
        if !filters.attachment {
            out.append(SearchPhoneSuggestion(id: "file", kind: .file, title: Words.text("Has a file"), detail: "", replaces: "", pill: nil, value: ""))
        }
        if !filters.extra.contains(where: { $0.id == Self.yearId }) { out.append(yearOffer) }
        return out
    }

    static let yearId = "extra.year"

    /// The people the last typed letters start, asked of the engine: "From <name>" for the first two who sent mail, "New message to <name>" for the first.
    private func people(_ last: String, _ found: [PersonSuggestion]) -> (senders: [SearchPhoneSuggestion], message: [SearchPhoneSuggestion]) {
        let senders = found.prefix(2).filter { $0.fromCount > 0 }.map { p -> SearchPhoneSuggestion in
            let chip = SearchChip(kind: .from, value: p.address, source: "")
            let pill = SearchPhonePill(id: "extra.from." + Self.slug(p.address), label: Words.text("From %@", p.name), words: chip.canonical)
            return SearchPhoneSuggestion(id: "sender." + Self.slug(p.address), kind: .sender, title: pill.label, detail: p.address, replaces: last, pill: pill, value: p.address)
        }
        let message = found.first.map { p in
            [SearchPhoneSuggestion(id: "message." + Self.slug(p.address), kind: .message, title: Words.text("New message to %@", p.name), detail: p.address, replaces: "", pill: nil, value: p.address)]
        } ?? []
        return (senders, message)
    }

    /// "From domain <domain>" for the letters typed last (SPEC A153), the Mac's own row (`SearchSuggest.build`).
    private func domainOffer(_ last: String, _ found: [SenderDomain]) -> [SearchPhoneSuggestion] {
        let source = SearchSuggest.Source(people: [], labels: [], folders: [], recents: [], domains: found)
        domainOffers = SearchSuggest.build(draft: app.typed, chips: [], source: source, recentMax: 0).filter { $0.kind == .domain }
        return domainOffers.compactMap { o in
            guard let chip = o.chip, chip.kind == .domain else { return nil }
            return SearchPhoneSuggestion(id: "domain." + Self.slug(chip.value), kind: .domain, title: Words.text("From domain") + " " + o.title, detail: o.detail,
                                         replaces: o.replaces ?? last, pill: nil, value: chip.value)
        }
    }

    private func labelOffers(_ words: [String]) -> [SearchPhoneSuggestion] {
        var out: [SearchPhoneSuggestion] = []
        for l in labelNames {
            guard out.count < 1, let hit = SearchSuggest.match(l, typed: words) else { continue }
            let chip = SearchChip(kind: .label, value: l, source: "")
            let pill = SearchPhonePill(id: "extra.label." + Self.slug(l), label: chip.title, words: chip.canonical)
            if !filters.extra.contains(pill) { out.append(SearchPhoneSuggestion(id: "label." + Self.slug(l), kind: .label, title: chip.title, detail: "", replaces: hit.word, pill: pill, value: l)) }
        }
        return out
    }

    /// "This year": mail from the first of January on, the pill's words the colon form the engine reads.
    private var yearOffer: SearchPhoneSuggestion {
        let cal = SearchQuery.english
        let first = cal.date(from: DateComponents(year: cal.component(.year, from: Date()), month: 1, day: 1)) ?? Date()
        let chip = SearchChip(kind: .after, value: SearchQuery.day(first), source: "", when: first)
        let pill = SearchPhonePill(id: Self.yearId, label: Words.text("This year"), words: chip.canonical)
        return SearchPhoneSuggestion(id: "year", kind: .year, title: pill.label, detail: "", replaces: "", pill: pill, value: "")
    }

    /// A tap on an offer: the pill is made, the typed word it stood for leaves the field, the list narrows on the same frame.
    @discardableResult
    func chooseSuggestion(_ index: Int) -> Bool {
        settle()
        guard suggestions.indices.contains(index) else { return false }
        let s = suggestions[index]
        switch s.kind {
        case .message:
            coveredAt = Date()      // a sheet covers the search now: the focus the frame's field loses under it is not the owner's putting the keyboard away
            PhoneRouter.shared.compose()
            ComposerModel.shared.to = [s.value]
            return true
        case .domain: filters.domain = s.value
        case .file: filters.attachment = true
        default: if let p = s.pill, !filters.extra.contains(p) { filters.extra.append(p) }
        }
        takeWord(s.replaces)
        suggestions = []; domainOffers = []; menu = nil
        filtersChanged()
        return true
    }

    /// The typed word an offer stood for leaves the end of the field's text.
    private func takeWord(_ word: String) {
        guard !word.isEmpty else { return }
        var typed = app.typed.trimmingCharacters(in: .whitespaces)
        if typed.hasSuffix(word) { typed.removeLast(word.count) }
        app.typed = typed.trimmingCharacters(in: .whitespaces)
    }

    /// An id part from a value: letters and digits, the rest a dash.
    static func slug(_ s: String) -> String {
        String(s.lowercased().map { $0.isLetter || $0.isNumber ? $0 : "-" })
    }
}

@MainActor
extension SearchPhoneModel {
    /// The offers stand above the field while the keyboard is up and nothing else is open over it.
    var showsOffers: Bool { !suggestions.isEmpty && keyboardUp && menu == nil && !naming && !moving }
}
