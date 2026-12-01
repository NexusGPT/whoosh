import Foundation

/// UNIT Q1 (the lead's order of 27 Nov 11:0x; the owner; his phone, typing:
/// eleven main-thread passes of 101 to 205 ms). The search's store reads and its answer's build run in ONE background job, one piece of work at
/// a time; the main thread asks and assigns, and reads no store and no disk for a letter:
/// - Q1.2 an answer's BUILD (the hits' rows, the attachment names, the map over the corpus, the loops over the results, the counts): a newer
///   answer or a newer letter drops an older build before it lands (`gen`); the results are assigned in ONE write (SearchPhoneModel.land).
/// - Q1.3 the OFFERS' two reads (people, domains) in the same job, the newest letters winning; the model's files looked for once per open and when
///   the model's store announces a change (`modelThere`, `modelWord`).
/// - Q1.4 no wait is added: every letter asks at once; only the newest asked piece of each kind waits behind the running one.
/// - Q1.5 the OPEN's reads (the corpus, a page per tab, kept from the last open; the labels, smart folders and their counts, the recents, the
///   idle people) land after the search's first frame.
/// - Q1.6 a test copy's job takes the test-only delay (PhoneRigDelay) and the socket's one wait covers it (PhoneJobIdle's search flag).
/// - Q1.1 the FACTS: stamps at the letter, at each answer's arrival and at its build's end, served on rows iphone-search.state, and ONE ui.log line
///   per query that came to rest (counts, ms and words of state only: never the typed text, never a subject).
@MainActor
enum SearchPhoneJob {
    /// Moves at each letter and each answer: a build asked before it is dropped when it lands.
    private(set) static var gen = 0
    private static var running = false
    /// The newest asked piece of each kind ("build", "offers", "open"), waiting behind the running one.
    private static var waiting: [(kind: String, work: @Sendable () -> (@MainActor () -> Void))] = []
    private static let queue = DispatchQueue(label: "whoosh.search-phone.job", qos: .userInitiated)

    // MARK: the facts (Q1.1)
    private(set) static var letterN = 0
    private static var letterAt: CFAbsoluteTime = 0
    private(set) static var answerMs = -1
    private(set) static var builtMs = -1
    private(set) static var firstResultsMs = -1
    private(set) static var hits = 0
    private(set) static var rowsRead = 0
    private(set) static var namesRead = 0
    private(set) static var firstId = ""
    private(set) static var buildsDropped = 0
    static var placeholderShown = 0   // unit Q2.6: the placeholder lines drawn after their wait, since launch
    private static var loggedLetter = -1
    /// Q1.3: the meaning model's files as last looked for (off the main thread): whole weights found, and its word for the line.
    private(set) static var modelThere = false
    private(set) static var modelWord = "none"
    /// Q1.5: the smart folders' counts the idle list shows, read by the open's job.
    private(set) static var folderCounts: [String: Int] = [:]
    static func keepFolderCounts(_ c: [String: Int]) { folderCounts = c }
    private static var modelWatch: NSObjectProtocol?
    /// Q1.2: the counts the bodies read, made once per write of `everyResult`.
    private(set) static var counts = SearchPhoneCounts()

    static var facts: [String: Any] {
        var f: [String: Any] = ["letter_n": letterN, "answer_ms": answerMs, "built_ms": builtMs, "first_results_ms": firstResultsMs, "hits": hits, "rows_read": rowsRead,
         "names_read": namesRead, "first_id": firstId, "builds_dropped": buildsDropped, "search_job_running": running, "model_files": modelWord,
         "answer_stale": SearchPhoneModel.shared.answerStale, "placeholder_shown": placeholderShown, "list_bottom": SearchPhoneSteady.listBottom(),   // unit Q2.6
         "foot_top": SearchPhoneSteady.footTop()]
        #if os(iOS)
        f.merge(MeaningModelPhone.shared.facts) { a, _ in a }   // unit M1.6: "model_state", "model_got", "model_total", "model_wanted", "model_tries", "model_path"
        #endif
        f.merge(SearchPhoneTimes.facts) { a, _ in a }; return f   // T4.1: answers, words_ms, ranked_ms, make_ms
    }

    static func countsChanged(_ every: [SearchResult]) { counts = SearchPhoneCounts(every) }

    /// A letter (typedChanged): its stamp; any build asked before it is now older.
    static func letter() {
        letterN &+= 1; letterAt = CFAbsoluteTimeGetCurrent(); gen &+= 1
        answerMs = -1; builtMs = -1; firstResultsMs = -1; SearchPhoneTimes.letter()   // T4.1
    }

    /// An answer of the Search stream arrived (receive): its stamp since the letter; a build of an older answer is now older.
    static func answered() {
        if SearchPhoneTimes.landedThisLetter { gen &+= 1 }   // T4.2: the first build of a letter lands; after it a newer answer wins
        answerMs = sinceLetter()
    }

    private static func sinceLetter() -> Int { letterAt > 0 ? Int(((CFAbsoluteTimeGetCurrent() - letterAt) * 1000).rounded()) : -1 }

    /// Asks one piece of work: `work` runs on the job's queue (store reads, loops), its answer runs on the main thread. The newest of a kind replaces
    /// a waiting older one; nothing waits for a pause.
    static func ask(_ kind: String, _ work: @escaping @Sendable () -> (@MainActor () -> Void)) {
        waiting.removeAll { $0.kind == kind }
        waiting.append((kind: kind, work: work))
        next()
    }

    private static func next() {
        guard !running, !waiting.isEmpty else {
            #if os(iOS)
            if !running { PhoneJobIdle.shared.setSearch(busy: false) }
            #endif
            return
        }
        let piece = waiting.removeFirst()
        running = true
        #if os(iOS)
        PhoneJobIdle.shared.setSearch(busy: true)
        #endif
        queue.async {
            #if os(iOS)
            PhoneRigDelay.wait()   // Q1.6: a test copy's --rig-act-delay-ms holds the job's reads back, as it holds the list's job and an act
            #endif
            let land = piece.work()
            DispatchQueue.main.async { MainActor.assumeIsolated { land(); running = false; next() } }
        }
    }

    /// Q1.2: a build's landing, on the main thread: assigned only when no newer letter or answer came since it was asked.
    static func landBuild(_ built: SearchBuilt) {
        guard built.gen == gen else { buildsDropped &+= 1; return }
        let m = SearchPhoneModel.shared
        guard m.active else { return }
        m.land(built)
        builtMs = sinceLetter()
        if firstResultsMs < 0 { firstResultsMs = builtMs }; SearchPhoneTimes.landed(makeMs: built.makeMs)   // T4.1: make_ms
        hits = built.hits; rowsRead = built.rowsRead; namesRead = built.namesRead; firstId = built.results.first?.row.messageId ?? ""
        logAtRest(built.stage)
    }

    /// Q1.1: ONE line per query that came to rest (its final stage, no newer letter): counts, ms, the model's files and the engine's word.
    private static func logAtRest(_ stage: String) {
        guard stage != "words", loggedLetter != letterN, waiting.isEmpty else { return }
        loggedLetter = letterN
        let c = counts
        PhoneActLog.searchRest("ui: search letters=\(letterN) first=\(firstResultsMs) build=\(builtMs) hits=\(hits) matches=\(c.matched) related=\(c.related) model=\(modelWord) stage=\(stage.isEmpty ? "none" : stage)\(SearchPhoneTimes.word(dropped: buildsDropped, rows: rowsRead, names: namesRead))")
    }

    /// Q1.3: the model's files, looked for off the main thread (once per open, and at each announced change of the model's store).
    static func lookForModel() {
        if modelWatch == nil {   // and again at each announced change of the model's store (a download that ends, a Cancel)
            modelWatch = NotificationCenter.default.addObserver(forName: MeaningModelStore.didChange, object: nil, queue: .main) { _ in
                MainActor.assumeIsolated { if SearchPhoneModel.shared.active { lookForModel() } }
            }
        }
        ask("model") {
            let there = MeaningSearch.queryEncoder != nil
            let store = MeaningModelStore.shared
            let part = !there && ModelDisk.bytesOnDisk(store.spec, in: store.directory) > 0
            return { modelThere = there; modelWord = there ? "ready" : part ? "part" : "none" }
        }
    }

    /// Q1.5: the open's reads, after the first frame: the corpus (a page per tab), the labels, the smart folders and their counts, the recents.
    static func openReads(_ m: SearchPhoneModel) {
        let core = m.app.core, tabs = m.app.tabIds
        ask("open") {
            var seen = Set<String>(), corpus: [InboxRow] = []
            for t in tabs {   // SearchMacModel.everyRow's reading (SearchMacSave.swift:119), off the main thread
                for r in core.inbox(query: InboxQuery(tabId: t, accountId: nil, labelId: nil)) where seen.insert(r.messageId).inserted { corpus.append(r) }
            }
            let labels = core.labels().map(\.name)
            let folders = core.smartFolders()
            var folderCounts: [String: Int] = [:]
            for f in folders { if let n = SearchPhoneModel.folderCountRead(core, f.id) { folderCounts[f.id] = n } }
            let recents = core.state(path: "search/recent").flatMap { $0.data(using: .utf8) }.flatMap { try? JSONDecoder().decode([String].self, from: $0) } ?? []
            return { [people = SearchPhoneModel.idlePeople(of: corpus)] in SearchPhoneModel.shared.openLanded(corpus: corpus, labels: labels, folders: folders, folderCounts: folderCounts, recents: recents, people: people) }   // T6.4: sorted here
        }
        lookForModel()
    }

    /// SearchMacModel.decoded's rule (SearchMacModel.swift:266), off the main thread: the engine's stage word.
    nonisolated static func decoded(_ raw: String?) -> String {
        guard let raw else { return "" }
        if let d = raw.data(using: .utf8), let s = try? JSONDecoder().decode(String.self, from: d) { return s }
        return raw.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// SearchMacModel.monthStartMs's rule (SearchMacModel.swift:444), off the main thread.
    nonisolated static func monthStartMs(_ month: Int) -> Int64 {
        var c = Calendar(identifier: .gregorian).dateComponents([.year], from: Date())
        c.month = month + 1; c.day = 1
        return Int64((Calendar(identifier: .gregorian).date(from: c) ?? Date()).timeIntervalSince1970 * 1000)
    }
}

/// Q1.2: the counts the result bodies read, made once per write of the results.
struct SearchPhoneCounts: Sendable {
    var matched = 0, related = 0, rest = 0, upper = 0
    init() {}
    init(_ every: [SearchResult]) {
        for r in every {
            switch r.part { case .match: matched += 1; case .related: related += 1; case .rest: rest += 1 }
        }
        upper = matched + related
    }
}

/// Q1.2: what a build reads on the main thread before it leaves (no store read, no loop over the results).
struct SearchBuildInput: Sendable {
    let gen: Int
    let query: SearchQuery
    let words: String?
    let hits: [SearchHit]?
    let cachedRows: [InboxRow]?
    let corpus: [InboxRow]
    let names: [String: [String]]
    let folderId: String?
    let accountId: String?
    let sender: String?
    let restOpen: Bool
}

/// Q1.2: what a build lands with: assigned in one write.
struct SearchBuilt: Sendable {
    var gen = 0
    var words: String?
    var hitRows: [InboxRow]?
    var names: [String: [String]] = [:]
    var hits = 0, rowsRead = 0, namesRead = 0, makeMs = 0   // T4.1: makeMs, the job's own time of this build
    var exactMissed = false
    var candidates: [SearchResult] = []
    var stage = ""
    var everyResult: [SearchResult] = []
    var results: [SearchResult] = []
    var tailPending = false
}
