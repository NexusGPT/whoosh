#if os(iOS)
import Foundation

/// UNIT SA1 STEP 2 (the lead's ruling of 29 Nov 11:24; the owner's phone: `first=` far over 100 ms with `hits=1000`): an answer of words is built
/// in two steps. Its FIRST PAGE (its first SEARCH_FIRST_PAGE hits: at most that many rows read, fromHits on them alone) is built and shown as soon
/// as the answer lands. The REST follows, in pieces of the search's job: SEARCH_FIRST_PAGE rows read per piece, each piece's landing on the main
/// thread only keeping its rows with the page's (hitRowsCache); then the whole answer is built off the main thread from the rows kept and lands in
/// one write, as every build. The rest's pieces are of their own kind ("rest"): a piece never replaces a newer answer's waiting build, and a
/// newer rest replaces an older waiting piece. A newer letter or answer drops the rest at its next landing (`gen`: SearchPhoneJob.answered moves
/// it once a build of the letter landed). The facts, on the rest line (SearchPhoneTimes.word): `first_rows`, the rows of the
/// first answer shown, and `rest_ms`, from it to the whole list's landing (0 when the whole list was the first shown).
@MainActor
enum SearchPhoneFirst {
    private static var letter = -1
    private(set) static var firstRows = -1
    private(set) static var restMs = -1
    private static var shownAt: CFAbsoluteTime = 0
    /// rows the page and the rest's pieces read for the answer being built (the rest line's `rows=` of the whole list)
    private static var read = 0

    /// The rest line's tail: numbers only (-1 when this letter showed no answer of words).
    static var word: String { letter == SearchPhoneJob.letterN ? " first_rows=\(firstRows) rest_ms=\(restMs)" : " first_rows=-1 rest_ms=-1" }

    /// An answer of words is built here (true): the first page first when it holds more hits than the page, else the whole answer at once.
    /// False: not an answer of words (an opened smart folder, filters alone, a quoted figure): the caller builds it.
    static func build(_ i: SearchBuildInput, core: WhooshCore) -> Bool {
        guard i.folderId == nil, i.words != nil, let hits = i.hits else { return false }
        let page = Array(hits.prefix(WhooshConstants.SEARCH_FIRST_PAGE)), whole = page.count == hits.count
        let first = whole ? i : with(i, hits: page, rows: i.cachedRows)
        SearchPhoneJob.ask("build") {
            let held = whole ? (matches: true, related: true) : heldIn(hits), b = whole ? SearchPhoneModel.make(first, core: core) : trimmed(SearchPhoneModel.make(first, core: core), related: held.related)
            // the rest asked before the page lands: the queue is not empty, so the page's landing writes no rest line (SearchPhoneJob.logAtRest)
            return {
                read = b.rowsRead; if !whole { rest(i, core: core, asked: Set(page.map(\.messageId))) }
                if !whole, b.gen == SearchPhoneJob.gen { known = (held.matches, held.related, b.everyResult.map(\.row.messageId)) }
                land(b, whole: whole)
            }
        }
        return true
    }

    /// One piece of the rest: the next SEARCH_FIRST_PAGE ids with no row kept read off the main thread, kept on landing; with none left, the whole
    /// answer built from the rows kept. Dropped when a newer letter or answer moved `gen`.
    private static func rest(_ i: SearchBuildInput, core: WhooshCore, asked: Set<String>) {
        guard i.gen == SearchPhoneJob.gen, let w = i.words, let hits = i.hits else { return }
        let kept = SearchPhoneModel.shared.hitRowsCache[w] ?? []
        var seen = asked.union(kept.map(\.messageId))
        let ids = Array(hits.map(\.messageId).filter { seen.insert($0).inserted }.prefix(WhooshConstants.SEARCH_FIRST_PAGE))
        guard !ids.isEmpty else {
            let all = with(i, hits: hits, rows: kept)
            SearchPhoneJob.ask("rest") { let b = SearchPhoneModel.make(all, core: core); return { var w = b; w.rowsRead = read; land(w, whole: true) } }
            return
        }
        SearchPhoneJob.ask("rest") {
            let rows = core.rowsForMessages(messageIds: ids)
            return {
                guard i.gen == SearchPhoneJob.gen, SearchPhoneModel.shared.active else { return }
                SearchPhoneModel.shared.hitRowsCache[w] = (SearchPhoneModel.shared.hitRowsCache[w] ?? []) + rows; read += ids.count
                rest(i, core: core, asked: asked.union(ids))
            }
        }
    }

    /// A build's landing: the first answer shown of this letter gives `first_rows`; a whole list gives `rest_ms`. Then SearchPhoneJob.landBuild,
    /// which drops it when a newer letter or answer came.
    private static func land(_ b: SearchBuilt, whole: Bool) {
        if whole, b.gen == SearchPhoneJob.gen { known = nil }   // correction 1: the whole list's counts are the answer's
        if b.gen == SearchPhoneJob.gen, SearchPhoneModel.shared.active {
            let now = CFAbsoluteTimeGetCurrent()
            if SearchPhoneJob.firstResultsMs < 0 { letter = SearchPhoneJob.letterN; firstRows = b.results.count; shownAt = now; restMs = whole ? 0 : -1 }
            else if whole { restMs = Int(((now - shownAt) * 1000).rounded()) }
        }
        SearchPhoneJob.landBuild(b)
    }

    /// CORRECTION 1 (the lead, 29 Nov 11:29: the count line never shows the page's count as the answer's). While the page stands for its answer:
    /// whether every hit of the answer that is a match, and every related one, stands in the page (then the page's built count of that kind is
    /// the answer's own: the same rows, filters and one row per conversation), and the ids of the page as landed.
    private static var known: (matches: Bool, related: Bool, ids: [String])?

    /// One pass over the answer's hits by their kind (the engine's: related, the rest by meaning or date, else a word match), no row read.
    nonisolated static func heldIn(_ hits: [SearchHit]) -> (matches: Bool, related: Bool) {
        var held = (matches: true, related: true)
        for (n, h) in hits.enumerated() where n >= WhooshConstants.SEARCH_FIRST_PAGE {
            if case .related = h.matchedIn { held.related = false } else if case .meaningOnly = h.matchedIn {} else { held.matches = false }
        }
        return held
    }

    /// The page as shown: no mail of the rest (its count is known when the whole list lands: the closed line waits for it), and no related mail
    /// while some related hit stands after the page.
    nonisolated static func trimmed(_ b: SearchBuilt, related: Bool) -> SearchBuilt {
        var t = b
        let keep = { (r: SearchResult) in r.part == .match || (related && r.part == .related) }
        t.everyResult = b.everyResult.filter(keep); t.results = b.results.filter(keep)
        return t
    }

    /// The count line while the page stands for its answer: nil when the page holds every match and related hit (the counts are the answer's)
    /// or when another list is shown; else the matches' count alone when every match is in the page, else no figure.
    static func countLine(_ m: SearchPhoneModel, stale: String) -> String? {
        guard let k = known, m.everyResult.map(\.row.messageId) == k.ids, !(k.matches && k.related) else { return nil }
        return (k.matches ? SearchMacModel.countLine(m.matchedCount) : Words.text("Searching")) + stale
    }

    /// `i` with other hits and other rows kept.
    private static func with(_ i: SearchBuildInput, hits: [SearchHit], rows: [InboxRow]?) -> SearchBuildInput {
        SearchBuildInput(gen: i.gen, query: i.query, words: i.words, hits: hits, cachedRows: rows, corpus: i.corpus, names: i.names, folderId: i.folderId,
                         accountId: i.accountId, sender: i.sender, restOpen: i.restOpen)
    }
}
#endif
