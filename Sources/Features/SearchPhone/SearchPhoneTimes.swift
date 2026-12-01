import Foundation

/// UNIT T4.1 (the lead's order of 28 Nov; the owner's phone: first results 1469 to 2138 ms after the last letter, the split unknown): what the
/// search's answers of ONE letter did, for the rest line (SearchPhoneJob.logAtRest) and rows iphone-search.state. Plain statics, never observed;
/// integers only.
@MainActor
enum SearchPhoneTimes {
    /// Answers taken since the last letter (receive, past its guard), and each stage's ARRIVAL since the letter (-1: none came).
    private(set) static var answers = 0
    private(set) static var wordsMs = -1
    private(set) static var rankedMs = -1
    /// The job's own time of the build that landed last (-1 before any).
    private(set) static var makeMs = -1
    /// T4.2: a build of this letter has landed. Until then an answer of this letter makes no running build old (SearchPhoneJob.answered).
    private(set) static var landedThisLetter = false

    static func letter() { answers = 0; wordsMs = -1; rankedMs = -1; landedThisLetter = false }

    /// An answer arrived `ms` after the letter. It is the ranked one when it carries the meaning order (search_cmd.rs: a related mail, or a mail
    /// with its closeness, a score above the no-vector score); else a words answer (the first page or the first list).
    static func arrived(_ ms: Int, _ found: [SearchHit]) {
        answers &+= 1
        if ranked(found) { rankedMs = ms } else { wordsMs = ms }
    }

    static func landed(makeMs ms: Int) { makeMs = ms; landedThisLetter = true }

    nonisolated static func ranked(_ found: [SearchHit]) -> Bool {
        found.contains { h in
            if case .related = h.matchedIn { return true }
            if case .meaningOnly = h.matchedIn { return h.score > -WhooshConstants.NO_VECTOR_SCORE_BELOW }
            return false
        }
    }

    /// The rest line's tail. Every value is an Int printed by `\(Int)` (digits, a leading minus for -1), so the line keeps the log reader's characters.
    static func word(dropped: Int, rows: Int, names: Int) -> String {
        #if os(iOS)   // unit SA1 step 2: the phone's line ends with first_rows= and rest_ms= (SearchPhoneFirst)
        return " answers=\(answers) words_ms=\(wordsMs) ranked_ms=\(rankedMs) dropped=\(dropped) rows=\(rows) names=\(names) make_ms=\(makeMs)" + stagesWord() + SearchPhoneFirst.word
        #else
        return " answers=\(answers) words_ms=\(wordsMs) ranked_ms=\(rankedMs) dropped=\(dropped) rows=\(rows) names=\(names) make_ms=\(makeMs)"
        #endif
    }

    #if os(iOS)
    /// unit SR7b: the word index's stage times of the last search (the engine's state `search/last/stages`, numbers only) as ` st_<name>=<n>`,
    /// in a fixed order, -1 for a number not served; empty when the core serves none (the fixture core, or no search yet).
    /// SR7d (the lead's ruling, way 1): on the line between the old words and SearchPhoneFirst.word, so the line still ENDS with
    /// first_rows= and rest_ms= (FL525).
    static func stagesWord() -> String {
        guard let json = CoreHost.shared.core.state(path: "search/last/stages"), let data = json.data(using: .utf8),
              let o = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return "" }
        let keys = ["forms_ms", "match_ms", "places_ms", "order_ms", "page_ms", "rest_ms", "slow_forms_ms", "walked", "kept", "guard", "matches", "segments", "stopped"]
        return keys.map { k in " st_\(k)=\((o[k] as? NSNumber)?.intValue ?? -1)" }.joined()
    }
    #endif

    static var facts: [String: Any] { ["answers": answers, "words_ms": wordsMs, "ranked_ms": rankedMs, "make_ms": makeMs] }
}
