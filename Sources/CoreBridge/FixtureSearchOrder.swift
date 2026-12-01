#if os(iOS)
import Foundation

/// UNIT T3.1 (the lead's order of 27 Nov 2026, 22:4x; the owner). Unit T2 changed the REAL engine's order
/// (core/crates/search-text/src/query.rs: `score_for`, `together`, `together_in`, `near_in`); the hidden devices run this test engine, so its
/// order follows the real one for two typed words or more, read from that code, and the same carrier: the score.
/// - (a) TOGETHER: the typed words side by side in the typed order, in the subject (4), else in the text (3);
/// - (b) NEAR: all of them in the typed order, the last within SEARCH_NEAR_WINDOW words of the first, in the subject (2), else in the text (1);
///   in (a) and (b) a word counts by itself or by a word it starts (only a word of SUBSTRING_MIN_CHARS letters starts one, as `is_wide`);
/// - (c) A149: the weakest typed word's best place, 6 - (tier x 2 + place) (the word itself 0, a word it starts 1, a word holding it 2; the
///   subject or the sender 0, the text 1);
/// - (d) the typed words held in the subject or the sender, over n + 1;
/// then newest (the test engine's own sort). Score: 10 x group + A149 + (d). One typed word: nil, the test engine's own score.
/// The phone only: the Mac runs FixtureSearch.swift with its own scores (subject 3, text 2, sender 1), unchanged.
enum FixtureSearchOrder {
    /// The real engine's score for the typed words `ws` (two or more) of one mail; nil for fewer than two. `sender`: its name and address;
    /// `text`: its body, its files' names and the text read out of its files; `body`: the text whose word places (b) reads.
    static func score(_ ws: [String], subject: String, sender: [String], text: [String], body: String) -> Double? {
        guard ws.count >= 2 else { return nil }
        let n = ws.count
        var group = 0
        for (field, inRow, inReach) in [(subject, 4, 2), (body, 3, 1)] {
            let lists = ws.map { places(field, $0) }
            if lists.contains(where: \.isEmpty) { continue }
            let g = togetherIn(lists) ? inRow : nearIn(lists, window: WhooshConstants.SEARCH_NEAR_WINDOW) ? inReach : 0
            group = max(group, g)
        }
        var weakest = 0
        for w in ws {
            var best = Int.max
            for s in [subject] + sender { if let k = tier(s, w) { best = min(best, k * 2) } }
            for s in text { if let k = tier(s, w) { best = min(best, k * 2 + 1) } }
            weakest = max(weakest, best == Int.max ? 5 : best)   // a word held only where these fields do not read (an indexed file): the least
        }
        let heads = ws.filter { w in ([subject] + sender).contains { FixtureSearchBook.holds($0, w) } }.count
        return Double(group) * 10 + Double(6 - weakest) + Double(min(heads, n)) / Double(n + 1)
    }

    /// The words of a text, lowercased, as the test engine splits them (`FixtureSearchBook.terms`' rule).
    static func words(_ text: String) -> [String] {
        text.lowercased().split(whereSeparator: { !$0.isLetter && !$0.isNumber }).map(String.init)
    }

    /// Where the typed word `word` sits in `text`'s best word: 0 the word itself, 1 a word it starts, 2 a word holding it; nil when none
    /// (a word under SUBSTRING_MIN_CHARS letters: only itself, as `token_tier` with `wide` false).
    static func tier(_ text: String, _ word: String) -> Int? {
        let wide = word.count >= WhooshConstants.SUBSTRING_MIN_CHARS
        var best: Int?
        for w in words(text) {
            let k: Int? = w == word ? 0 : !wide ? nil : w.hasPrefix(word) ? 1 : w.contains(word) ? 2 : nil
            if let k, k < (best ?? Int.max) { best = k }
        }
        return best
    }

    /// The places in `text` of the typed word `word`: the word itself, or a word it starts (wide words only).
    static func places(_ text: String, _ word: String) -> [Int] {
        let wide = word.count >= WhooshConstants.SUBSTRING_MIN_CHARS
        var out: [Int] = []
        for (i, w) in words(text).enumerated() {
            if w == word || (wide && w.hasPrefix(word)) { out.append(i) }
        }
        return out
    }

    /// (a) `together_in`: a place p of the first word with p + i a place of the word i for every i.
    static func togetherIn(_ lists: [[Int]]) -> Bool {
        lists[0].contains { p in lists.indices.dropFirst().allSatisfy { i in lists[i].contains(p + i) } }
    }

    /// (b) `near_in`: from each place of the first word, the nearest later place of each next word; the last within `window` of the first.
    static func nearIn(_ lists: [[Int]], window: Int) -> Bool {
        lists[0].contains { p in
            var at = p
            for l in lists.dropFirst() {
                guard let q = l.first(where: { $0 > at }) else { return false }
                at = q
            }
            let q = at
            return q - p <= window
        }
    }
}

extension FixtureCore {
    /// Unit T3.2: a word hit of an answer (no meaning-only or related mail), the hold's own `exact` rule: what the first page holds.
    static func wordHit(_ h: SearchHit) -> Bool {
        switch h.matchedIn { case .meaningOnly, .related: return false; default: return true }
    }
}
#endif
