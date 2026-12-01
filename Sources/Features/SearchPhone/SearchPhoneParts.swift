import Foundation

/// The three parts of the list, the Mac's rule (SPEC A150, docs/lanes/list-p1.md): the matches (the typed letters are in the mail), the related mail
/// (none of the letters, closeness clearly above that search's average: the engine decides, `SearchResult.part`), then one closed line "All other mail"
/// that opens the rest. The engine's order is kept; nothing here re-orders it or scores a mail. The count line reads "N matches · M related".
@MainActor
extension SearchPhoneModel {
    /// Keeps the whole answer in `everyResult` and the rows to draw in `results`. While the first answer waits for its ranking (stage "words") the
    /// other mails are not listed, as on the Mac.
    /// UNIT Q1.2: the same rule as a pure function, run by the build's job off the main thread (SearchPhoneJob); the results are assigned in one write.
    nonisolated static func parts(_ listed: [SearchResult], stage: String, restOpen: Bool) -> (every: [SearchResult], shown: [SearchResult], tailPending: Bool) {
        let tail = stage == "words" && listed.contains { $0.part != .match }
        let every = listed.filter { !(stage == "words" && $0.part != .match) }
        return (every, restOpen ? every : every.filter { $0.part != .rest }, tail)
    }

    /// How many conversations match (one per thread): the number the count line says.
    /// UNIT Q1.2: each count is made once per write of `everyResult` (its didSet, SearchPhoneJob.counts), never per body.
    public var matchedCount: Int { SearchPhoneJob.counts.matched }
    public var relatedCount: Int { SearchPhoneJob.counts.related }
    /// How many conversations stand behind the closed line.
    public var restCount: Int { SearchPhoneJob.counts.rest }
    /// How many rows stand above the closed line.
    public var upperCount: Int { SearchPhoneJob.counts.upper }
    /// The closed line is on the list: the rest is known (not while the first answer waits for its ranking) and not empty.
    public var showsMore: Bool { stage != "words" && restCount > 0 }

    /// The thin line above the related mail (the Mac's `SearchResultsList.titles`, the same function): "Related" where related mail stands, the ranking
    /// line while the first answer waits for it, "Other mails, by date" with no meaning order; nil when there is none.
    public var dividerTitle: String? {
        SearchResultsList.titles(related: relatedCount, rest: restCount, stage: stage, tailPending: tailPending).first
    }

    /// The list says "No match": no mail holds the letters and none is related (the closed line stays under it when mail stands behind it).
    public var showsNoMatch: Bool { (phase == .results || phase == .none) && upperCount == 0 && !tailPending }

    /// "N matches · M related" (the Mac's words, `SearchMacModel.countLine`); with both 0 the board's screen 21 line, "0 matches · 0 related".
    public var countLine: String {
        let stale = answerStale ? " \u{B7} " + Words.text("Searching") : ""   // unit Q2.1: the count kept, a newer answer on its way
        #if os(iOS)
        if let line = SearchPhoneFirst.countLine(self, stale: stale) { return line }   // unit SA1 step 2 correction 1: never the page's count as the answer's
        #endif
        if let words = meaningNotRun { return SearchMacModel.countLine(matchedCount) + " · " + words + stale }   // unit M1.5: never "0 related" for a meaning search that did not run
        let line = SearchMacModel.countLine(matches: matchedCount, related: relatedCount)
        return (line.isEmpty ? Words.text("%lld matches · %lld related", 0, 0) : line) + stale
    }

    /// A tap on the closed line: the rest opens under it, the same tap closes it. The rows above stay as they are.
    @discardableResult
    public func toggleRest() -> Bool {
        settle()
        guard showsMore else { return false }
        restOpen.toggle()
        results = restOpen ? everyResult : everyResult.filter { $0.part != .rest }
        return true
    }
}
