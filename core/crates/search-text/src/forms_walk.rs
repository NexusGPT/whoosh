//! The forms of a typed word: the index words it stands for (the word itself, the words that start with it, the words that hold it
//! inside, or its near words), by a walk of the index's word lists. Moved from query.rs as it was (unit SR6 step 1, a pure move: only
//! the module's imports and the `pub(super)` that let query.rs and its other modules read the same items were added).
use super::forms_cache;
use crate::error::Error;
use crate::schema::Fields;
use tantivy::schema::Field;

/// Where a typed word sits in an index word, best first: the word itself, a word that starts with it, a word that holds it inside.
pub(super) const WHOLE: u8 = 0;
pub(super) const START: u8 = 1;
pub(super) const INSIDE: u8 = 2;
/// near-words (unit T1): an index word one letter away from a typed word that has no form; the last tier.
pub(super) const NEAR: u8 = 3;

/// The tier of the stored word `term` for the typed word `word`: None when it does not stand for it. `wide` false: only the word itself.
pub(super) fn token_tier(term: &str, word: &str, wide: bool) -> Option<u8> {
    if term == word {
        Some(WHOLE)
    } else if !wide {
        None
    } else if term.starts_with(word) {
        Some(START)
    } else if term.contains(word) {
        Some(INSIDE)
    } else {
        None
    }
}

/// A bare typed word (already through the analyzer) is wide when it has SUBSTRING_MIN_CHARS letters or more.
pub(super) fn is_wide(word: &str) -> bool {
    word.chars().count() >= crate::limits::SUBSTRING_MIN_CHARS
}

/// One stored word that stands for a typed word, where the index holds it: the segment, the field (its place in
/// `Fields::searchable`), the word's tier, and its entry in that word list.
#[derive(Clone)]
pub(super) struct Located {
    pub(super) seg: usize,
    pub(super) field: usize,
    pub(super) term: String,
    pub(super) tier: u8,
    pub(super) info: tantivy::postings::TermInfo,
}

/// The stored words one typed word stands for, in every segment and field: the word itself and the words that start with it (a
/// walk from the word, at most PREFIX_SCAN_MAX per field and segment), then, not in the recipients, the words that hold it inside
/// (the word lists read whole, at most SUBSTRING_SCAN_MAX words per typed word); at most SUBSTRING_EXPANSIONS_MAX distinct words
/// are kept, the best tier first, then the shortest.
/// near-words (unit T1): `allow_near` on, a typed word of NEAR_MIN_CHARS letters or more that has NO form (none of the three tiers) stands
/// for the index words at distance 1 from it (`near_word`), found by the same walk over the word lists (no second pass), at most
/// NEAR_EXPANSIONS_MAX of them, the words held by the most mails first, in the last tier NEAR.
/// unit SA1 (ruling 5): the forms of a word are kept per index generation (forms_cache.rs, bound SEARCH_FORMS_CACHE_MAX); the word
/// lists are walked only for a word not kept.
pub(super) fn forms_of(searcher: &tantivy::Searcher, fields: &Fields, word: &str, allow_near: bool) -> Result<Vec<Located>, Error> {
    Ok(forms_many(searcher, fields, &[word.to_string()], allow_near)?.pop().unwrap_or_default())
}

/// The kept forms of the process (forms_cache.rs), one map for `forms_of` and `forms_many`.
static FORMS: std::sync::OnceLock<std::sync::Mutex<forms_cache::FormsCache<Located>>> = std::sync::OnceLock::new();

/// SR6 step 3: the forms of several typed words, in the order given: each word's kept forms when the map holds them for this index
/// generation, the others by ONE walk for all of them (`walk_forms_many`), each then kept under its own key as `forms_of` keeps it.
/// Per word, the list `forms_of` gives.
pub(super) fn forms_many(searcher: &tantivy::Searcher, fields: &Fields, words: &[String], allow_near: bool) -> Result<Vec<Vec<Located>>, Error> {
    let map = forms_cache::shared(&FORMS);
    let keys: Vec<_> = words.iter().map(|w| forms_cache::key_of(searcher, w, allow_near)).collect();
    let mut out: Vec<Option<Vec<Located>>> = {
        let mut kept = map.lock().unwrap_or_else(|e| e.into_inner());
        keys.iter().map(|k| kept.get(k)).collect()
    };
    let missing: Vec<usize> = (0..words.len()).filter(|i| out[*i].is_none()).collect();
    if !missing.is_empty() {
        let asked: Vec<&str> = missing.iter().map(|i| words[*i].as_str()).collect();
        let walked = walk_forms_many(searcher, fields, &asked, allow_near)?;
        let mut kept = map.lock().unwrap_or_else(|e| e.into_inner());
        for (i, forms) in missing.into_iter().zip(walked) {
            kept.put(keys[i].clone(), forms.clone());
            out[i] = Some(forms);
        }
    }
    Ok(out.into_iter().map(Option::unwrap_or_default).collect())
}

/// The walk of `forms_of` before unit SR6: first the word and the words that start with it in every segment and field, then the words
/// that hold it inside; the near test (SA1 ruling 5 a) runs only while no form is found, so a word with a form never pays it.
/// SR6: no longer called by the search (forms_of runs `walk_forms_many`); kept unchanged as the reference the equality tests and the
/// measures compare with.
#[cfg_attr(not(test), allow(dead_code))]
pub(super) fn walk_forms(searcher: &tantivy::Searcher, fields: &Fields, word: &str, allow_near: bool) -> Result<Vec<Located>, Error> {
    use crate::limits::{PREFIX_SCAN_MAX, SUBSTRING_EXPANSIONS_MAX, SUBSTRING_SCAN_MAX};
    let wide = is_wide(word);
    let w = word.as_bytes();
    let near_on = allow_near && word.chars().count() >= crate::limits::NEAR_MIN_CHARS;
    let typed: Vec<char> = word.chars().collect();
    let mut near: Vec<Located> = Vec::new();
    let searchable: Vec<Field> = fields.searchable();
    let mut located: Vec<Located> = Vec::new();
    let mut scanned = 0usize;
    for (s, seg) in searcher.segment_readers().iter().enumerate() {
        for (f, field) in searchable.iter().enumerate() {
            let inverted = seg.inverted_index(*field)?;
            let dict = inverted.terms();
            if !wide {
                if let Some(info) = dict.get(w)? {
                    located.push(Located { seg: s, field: f, term: word.to_string(), tier: WHOLE, info });
                }
                continue;
            }
            let mut starts = dict.range().ge(w).into_stream()?;
            let mut read = 0usize;
            while read < PREFIX_SCAN_MAX && starts.advance() {
                read += 1;
                let key = starts.key();
                if !key.starts_with(w) {
                    break;
                }
                if let Ok(k) = std::str::from_utf8(key) {
                    located.push(Located { seg: s, field: f, term: k.to_string(), tier: if k == word { WHOLE } else { START }, info: starts.value().clone() });
                }
            }
        }
    }
    if !wide {
        return Ok(located);
    }
    for (s, seg) in searcher.segment_readers().iter().enumerate() {
        for (f, field) in searchable.iter().enumerate() {
            if *field == fields.to {
                continue;
            }
            let inverted = seg.inverted_index(*field)?;
            let dict = inverted.terms();
            let mut all = dict.stream()?;
            while scanned < SUBSTRING_SCAN_MAX && all.advance() {
                scanned += 1;
                let key = all.key();
                // near-words: a word one letter away, read in this same walk (a byte length test first: a letter is at most 4 bytes);
                // SA1: only while the word has no form (a form found ends the near test: its near words would be thrown away)
                if near_on && located.is_empty() && key.len() + 4 >= w.len() && key.len() <= w.len() + 4 {
                    if let Ok(k) = std::str::from_utf8(key) {
                        if near_word(&typed, k) {
                            near.push(Located { seg: s, field: f, term: k.to_string(), tier: NEAR, info: all.value().clone() });
                        }
                    }
                }
                if key.len() <= w.len() || key.starts_with(w) || !key.windows(w.len()).any(|x| x == w) {
                    continue;
                }
                if let Ok(k) = std::str::from_utf8(key) {
                    located.push(Located { seg: s, field: f, term: k.to_string(), tier: INSIDE, info: all.value().clone() });
                }
            }
        }
    }
    // near-words (T1.2): only a typed word with no form at all takes near words; the words held by the most mails are kept first
    if located.is_empty() && !near.is_empty() {
        let mut held: std::collections::HashMap<&str, u64> = std::collections::HashMap::new();
        for l in &near {
            *held.entry(l.term.as_str()).or_default() += u64::from(l.info.doc_freq);
        }
        let mut words: Vec<(&str, u64)> = held.into_iter().collect();
        words.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(b.0)));
        let kept: std::collections::HashSet<String> = words.into_iter().take(crate::limits::NEAR_EXPANSIONS_MAX).map(|(t, _)| t.to_string()).collect();
        near.retain(|l| kept.contains(&l.term));
        return Ok(near);
    }
    let kept: std::collections::HashSet<String> = {
        let mut words: Vec<(u8, &str)> = located.iter().map(|l| (l.tier, l.term.as_str())).collect();
        words.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.len().cmp(&b.1.len())).then(a.1.cmp(b.1)));
        words.dedup();
        words.into_iter().take(SUBSTRING_EXPANSIONS_MAX).map(|(_, t)| t.to_string()).collect()
    };
    located.retain(|l| kept.contains(&l.term));
    Ok(located)
}

/// near-words (unit T1): `stored` is one letter away from `typed`: one letter changed, one missing, one added, or two neighbouring
/// letters swapped (the restricted Damerau distance 1). The length test comes first: a difference of more than one is never near.
/// SA1 (ruling 5 a): no allocation per key: the stored word's chars are read in place.
pub(super) fn near_word(typed: &[char], stored: &str) -> bool {
    let (la, lb) = (typed.len(), stored.chars().count());
    if la.abs_diff(lb) > 1 {
        return false;
    }
    if la == lb {
        // one letter changed, or two neighbours swapped; the same word is not near
        let (mut diffs, mut first): (usize, Option<(usize, char)>) = (0, None);
        let mut swapped = false;
        for (i, (x, y)) in typed.iter().zip(stored.chars()).enumerate() {
            if *x == y {
                continue;
            }
            diffs += 1;
            match (diffs, first) {
                (1, _) => first = Some((i, y)),
                (2, Some((j, by))) => swapped = i == j + 1 && typed[j] == y && *x == by,
                _ => return false,
            }
        }
        return diffs == 1 || (diffs == 2 && swapped);
    }
    if la < lb { one_dropped(typed.iter().copied(), stored.chars()) } else { one_dropped(stored.chars(), typed.iter().copied()) }
}

/// `short` is `long` with one char taken out (`long` one char longer).
pub(super) fn one_dropped(short: impl Iterator<Item = char>, long: impl Iterator<Item = char>) -> bool {
    let mut short = short.peekable();
    let mut skipped = false;
    for c in long {
        if short.peek() == Some(&c) {
            short.next();
        } else if skipped {
            return false;
        } else {
            skipped = true;
        }
    }
    short.peek().is_none()
}

// ---- unit SR6 step 2: the forms in two stages, the second for several typed words by ONE stream. `walk_forms_many` joins them into
// the lists `walk_forms` gives, element by element: the same index words, tiers and entries in the same order.

/// SR6, the first stage: the word itself and the words that start with it, in every segment and field (a lookup for a word under
/// SUBSTRING_MIN_CHARS letters, else a range from the word, at most PREFIX_SCAN_MAX per field and segment); no full stream, never a
/// near word. The first loop of `walk_forms`, as it is.
pub(super) fn forms_fast(searcher: &tantivy::Searcher, fields: &Fields, word: &str) -> Result<Vec<Located>, Error> {
    use crate::limits::PREFIX_SCAN_MAX;
    let wide = is_wide(word);
    let w = word.as_bytes();
    let searchable: Vec<Field> = fields.searchable();
    let mut located: Vec<Located> = Vec::new();
    for (s, seg) in searcher.segment_readers().iter().enumerate() {
        for (f, field) in searchable.iter().enumerate() {
            let inverted = seg.inverted_index(*field)?;
            let dict = inverted.terms();
            if !wide {
                if let Some(info) = dict.get(w)? {
                    located.push(Located { seg: s, field: f, term: word.to_string(), tier: WHOLE, info });
                }
                continue;
            }
            let mut starts = dict.range().ge(w).into_stream()?;
            let mut read = 0usize;
            while read < PREFIX_SCAN_MAX && starts.advance() {
                read += 1;
                let key = starts.key();
                if !key.starts_with(w) {
                    break;
                }
                if let Ok(k) = std::str::from_utf8(key) {
                    located.push(Located { seg: s, field: f, term: k.to_string(), tier: if k == word { WHOLE } else { START }, info: starts.value().clone() });
                }
            }
        }
    }
    Ok(located)
}

/// SR6, the second stage, for several typed words by ONE stream over the word lists of every segment and field but the recipients,
/// one counter up to SUBSTRING_SCAN_MAX (each word's walk in `walk_forms` reads the same keys in the same order: its counter counts
/// every key read, whatever the word). `words`: each typed word and its first stage's forms. Per word, in the order given: the words
/// that hold it inside, in walk order; or, for a wide word with no form at all (none in the first stage, none inside), its near words
/// (NEAR_EXPANSIONS_MAX, the words held by the most mails first, tier NEAR); empty for a word under SUBSTRING_MIN_CHARS letters. The
/// near test runs per word only while that word has no form, before the key's inside test, as in `walk_forms`.
/// SR6b ruling 1: a word whose first stage is full (`fast_is_full`) takes no second stage: empty (its list cannot change).
/// SR6b ruling 2: `go_on` is asked before each segment and field; when it answers no, the walk ends and None is returned.
pub(super) fn forms_slow_many(searcher: &tantivy::Searcher, fields: &Fields, words: &[(&str, &[Located])], allow_near: bool, go_on: &dyn Fn() -> bool) -> Result<Option<Vec<Vec<Located>>>, Error> {
    use crate::limits::SUBSTRING_SCAN_MAX;
    struct Ask<'a> {
        w: &'a [u8],
        typed: Vec<char>,
        wide: bool,
        near_on: bool,
        has_fast: bool,
        inside: Vec<Located>,
        near: Vec<Located>,
    }
    let mut asks: Vec<Ask> = words
        .iter()
        .map(|(word, fast)| Ask {
            w: word.as_bytes(),
            typed: word.chars().collect(),
            wide: is_wide(word) && !fast_is_full(fast),
            near_on: allow_near && word.chars().count() >= crate::limits::NEAR_MIN_CHARS,
            has_fast: !fast.is_empty(),
            inside: Vec::new(),
            near: Vec::new(),
        })
        .collect();
    if asks.iter().any(|a| a.wide) {
        let searchable: Vec<Field> = fields.searchable();
        let mut scanned = 0usize;
        for (s, seg) in searcher.segment_readers().iter().enumerate() {
            for (f, field) in searchable.iter().enumerate() {
                if *field == fields.to {
                    continue;
                }
                if !go_on() {
                    return Ok(None);
                }
                let inverted = seg.inverted_index(*field)?;
                let dict = inverted.terms();
                let mut all = dict.stream()?;
                while scanned < SUBSTRING_SCAN_MAX && all.advance() {
                    scanned += 1;
                    let key = all.key();
                    for a in asks.iter_mut().filter(|a| a.wide) {
                        let w = a.w;
                        if a.near_on && !a.has_fast && a.inside.is_empty() && key.len() + 4 >= w.len() && key.len() <= w.len() + 4 {
                            if let Ok(k) = std::str::from_utf8(key) {
                                if near_word(&a.typed, k) {
                                    a.near.push(Located { seg: s, field: f, term: k.to_string(), tier: NEAR, info: all.value().clone() });
                                }
                            }
                        }
                        if key.len() <= w.len() || key.starts_with(w) || !key.windows(w.len()).any(|x| x == w) {
                            continue;
                        }
                        if let Ok(k) = std::str::from_utf8(key) {
                            a.inside.push(Located { seg: s, field: f, term: k.to_string(), tier: INSIDE, info: all.value().clone() });
                        }
                    }
                }
            }
        }
    }
    Ok(Some(asks.into_iter().map(|a| if a.has_fast || !a.inside.is_empty() || a.near.is_empty() { a.inside } else { near_kept(a.near) }).collect()))
}

/// near-words (T1.2): only a typed word with no form at all takes near words; the words held by the most mails are kept first, at
/// most NEAR_EXPANSIONS_MAX, in walk order (walk_forms' near rule, as it is).
fn near_kept(mut near: Vec<Located>) -> Vec<Located> {
    let mut held: std::collections::HashMap<&str, u64> = std::collections::HashMap::new();
    for l in &near {
        *held.entry(l.term.as_str()).or_default() += u64::from(l.info.doc_freq);
    }
    let mut words: Vec<(&str, u64)> = held.into_iter().collect();
    words.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(b.0)));
    let kept: std::collections::HashSet<String> = words.into_iter().take(crate::limits::NEAR_EXPANSIONS_MAX).map(|(t, _)| t.to_string()).collect();
    near.retain(|l| kept.contains(&l.term));
    near
}

/// SR6b ruling 1: a first stage holding SUBSTRING_EXPANSIONS_MAX distinct words or more. The cut (forms_join) keeps that many words,
/// whole and start before inside, so no inside form of such a word survives it, and the word takes no near word (it has a form): its
/// second stage cannot change its list.
pub(super) fn fast_is_full(fast: &[Located]) -> bool {
    let distinct: std::collections::HashSet<&str> = fast.iter().map(|l| l.term.as_str()).collect();
    distinct.len() >= crate::limits::SUBSTRING_EXPANSIONS_MAX
}

/// SR6: one word's list as `walk_forms` gives it, from its two stages: a word under SUBSTRING_MIN_CHARS letters, its first stage
/// alone; a word with no form and near words, the near words; else the first stage then the inside words, cut to
/// SUBSTRING_EXPANSIONS_MAX distinct words (the best tier first, then the shortest, then by letters), in walk order.
pub(super) fn forms_join(word: &str, fast: Vec<Located>, slow: Vec<Located>) -> Vec<Located> {
    if !is_wide(word) {
        return fast;
    }
    if fast.is_empty() && slow.first().is_some_and(|l| l.tier == NEAR) {
        return slow;
    }
    let mut located = fast;
    located.extend(slow);
    let kept: std::collections::HashSet<String> = {
        let mut words: Vec<(u8, &str)> = located.iter().map(|l| (l.tier, l.term.as_str())).collect();
        words.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.len().cmp(&b.1.len())).then(a.1.cmp(b.1)));
        words.dedup();
        words.into_iter().take(crate::limits::SUBSTRING_EXPANSIONS_MAX).map(|(_, t)| t.to_string()).collect()
    };
    located.retain(|l| kept.contains(&l.term));
    located
}

/// SR6: the forms of several typed words, not kept: each word's first stage, then ONE second stage for all, joined per word. Per
/// word, the list `walk_forms` gives.
pub(super) fn walk_forms_many(searcher: &tantivy::Searcher, fields: &Fields, words: &[&str], allow_near: bool) -> Result<Vec<Vec<Located>>, Error> {
    let mut fast: Vec<Vec<Located>> = Vec::with_capacity(words.len());
    for w in words {
        fast.push(forms_fast(searcher, fields, w)?);
    }
    let asks: Vec<(&str, &[Located])> = words.iter().zip(&fast).map(|(w, f)| (*w, f.as_slice())).collect();
    // never stopped here (go_on always yes), so None does not come; an empty second stage stands in for it
    let slow = forms_slow_many(searcher, fields, &asks, allow_near, &|| true)?.unwrap_or_else(|| vec![Vec::new(); words.len()]);
    drop(asks);
    Ok(words.iter().zip(fast).zip(slow).map(|((w, f), s)| forms_join(w, f, s)).collect())
}

// ---- unit SR6b ruling 3 (b): the second stage with its forms kept per SEGMENT. Each segment's word lists are read WHOLE once (the
// limit SUBSTRING_SCAN_MAX is only a guard per segment and field, counted when hit), then kept under (segment id, word, near) in the
// per-segment map (forms_cache.rs SegKey): a commit walks only the new segment, a merge walks the merged segment once. This changes
// which inside forms a large index gives (today one counter stops the walk across segments); the first stage and today's forms_of /
// forms_many path keep today's lists until the ranking switches to the two stages.

/// What one per-segment second stage did: segments read, segments served from the kept forms, and how many times the guard
/// (SUBSTRING_SCAN_MAX words in one segment and field) ended a read.
#[cfg_attr(not(test), allow(dead_code))] // SR6b: used by the tests until the ranking switches to the two stages
#[derive(Default, Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct SlowWalk {
    pub(super) walked: usize,
    pub(super) kept: usize,
    pub(super) guard_hits: usize,
}

/// The per-segment kept forms of the process: one segment's inside forms and near candidates of one word, before any cut.
#[cfg_attr(not(test), allow(dead_code))] // SR6b: used by the tests until the ranking switches to the two stages
static SEGMENT_FORMS: std::sync::OnceLock<std::sync::Mutex<forms_cache::FormsCache<Located, forms_cache::SegKey>>> = std::sync::OnceLock::new();

/// SR6b: the second stage of several typed words with per-segment kept forms. `words`: each typed word and its first stage's forms.
/// Per word, in the order given: its inside forms over every segment in segment order (each segment's lists read whole, in walk
/// order within it); or, for a wide word with no form at all, its near words (`near_kept` over every segment's candidates); empty for
/// a word under SUBSTRING_MIN_CHARS letters or a full first stage (ruling 1). A segment is read only when one of the asked words has
/// no kept entry for it, and then for those words only, in ONE stream per field. `go_on` is asked before each segment and field read;
/// when it answers no, None is returned and nothing read by this call is kept (ruling 2).
#[cfg_attr(not(test), allow(dead_code))] // SR6b: used by the tests until the ranking switches to the two stages
pub(super) fn forms_slow_kept(searcher: &tantivy::Searcher, fields: &Fields, words: &[(&str, &[Located])], allow_near: bool, go_on: &dyn Fn() -> bool) -> Result<Option<(Vec<Vec<Located>>, SlowWalk)>, Error> {
    use crate::limits::SUBSTRING_SCAN_MAX;
    let map = forms_cache::shared(&SEGMENT_FORMS);
    let segments = searcher.segment_readers();
    let asked: Vec<usize> = (0..words.len()).filter(|i| is_wide(words[*i].0) && !fast_is_full(words[*i].1)).collect();
    // per asked word, per segment: its raw list (inside forms and near candidates, in walk order), None while not kept
    let mut raw: Vec<Vec<Option<Vec<Located>>>> = {
        let mut kept = map.lock().unwrap_or_else(|e| e.into_inner());
        asked.iter().map(|i| segments.iter().map(|seg| kept.get(&forms_cache::seg_key_of(seg.segment_id(), words[*i].0, allow_near))).collect()).collect()
    };
    let mut walk = SlowWalk::default();
    let mut puts: Vec<(forms_cache::SegKey, Vec<Located>)> = Vec::new();
    let searchable: Vec<Field> = fields.searchable();
    for (s, seg) in segments.iter().enumerate() {
        let missing: Vec<usize> = (0..asked.len()).filter(|a| raw[*a][s].is_none()).collect();
        if missing.is_empty() {
            walk.kept += usize::from(!asked.is_empty());
            continue;
        }
        walk.walked += 1;
        let probes: Vec<(&[u8], Vec<char>, bool)> = missing
            .iter()
            .map(|a| {
                let w = words[asked[*a]].0;
                (w.as_bytes(), w.chars().collect(), allow_near && w.chars().count() >= crate::limits::NEAR_MIN_CHARS)
            })
            .collect();
        let mut lists: Vec<Vec<Located>> = vec![Vec::new(); missing.len()];
        for (f, field) in searchable.iter().enumerate() {
            if *field == fields.to {
                continue;
            }
            if !go_on() {
                return Ok(None);
            }
            let inverted = seg.inverted_index(*field)?;
            let dict = inverted.terms();
            let mut all = dict.stream()?;
            let mut read = 0usize;
            while all.advance() {
                if read == SUBSTRING_SCAN_MAX {
                    walk.guard_hits += 1;
                    break;
                }
                read += 1;
                let key = all.key();
                for (m, (w, typed, near_on)) in probes.iter().enumerate() {
                    if *near_on && key.len() + 4 >= w.len() && key.len() <= w.len() + 4 {
                        if let Ok(k) = std::str::from_utf8(key) {
                            if near_word(typed, k) {
                                lists[m].push(Located { seg: s, field: f, term: k.to_string(), tier: NEAR, info: all.value().clone() });
                            }
                        }
                    }
                    if key.len() <= w.len() || key.starts_with(w) || !key.windows(w.len()).any(|x| x == *w) {
                        continue;
                    }
                    if let Ok(k) = std::str::from_utf8(key) {
                        lists[m].push(Located { seg: s, field: f, term: k.to_string(), tier: INSIDE, info: all.value().clone() });
                    }
                }
            }
        }
        for (m, a) in missing.iter().enumerate() {
            let list = std::mem::take(&mut lists[m]);
            puts.push((forms_cache::seg_key_of(seg.segment_id(), words[asked[*a]].0, allow_near), list.clone()));
            raw[*a][s] = Some(list);
        }
    }
    // the whole walk went on: what it read is kept
    {
        let mut kept = map.lock().unwrap_or_else(|e| e.into_inner());
        for (key, list) in puts {
            kept.put(key, list);
        }
    }
    let mut out: Vec<Vec<Located>> = vec![Vec::new(); words.len()];
    for (a, i) in asked.iter().enumerate() {
        let (mut inside, mut near): (Vec<Located>, Vec<Located>) = (Vec::new(), Vec::new());
        for (s, list) in raw[a].iter().enumerate() {
            for l in list.iter().flatten() {
                // a kept entry's segment place is this searcher's, whatever it was when the entry was read
                let l = Located { seg: s, ..l.clone() };
                if l.tier == NEAR { near.push(l) } else { inside.push(l) }
            }
        }
        out[*i] = if !words[*i].1.is_empty() || !inside.is_empty() || near.is_empty() { inside } else { near_kept(near) };
    }
    Ok(Some((out, walk)))
}

/// SR6b: the forms of several typed words by the two stages with the per-segment kept forms: each word's first stage, ONE
/// per-segment second stage for all, joined per word (forms_join: the near rule, then the cut to SUBSTRING_EXPANSIONS_MAX). None:
/// `go_on` said no. With the walk's limit not reached, each list equals `walk_forms`' list; with it reached, more inside forms can come.
#[cfg_attr(not(test), allow(dead_code))] // SR6b: used by the tests until the ranking switches to the two stages
#[allow(clippy::type_complexity)]
pub(super) fn forms_two_stage(searcher: &tantivy::Searcher, fields: &Fields, words: &[&str], allow_near: bool, go_on: &dyn Fn() -> bool) -> Result<Option<(Vec<Vec<Located>>, SlowWalk)>, Error> {
    let mut fast: Vec<Vec<Located>> = Vec::with_capacity(words.len());
    for w in words {
        fast.push(forms_fast(searcher, fields, w)?);
    }
    let asks: Vec<(&str, &[Located])> = words.iter().zip(&fast).map(|(w, f)| (*w, f.as_slice())).collect();
    let Some((slow, walk)) = forms_slow_kept(searcher, fields, &asks, allow_near, go_on)? else { return Ok(None) };
    drop(asks);
    Ok(Some((words.iter().zip(fast).zip(slow).map(|((w, f), s)| forms_join(w, f, s)).collect(), walk)))
}

#[cfg(test)]
#[path = "forms_walk_tests.rs"]
mod forms_walk_tests;
