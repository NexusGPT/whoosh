import Foundation
import Observation   // K2.2: withObservationTracking

/// What a search asks of the core, and what it shows. The same reading as the Mac's field: plain words go to the core
/// (`Command.search`, the hits come back on the Search stream), filters alone and a quoted figure run on the local engine, and a core
/// that refuses falls back to it. Typing never waits: the rows on screen stay until the new answer replaces them.
@MainActor
extension SearchPhoneModel {
    func subscribe() {
        listenForMeaning()
        if resetToken == nil {
            // queue nil: the block runs on the posting thread at once (FixtureEvents posts on the main actor), so the next command meets a clean search
            resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
                MainActor.assumeIsolated { if SearchPhoneModel.shared.active { _ = SearchPhoneModel.shared.close() } }
            }
        }
        guard searchSub == nil else { return }
        searchSub = app.core.subscribe(stream: .search, sink: SearchHitSink { [weak self] q, h in self?.receive(q, h) })
    }

    /// The Search stream's answer: kept by the words asked for, and the rows are built from it when it is the answer awaited.
    func receive(_ query: String, _ found: [SearchHit]) {
        // T4.3: the rows read for these words by an earlier answer of THIS letter are kept (the build reads only the ids they lack); else let go
        hitCache[query] = found; if !(SearchPhoneTimes.answers > 0 && query == hitsFor) { hitRowsCache[query] = nil }
        guard query == awaiting || (awaiting.isEmpty && active && folderId == nil && SearchEngine.coreWords(engineQuery(includingSender: false)) == query) else { return }   // with T2.3: a later answer of the words shown (the whole list after the first page, the ranked list) is drawn too
        SearchPhoneJob.answered()   // unit Q1.1, Q1.2: the answer's stamp; a build of an older answer is now older
        SearchPhoneTimes.arrived(SearchPhoneJob.answerMs, found)   // T4.1: the answer's stage and arrival
        hits = found; hitsFor = query; awaiting = ""
        if active { build() }
    }

    /// One run of the search for the field and filters as they stand.
    func refresh() {
        guard active else { return }
        let q = engineQuery(includingSender: false)
        // T4.4: only the test engine's ranker reads this vector (MeaningSearch.rank, the encoder's cache); the real core embeds the query itself
        if app.core is FixtureCore { if SearchPhoneJob.modelThere { SearchQueryVector.typed(engineQuery(includingSender: true)) } }   // Q1.3: files looked for per open
        readSuggestions(); readCommands()                                 // the offers above the field (SPEC A142, A153) and the commands the words name
        // the screen's own hold (a test's socket click): the next answer waits unlisted. Q2.1: what is listed stays; Q2.2: before any answer its placeholder at once
        if holdSkeleton, !isIdleInput { if !answered { phase = .searching; placeholderDue = true }; return }
        if isIdleInput {
            results = []; everyResult = []; restOpen = false; candidates = []; notes = []; exactMissed = false; phase = .idle; awaiting = ""
            answered = false; placeholderDue = false; waitingNewer = false   // Q2.1: the next words are a new search
            return
        }
        SearchTypedWatch.searchesRun &+= 1; waitingNewer = true   // K2.1: past the guards, to a build or a search; Q2.1: a newer answer is asked
        if folderId != nil { restOpen = false; build(); return }          // an opened smart folder lists its own rows (the core's list), never its rule as words
        restOpen = false                                                  // every new search closes "All other mail" (SPEC A150)
        guard let words = SearchEngine.coreWords(q) else { awaiting = ""; build(); return }
        if hitCache[words] != nil { build(); return }
        awaiting = words
        do { _ = try app.core.run(command: .search(query: words)) } catch { awaiting = ""; build(); return }
        // the fixture core answers inline: `receive` already built the rows. A real core answers later: the rows shown stay, the phase says why.
        if awaiting == words, !answered { phase = .searching; waitPlaceholder() }   // Q2.1: an answer of this search stays drawn, its phase too
    }

    /// The meaning index grows in the background: the launched words are asked again so meaning hits join, with no skeleton on a re-ask.
    func listenForMeaning() {
        guard !meaningListening else { return }
        meaningListening = true
        MeaningSearch.onUpdate = { Task { @MainActor in SearchPhoneModel.shared.meaningGrew() } }
    }

    func meaningGrew() {
        guard active, !reaskPending else { return }
        reaskPending = true
        Task { @MainActor in
            await Task.yield()
            reaskPending = false
            hitCache = [:]; hitRowsCache = [:]
            guard !isIdleInput, let words = SearchEngine.coreWords(engineQuery(includingSender: false)) else { return }
            awaiting = words
            do { _ = try app.core.run(command: .search(query: words)) } catch { awaiting = "" }
        }
    }

    /// UNIT Q1.2: an answer's build leaves the main thread. What it needs is read here (no store read, no loop over the results); the job reads the hits'
    /// rows, the attachment names and the stage, maps the corpus, runs the loops, and lands in ONE write (`land`). A newer letter or answer drops it.
    func build() {
        guard !holdSkeleton else { return }
        let input = buildInput(), core = app.core
        #if os(iOS)
        if SearchPhoneFirst.build(input, core: core) { return }   // unit SA1 step 2: an answer of words, its first page shown first, the rest after it
        #endif
        SearchPhoneJob.ask("build") { let b = Self.make(input, core: core); return { SearchPhoneJob.landBuild(b) } }
    }

    private func buildInput() -> SearchBuildInput {
        let q = engineQuery(includingSender: false), words = SearchEngine.coreWords(q)
        return SearchBuildInput(gen: SearchPhoneJob.gen, query: q, words: words, hits: words.flatMap { hitCache[$0] }, cachedRows: words.flatMap { hitRowsCache[$0] },
                                corpus: corpus, names: nameCache, folderId: folderId, accountId: filters.accountId, sender: filters.sender, restOpen: restOpen)
    }

    /// The build itself, off the main thread: an opened smart folder lists the core's own list for it (`smart_folder/<id>/threads`, never its rule as words);
    /// plain words take the hits in hand (the conversation's row is its newest mail: `heads`, SPEC A152); filters alone and a quoted figure run the local engine.
    nonisolated static func make(_ i: SearchBuildInput, core: WhooshCore) -> SearchBuilt {
        let t0 = CFAbsoluteTimeGetCurrent()   // T4.1: the job's own time of this build (make_ms)
        var b = SearchBuilt(), names = i.names
        b.gen = i.gen; b.words = i.words
        func nameOf(_ r: InboxRow) -> [String] {   // a message's attachment names, read from the core once and kept for the screen's life
            guard r.attachmentCount > 0 else { return [] }
            if let n = names[r.messageId] { return n }
            let n = core.message(messageId: r.messageId)?.attachmentNames ?? []
            names[r.messageId] = n; b.namesRead += 1
            return n
        }
        var listed: [SearchResult]
        if let id = i.folderId {
            var ids: [String] = []
            if let json = core.state(path: "smart_folder/\(id)/threads"), let data = json.data(using: .utf8), let list = try? JSONDecoder().decode([String].self, from: data) { ids = list }
            let byId = Dictionary(i.corpus.map { ($0.messageId, $0) }, uniquingKeysWith: { a, _ in a })
            var seen = Set<String>()
            b.candidates = ids.compactMap { byId[$0] }.filter { seen.insert($0.threadId).inserted }.map(Self.wrapped)
            listed = b.candidates
        } else {
            var outcome = SearchEngine.Outcome()
            if i.query.isEmpty {
                outcome.results = i.corpus.map(Self.wrapped)                    // an account or a sender alone: the filter is the search
            } else if i.words != nil, let found = i.hits {
                var seen = Set<String>()
                let ids = found.map(\.messageId).filter { seen.insert($0).inserted }
                // T4.3: the rows kept for these words (an earlier answer of the same letter); one core read of the ids they lack, kept with them
                let kept = i.cachedRows ?? [], have = Set(kept.map(\.messageId)), need = ids.filter { !have.contains($0) }
                let rows = kept + (need.isEmpty ? [] : core.rowsForMessages(messageIds: need))
                if i.cachedRows == nil || !need.isEmpty { b.hitRows = rows; b.rowsRead = need.count }
                let heads = Dictionary(i.corpus.map { ($0.threadId, $0) }, uniquingKeysWith: { a, c in a.receivedAtMs >= c.receivedAtMs ? a : c })
                outcome = SearchEngine.fromHits(i.query, hits: found, rows: rows, beforeMs: SearchPhoneJob.monthStartMs, names: nameOf, heads: heads)
                b.hits = found.count
            } else {
                outcome = SearchEngine.run(i.query, over: i.corpus, beforeMs: SearchPhoneJob.monthStartMs, names: nameOf)
            }
            b.exactMissed = outcome.exactMissed
            let byAccount = outcome.results.filter { i.accountId == nil || $0.row.accountId == i.accountId }
            var seen = Set<String>()
            b.candidates = byAccount.filter { seen.insert($0.row.threadId).inserted }
            b.stage = SearchPhoneJob.decoded(core.state(path: "search/last/stage"))
            listed = i.sender.map { s in b.candidates.filter { Self.sender($0.row, contains: s) } } ?? b.candidates
        }
        let p = parts(listed, stage: b.stage, restOpen: i.restOpen)
        b.everyResult = p.every; b.results = p.shown; b.tailPending = p.tailPending; b.names = names
        b.makeMs = Int(((CFAbsoluteTimeGetCurrent() - t0) * 1000).rounded())
        return b
    }

    /// The build's landing on the main thread: every value it made, in one turn.
    func land(_ b: SearchBuilt) {
        if let w = b.words, let r = b.hitRows { hitRowsCache[w] = r }
        nameCache = b.names; exactMissed = b.exactMissed; candidates = b.candidates; stage = b.stage
        tailPending = b.tailPending; everyResult = b.everyResult; results = b.results
        notes = folderId == nil ? notesFor(engineQuery(includingSender: false)) : []
        phase = everyResult.isEmpty ? .none : .results; answered = true; placeholderDue = false; waitingNewer = false   // Q2.1, Q2.2
    }

    /// The lines that change how to read the results: a filter word not understood, an exact figure not found, accounts still loading.
    private func notesFor(_ q: SearchQuery) -> [String] {
        var parts = q.notUnderstood.map { Words.text("“%@” not understood, searched as words", $0) }
        if exactMissed, let p = q.phrase { parts.append(Words.text("no exact match for “%@”, showing close meaning", p)) }
        if let line = SearchMacModel.shared.loadingLine { parts.append(line) }
        return parts
    }

    /// A row with no words behind it (a filter alone): its preview is the passage.
    nonisolated static func wrapped(_ r: InboxRow) -> SearchResult {
        SearchResult(row: r, score: 0, passage: r.preview, highlights: [], marks: [], subjectMarks: [], attachmentName: nil,
                     attachmentMarks: [], matchedIn: "filter")
    }

    /// The Mac's rule for a sender filter: the name or the address contains the value, case and accents ignored.
    nonisolated static func sender(_ r: InboxRow, contains v: String) -> Bool {
        let has = { (hay: String) in hay.range(of: v, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
        return has(r.senderName) || has(r.senderAddress)
    }
}

/// UNIT K2.2 (the lead, 27 Nov; device queue 79, run 4: the search had not run for the typed text when the 5.1 s wait ended, keys_builds 7
/// against 11, keys_owed True): the search learns of typed text WITHOUT a view's update. While the search is active the model watches
/// `AppModel.typed` itself (SearchPhoneKeys.hand's form): one live watch at a time, re-armed at each change, the call on the main queue's next
/// turn (the key's own frame is never held), ended when the search closes. Every writer is covered: the frame's field, the socket's `type`, a
/// pill, a suggestion, the clear. K2.1: the counts served on `rows iphone-search.state` (plain integers, nothing per frame).
@MainActor
enum SearchTypedWatch {
    /// Changes the search took (typedChanged while active) and runs of refresh that went past its guards to a search or a build, since launch.
    static var typedChanges = 0
    static var searchesRun = 0
    nonisolated(unsafe) private static var gen = 0   // read by the watch's change off the main actor too (a counter)

    /// Watches the typed text once; its change calls typedChanged on the next turn and arms again. A newer arm, or `end`, ends an older watch.
    static func arm() {
        gen &+= 1
        let g = gen
        let s = SearchPhoneModel.shared
        guard s.active else { return }
        withObservationTracking { _ = s.app.typed } onChange: {
            DispatchQueue.main.async { MainActor.assumeIsolated { if g == gen, SearchPhoneModel.shared.active { SearchPhoneModel.shared.typedChanged(); arm() } } }
        }
    }

    static func end() { gen &+= 1 }
}
