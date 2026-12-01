import SwiftUI
import Observation

/// The keys the closed Duo's side column draws for the search: the frame's one model of keys (docs/IPHONE-CONTRACT.md section 3; the Duo board's
/// `K.search`). Cancel stands in the way-out slot, Filter and Save in the tools slots; the field stays across the foot and is this screen's own.
/// Registered once, here; the frame draws them in the column and never draws them a second time on a phone: with no column the set is nil and this
/// screen draws its own Cancel, its Filter and Save in the count line, and its Mailboxes and Compose keys beside the field.
@MainActor
enum SearchPhoneKeys {
    static let surface = "iphone-search"
    /// N1.14 (unit N1 round 5): how often `set()` ran since launch (served `keys_set_runs` on `rows iphone-search.state`, beside the frame's
    /// `foot_body_runs`): a runaway shows before it hangs. This row's own read counts one.
    static var setRuns = 0

    /// The frame puts the keys in the system's column: an edge is reported and the placement is `own` (the frame's own reading, `PhoneFrameState`).
    static var columnUp: Bool {
        let c = PhoneFrameState.shared.context
        return c.columnEdge != nil && c.columnPlace == .own
    }

    /// The frame's one foot: the typing field (`PhoneFootFind`: the words typed and whether the field holds the keyboard are this screen's own state,
    /// the frame draws the field and lifts it above the keyboard) and the keys around it. Keyboard up: Cancel. Keyboard down (after Return): Mailboxes
    /// and Compose beside the field (screens 19 and 20). The closed Duo's column: Cancel, Filter and Save, the field alone across the foot.
    ///
    /// N1.13 (unit N1 round 5): THE KEYS ARE HANDED WHEN THE SCREEN'S STATE CHANGES, never built in a body or a layout read. `set()` is what the frame's
    /// provider and the screen read: the set last HANDED (a stored value, no work). `hand()` builds it (`build()`) under observation of exactly what the
    /// build reads (the query, the results, the pills, the offers, the keyboard, the save card, the column); when one of those changes, the next turn of
    /// the main queue hands again, outside any pass. A hand of an equal set (same ids, words, signs, pills and offers) writes nothing.
    static func set() -> PhoneKeySet? {
        setRuns &+= 1   // N1.14
        let s = SearchPhoneModel.shared
        if !s.active || s.naming { return nil }   // as build() says (its guard is the one the checks pin)
        return s.handedKeys
    }

    /// How often the set was BUILT since launch (served `keys_builds`): one per change of what it reads, never one per pass.
    static var builds = 0
    nonisolated(unsafe) private static var handGen = 0   // read by the watch off the main actor too (a counter)
    /// N1.18 (unit N1 round 6): why the last hand ran (`open`, `watch`, and since N1.17 the writer's own word), and whether the watch has seen a
    /// change whose hand has not run yet (a hand OWED). Served `keys_last_hand` and `keys_owed` on `rows iphone-search.state`.
    static var lastReason = ""
    /// Set by the watch the moment a read value is about to change (its willSet), cleared by the hand: a plain flag, written off the main actor
    /// only by that watch (a Bool, read by the socket's row).
    nonisolated(unsafe) static var owed = false

    /// Builds the set now and hands it when it differs from the one handed; then watches what the build read, once. Called by the screen's open and by
    /// its own watch (never from a body: a door, `open()`, or the watch's next turn).
    static func hand(_ reason: String = "open") {
        handGen &+= 1
        let gen = handGen
        lastReason = reason
        owed = false
        let built = withObservationTracking { build() } onChange: {
            if gen == handGen { owed = true }   // only the live watch owes a hand (an older one ends here)
            DispatchQueue.main.async { MainActor.assumeIsolated { if gen == handGen { hand("watch") } } }   // a newer hand took over: this watch ends
        }
        builds &+= 1
        let s = SearchPhoneModel.shared
        let sig = signature(built)
        if sig != s.handedSig { s.handedSig = sig; s.handedKeys = built }
    }

    /// What makes two sets the same for the frame: each key's id, slot, word and sign, the pills' and offers' ids and words; nil is its own word.
    private static func signature(_ set: PhoneKeySet?) -> [String] {
        guard let set else { return ["nil"] }
        return set.keys.map { "\($0.id)|\($0.slot)|\($0.word)|\($0.symbol)" }
            + (set.find?.pills ?? []).map { "pill|\($0.id)|\($0.words)" } + (set.find?.offers ?? []).map { "offer|\($0.id)|\($0.words)" }
    }

    /// The set as the screen's state makes it now (the frame's one model of keys).
    static func build() -> PhoneKeySet? {
        let s = SearchPhoneModel.shared
        // the save sheet covers the foot: with the sheet up the frame draws no bar (the way the inbox's own sheets and its selection do), so Save can be seen and pressed
        guard s.active, !s.naming else { return nil }
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        var keys = [PhoneKey(id: id(.field, nil), slot: .field, symbol: "magnifyingglass", word: "Search or type a command") { _ = s.focusField() }]
        if columnUp {
            keys.append(PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "xmark", word: "Cancel") { _ = s.close() })
            keys.append(PhoneKey(id: id(.tools, 0), slot: .tools, symbol: "line.3.horizontal.decrease", word: "Filter") { _ = s.toggleFilters() })
            // Save: a column key whenever there are results to save, the keyboard up or down (drawings O3 and C4 draw it there); the frame's fit rule decides what
            // the column can hold
            if s.canSave { keys.append(PhoneKey(id: id(.tools, 1), slot: .tools, symbol: "folder.badge.plus", word: "Save") { _ = s.startSaving() }) }
        } else if s.keyboardUp {
            keys.append(PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "xmark", word: "Cancel") { _ = s.close() })
        } else {
            keys.append(PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "tray", word: "Mailboxes") { PhoneRouter.shared.showMailboxes() })
            keys.append(PhoneKey(id: id(.fieldKey, nil), slot: .fieldKey, symbol: "square.and.pencil", word: "Compose") { PhoneRouter.shared.compose() })
        }
        // a focus lost while another screen stands over the search (the composer) is not the owner putting the keyboard away
        // Return runs the search (the screen's own submit); the pills a tapped offer made stand inside the field before the typed words, each cross removes its filter
        let pills = SearchPhoneRows.pills.map { p in PhoneFootPill(id: "iphone-search.pill.\(p.kind)", words: p.label) { _ = s.clearFilter(p.kind) } }
        // the offers stand in the frame's line directly above the raised field (frame 19 `.sug`), crisp, never under the page's fade; the ids stay `iphone-search.suggest.<i>`
        let offers: [PhoneFootOffer] = s.showsOffers ? s.suggestions.enumerated().map { i, o in
            PhoneFootOffer(id: "iphone-search.suggest.\(i)", words: o.kind == .domain && !o.detail.isEmpty ? o.title + " " + o.detail : o.title) { _ = s.chooseSuggestion(i) }
        } : []
        let find = PhoneFootFind(text: Binding(get: { AppModel.shared.typed }, set: { AppModel.shared.typed = $0 }),
                                 focused: Binding(get: { s.keyboardUp }, set: { if s.active { s.fieldFocus($0) } }),
                                 submit: { _ = s.submit() }, pills: pills, offers: offers)
        return PhoneKeySet(surface: surface, keys: keys, find: find)
    }
}
