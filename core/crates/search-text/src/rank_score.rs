//! unit SR7b (the lead's grant of 30 Nov; his choice C3 of SR5, his rulings of SR7a): the owner's search ordered by BM25F, in two
//! stages. Read by `query::run_ranked_paged`; the order's proof is tests/owner_order.rs (rules a to h) and the rewritten pins.
//!
//! The score of a mail (C3, the constants in docs/CONSTANTS.md, limits.rs):
//! - BM25F (Robertson and Zaragoza 2009): per typed word, the four fields' counts (sender, subject, body, attachments; weights
//!   SEARCH_WEIGHTS) normalised by the field's length (field norms, SEARCH_BM25_B) are added FIRST, saturated once (SEARCH_BM25_K1),
//!   times the word's idf; the words' parts summed. The word itself counts 1, a word that starts with it (or a near word)
//!   SEARCH_START_WEIGHT, a word that holds it inside SEARCH_INSIDE_WEIGHT (0: it admits the mail and adds nothing).
//! - plus the proximity term (Buettcher, Clarke and Lushman 2006) for the best SEARCH_POSITIONS_TOP mails by the rest of the score, and
//!   (SR7e) the typed order's term for the same mails: SEARCH_ORDER_TOGETHER_BONUS when the content words stand side by side in the
//!   typed order, SEARCH_ORDER_NEAR_BONUS when within SEARCH_NEAR_WINDOW words in the typed order (subject or text);
//! - plus freshness, SEARCH_FRESH_WEIGHT x SEARCH_FRESH_DAYS / (SEARCH_FRESH_DAYS + age in days), the age from the date field
//!   (schema.rs RECEIVED) counted from the newest mail of the index (no date: no freshness term);
//! - one typed word (ruling 1): the form first: SEARCH_SCORE_FORM_STEP x (3 whole, 2 start, 1 inside, 0 near) + the score;
//! - the person rule: when every typed word stands whole in the sender field of a matched mail, each such mail scores
//!   SEARCH_SCORE_PERSON_BASE + its date as a fraction (received ms / 10^13): first, newest first. The score says the place (ruling 4).
//! The small words typed beside a content word that are small by their length alone ("06", not "from": SR7g, ruling 8) score like a
//! phrase's words (each whole; SR7f), never decide the match nor take a mark.
//! The match: every content word (small_words.rs) held by a form, or all but one when three or more are typed; with two content
//! words or more a mail holding two of them only inside longer words is no match (SA1); a quoted phrase is exact (as before).
//!
//! The two stages: (1) the words' fast forms (forms_walk.rs `forms_fast`: the word and its starts), their counts read once, the pool
//! in one pass, the score, the positions of the best SEARCH_POSITIONS_TOP only, the first page handed with its evidence; (2) the slow
//! forms (SR6b `forms_slow_kept`: kept per segment, the engine's test as go-on; inside forms and near words, joined by `forms_join`)
//! join, the whole list is ranked again and returned. Stage 2 does not start, and stops reading evidence, when `with_live`'s test says a newer search has started (the
//! engine passes its generation check, search_cmd.rs `rank`). The stage times of the last search: `last_stages`.
use super::*;
use crate::limits::{
    SEARCH_BM25_B, SEARCH_BM25_K1, SEARCH_FRESH_DAYS, SEARCH_FRESH_WEIGHT, SEARCH_INSIDE_WEIGHT, SEARCH_POSITIONS_TOP, SEARCH_SCORE_FORM_STEP,
    SEARCH_ORDER_NEAR_BONUS, SEARCH_ORDER_TOGETHER_BONUS, SEARCH_SCORE_PERSON_BASE, SEARCH_START_WEIGHT, SEARCH_WEIGHTS,
};
use std::collections::{HashMap, HashSet};
use std::time::Instant;
use tantivy::postings::Postings;
use tantivy::schema::IndexRecordOption;
use tantivy::{DocSet, TERMINATED};

type Doc = (u32, u32);
const DAY_MS: f64 = 86_400_000.0;
/// No form of the word in the mail.
const NONE: u8 = 4;
/// The four scored fields' places, the order of SEARCH_WEIGHTS: sender, subject, body, attachments.
const SENDER: usize = 0;
const BODY: usize = 2;
/// How many evidences are read between two looks at `with_live`'s test in stage 2.
const LIVE_EVERY: usize = 64;

// ---------------------------------------------------------------- the stage times and the engine's test

/// The stage times of one search, in ms, and its counts (numbers only: the engine's state path `search/last/stages`).
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Stages {
    /// stage 1: the fast forms of the typed words, and the phrases' mails
    pub forms_ms: f64,
    /// stage 1: the counts read (postings with frequencies) and the pool
    pub match_ms: f64,
    /// stage 1: the positions of the best SEARCH_POSITIONS_TOP and the proximity term
    pub places_ms: f64,
    /// stage 1: the score and the sort
    pub order_ms: f64,
    /// stage 1: the evidence of the first page (0 when no page is handed)
    pub page_ms: f64,
    /// stage 2, whole: the slow forms, the join, the order again, the evidence of the list
    pub rest_ms: f64,
    /// stage 2: the slow forms alone (forms_slow_kept: per-segment kept forms)
    pub slow_forms_ms: f64,
    /// stage 2: the segments the slow forms read, the segments served from the kept forms, the guard's stops (forms_walk.rs SlowWalk)
    pub slow_walked: usize,
    pub slow_kept: usize,
    pub slow_guard_hits: usize,
    /// the mails matched (the pool of the last stage run)
    pub matches: usize,
    /// the index's segments
    pub segments: usize,
    /// stage 2 stopped (or did not start) because a newer search started
    pub stopped: bool,
}

static LAST: std::sync::Mutex<Option<Stages>> = std::sync::Mutex::new(None);

/// The stage times of the last search of the process (None before any).
pub fn last_stages() -> Option<Stages> {
    *LAST.lock().unwrap_or_else(|e| e.into_inner())
}

thread_local! {
    static LIVE: std::cell::RefCell<Option<std::rc::Rc<dyn Fn() -> bool>>> = std::cell::RefCell::new(None);
}

/// Runs `f` with `live` as the test stage 2 asks on this thread: false when a newer search has started (the engine's generation
/// check). Without it every search runs its two stages to the end.
pub fn with_live<R>(live: impl Fn() -> bool + 'static, f: impl FnOnce() -> R) -> R {
    let test: std::rc::Rc<dyn Fn() -> bool> = std::rc::Rc::new(live);
    let before = LIVE.with(|l| l.replace(Some(test)));
    let out = f();
    LIVE.with(|l| *l.borrow_mut() = before);
    out
}

fn live() -> bool {
    let test = LIVE.with(|l| l.borrow().clone());
    test.is_none_or(|t| (*t)())
}

fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1000.0
}

// ---------------------------------------------------------------- what one search reads of the index

/// One typed word's counts in one mail, per scored field: the word itself, a start form or near word, an inside form; its best form
/// over the five searchable fields; the word itself in the sender field.
#[derive(Clone, Copy)]
struct Counts {
    whole: [f32; 4],
    part: [f32; 4],
    inside: [f32; 4],
    best: u8,
    sender_whole: bool,
}

impl Counts {
    const EMPTY: Counts = Counts { whole: [0.0; 4], part: [0.0; 4], inside: [0.0; 4], best: NONE, sender_whole: false };
}

/// One mail's counts for every typed word, and a bit per searchable field a form was found in.
#[derive(Clone)]
struct Row {
    words: Vec<Counts>,
    bits: u8,
}

/// The index as one search reads it: each searchable field's place among the scored four, the field norms per segment, the mean
/// lengths, the date column per segment and the newest date.
struct View<'a> {
    searcher: &'a tantivy::Searcher,
    fields: &'a Fields,
    scored_of: Vec<Option<usize>>,
    norms: Vec<[Option<tantivy::fieldnorm::FieldNormReader>; 4]>,
    avg: [f64; 4],
    n_docs: f64,
    dates: Vec<Option<tantivy::columnar::Column<u64>>>,
    newest: Option<u64>,
}

impl<'a> View<'a> {
    fn new(index: &Index, searcher: &'a tantivy::Searcher, fields: &'a Fields) -> View<'a> {
        let four = [fields.from, fields.subject, fields.body, fields.attachments];
        let scored_of = fields.searchable().iter().map(|f| four.iter().position(|x| x == f)).collect();
        let n_docs = searcher.num_docs() as f64;
        let mut avg = [0.0; 4];
        for (i, f) in four.iter().enumerate() {
            let total: u64 = searcher.segment_readers().iter().map(|s| s.inverted_index(*f).map(|ii| ii.total_num_tokens()).unwrap_or(0)).sum();
            avg[i] = total as f64 / n_docs.max(1.0);
        }
        let norms = searcher.segment_readers().iter().map(|s| four.map(|f| s.get_fieldnorms_reader(f).ok())).collect();
        let has_date = crate::schema::received_field(&index.schema()).is_some();
        let dates: Vec<Option<tantivy::columnar::Column<u64>>> =
            searcher.segment_readers().iter().map(|s| if has_date { s.fast_fields().u64(crate::schema::RECEIVED).ok() } else { None }).collect();
        let newest = dates.iter().flatten().filter(|c| c.num_docs() > 0).map(|c| c.max_value()).max();
        View { searcher, fields, scored_of, norms, avg, n_docs, dates, newest }
    }

    fn len(&self, d: Doc, s: usize) -> f64 {
        self.norms[d.0 as usize][s].as_ref().map_or(0.0, |r| f64::from(r.fieldnorm(d.1)))
    }

    fn received(&self, d: Doc) -> Option<u64> {
        self.dates.get(d.0 as usize)?.as_ref()?.first(d.1)
    }

    fn age_days(&self, d: Doc) -> Option<f64> {
        let (newest, at) = (self.newest?, self.received(d)?);
        Some(newest.saturating_sub(at) as f64 / DAY_MS)
    }
}

/// Reads the counts of the forms `forms` of the typed word `w` (one of `slots`) into `rows`: one pass over each form's postings, with
/// frequencies.
fn add_forms(view: &View, rows: &mut HashMap<Doc, Row>, slots: usize, w: usize, forms: &[Located]) -> Result<(), Error> {
    let searchable = view.fields.searchable();
    let readers = view.searcher.segment_readers();
    for l in forms {
        let seg = &readers[l.seg];
        let inverted = seg.inverted_index(searchable[l.field])?;
        let mut postings = inverted.read_postings_from_terminfo(&l.info, IndexRecordOption::WithFreqs)?;
        let scored = view.scored_of[l.field];
        let mut doc = postings.doc();
        while doc != TERMINATED {
            if !seg.is_deleted(doc) {
                let row = rows.entry((l.seg as u32, doc)).or_insert_with(|| Row { words: vec![Counts::EMPTY; slots], bits: 0 });
                row.bits |= 1u8 << l.field;
                let c = &mut row.words[w];
                c.best = c.best.min(l.tier);
                if let Some(s) = scored {
                    let tf = postings.term_freq() as f32;
                    // a guard, not a pattern: a tier constant out of scope would be a compile error, never a binding that takes all
                    if l.tier == WHOLE {
                        c.whole[s] += tf;
                    } else if l.tier == INSIDE {
                        c.inside[s] += tf;
                    } else {
                        c.part[s] += tf;
                    }
                    if l.tier == WHOLE && s == SENDER {
                        c.sender_whole = true;
                    }
                }
            }
            doc = postings.advance();
        }
    }
    Ok(())
}

/// The matched mails: every content word (the first `n` slots) held by a form, or all but one when three or more are typed; SA1: with
/// two content words or more, not a mail holding two of them only inside; in every phrase's mails. A query of phrases alone: their mails.
fn pool(rows: &HashMap<Doc, Row>, n: usize, phrase_sets: &[HashSet<Doc>]) -> Vec<Doc> {
    if n == 0 {
        let Some((head, rest)) = phrase_sets.split_first() else { return Vec::new() };
        return head.iter().filter(|d| rest.iter().all(|p| p.contains(*d))).copied().collect();
    }
    let need = if n >= 3 { n - 1 } else { n };
    rows.iter()
        .filter(|(d, row)| {
            let held = row.words[..n].iter().filter(|c| c.best != NONE).count();
            let inside_only = row.words[..n].iter().filter(|c| c.best == INSIDE).count();
            held >= need && !(n >= 2 && inside_only >= 2) && phrase_sets.iter().all(|p| p.contains(*d))
        })
        .map(|(d, _)| *d)
        .collect()
}

/// Each typed word's idf (tantivy's: ln(1 + (N - df + 0.5) / (df + 0.5))), df the mails holding the word itself, a start form or a
/// near word in the four scored fields.
fn idfs(view: &View, rows: &HashMap<Doc, Row>, slots: usize) -> Vec<f64> {
    let mut df = vec![0usize; slots];
    for row in rows.values() {
        for (w, c) in row.words.iter().enumerate() {
            if c.whole.iter().chain(&c.part).any(|x| *x > 0.0) {
                df[w] += 1;
            }
        }
    }
    df.iter().map(|d| {
        let d = *d as f64;
        (1.0 + ((view.n_docs - d).max(0.0) + 0.5) / (d + 0.5)).ln()
    }).collect()
}

/// BM25F: per word, the weighted, length-normalised counts of the four fields added, saturated once, times the idf; summed.
fn bm25f(view: &View, d: Doc, row: &Row, idf: &[f64]) -> f64 {
    let lens: [f64; 4] = [0usize, 1, 2, 3].map(|s| view.len(d, s));
    let mut sum = 0.0;
    for (w, c) in row.words.iter().enumerate() {
        let mut t = 0.0;
        for s in 0..4 {
            let tf = f64::from(c.whole[s]) + SEARCH_START_WEIGHT * f64::from(c.part[s]) + SEARCH_INSIDE_WEIGHT * f64::from(c.inside[s]);
            if tf > 0.0 {
                let norm = (1.0 - SEARCH_BM25_B) + SEARCH_BM25_B * lens[s] / view.avg[s].max(1e-9);
                t += SEARCH_WEIGHTS[s] * tf / norm.max(1e-9);
            }
        }
        if t > 0.0 {
            sum += idf[w] * t * (SEARCH_BM25_K1 + 1.0) / (SEARCH_BM25_K1 + t);
        }
    }
    sum
}

/// The freshness term; 0 without a date.
fn fresh(view: &View, d: Doc) -> f64 {
    view.age_days(d).map_or(0.0, |a| SEARCH_FRESH_WEIGHT * SEARCH_FRESH_DAYS / (SEARCH_FRESH_DAYS + a))
}

/// The proximity term of `docs` (Buettcher, Clarke and Lushman 2006): per field (subject, body), each two neighbouring places of
/// DIFFERENT typed words add to each word's accumulator the other's idf / distance squared; per word, min(1, idf) x acc x (k1 + 1) /
/// (acc + K), K = k1 x ((1 - b) + b x body length / mean body length). The places of the whole and start forms and near words only.
fn proximity(view: &View, forms: &[Vec<Located>], docs: &[Doc], idf: &[f64], n: usize, gaps: &[u32]) -> Result<HashMap<Doc, f64>, Error> {
    let searchable = view.fields.searchable();
    let readers = view.searcher.segment_readers();
    let mut sorted: Vec<Doc> = docs.to_vec();
    sorted.sort_unstable();
    let mut places: HashMap<Doc, [Vec<(u32, usize)>; 2]> = HashMap::new();
    let mut buf: Vec<u32> = Vec::new();
    for (w, list) in forms.iter().enumerate() {
        for l in list.iter().filter(|l| l.tier != INSIDE) {
            let field = searchable[l.field];
            let tag = if field == view.fields.subject { 0 } else if field == view.fields.body { 1 } else { continue };
            let seg = &readers[l.seg];
            let inverted = seg.inverted_index(field)?;
            let mut postings = inverted.read_postings_from_terminfo(&l.info, IndexRecordOption::WithFreqsAndPositions)?;
            for &(s, doc) in sorted.iter().filter(|(s, _)| *s as usize == l.seg) {
                let at = postings.doc();
                if at == TERMINATED {
                    break;
                }
                if at > doc || postings.seek(doc) != doc {
                    continue;
                }
                buf.clear();
                postings.positions(&mut buf);
                let e = places.entry((s, doc)).or_insert_with(|| [Vec::new(), Vec::new()]);
                e[tag].extend(buf.iter().map(|p| (*p, w)));
            }
        }
    }
    let (k1, b) = (SEARCH_BM25_K1, SEARCH_BM25_B);
    let mut out = HashMap::new();
    for d in docs {
        let mut acc = vec![0.0f64; forms.len()];
        if let Some(two) = places.get_mut(d) {
            for list in two.iter_mut() {
                list.sort_unstable();
                for pair in list.windows(2) {
                    let ((pa, i), (pb, j)) = (pair[0], pair[1]);
                    if i != j && pb > pa {
                        let dist = f64::from(pb - pa);
                        acc[i] += idf[j] / (dist * dist);
                        acc[j] += idf[i] / (dist * dist);
                    }
                }
            }
        }
        let k = k1 * ((1.0 - b) + b * view.len(*d, BODY) / view.avg[BODY].max(1e-9));
        let p: f64 = acc.iter().enumerate().map(|(i, a)| if *a > 0.0 { idf[i].min(1.0) * a * (k1 + 1.0) / (a + k) } else { 0.0 }).sum();
        // SR7e: the typed order's term, from the same places
        let bonus = places.get(d).map_or(0.0, |two| order_bonus(two, n, gaps));
        out.insert(*d, p + bonus);
    }
    Ok(out)
}

/// SR7e (the lead's order; the owner's signed rule keeps the typed order): SEARCH_ORDER_TOGETHER_BONUS when every content word (the
/// first `n` slots) stands side by side in the typed order in the subject or in the text (`gaps`: the room each word may stand after
/// the one before, one more per small word typed between them: SA1's together_in), else SEARCH_ORDER_NEAR_BONUS when they stand in the
/// typed order within SEARCH_NEAR_WINDOW words (near_in); 0 otherwise, and under two content words. Read for the mails whose places
/// are read (the best SEARCH_POSITIONS_TOP), as the proximity term.
fn order_bonus(two: &[Vec<(u32, usize)>; 2], n: usize, gaps: &[u32]) -> f64 {
    if n < 2 || gaps.len() < n {
        return 0.0;
    }
    let mut best = 0.0f64;
    for list in two {
        let mut lists: Vec<Vec<u32>> = vec![Vec::new(); n];
        for (p, w) in list {
            if *w < n {
                lists[*w].push(*p);
            }
        }
        if lists.iter().any(|l| l.is_empty()) {
            continue;
        }
        for l in lists.iter_mut() {
            l.sort_unstable();
            l.dedup();
        }
        let b = if together_in(&lists, gaps) {
            SEARCH_ORDER_TOGETHER_BONUS
        } else if near_in(&lists, crate::limits::SEARCH_NEAR_WINDOW) {
            SEARCH_ORDER_NEAR_BONUS
        } else {
            0.0
        };
        best = best.max(b);
    }
    best
}

/// The person rule's test: every content word (the first `n` slots) whole in the mail's sender field.
fn sent(row: Option<&Row>, n: usize) -> bool {
    n >= 1 && row.is_some_and(|r| r.words[..n].iter().all(|c| c.sender_whole))
}

/// One ranked mail: its score and the bits of the fields its forms stand in.
struct Ranked {
    doc: Doc,
    score: f64,
    bits: u8,
}

/// The order of `pool`: BM25F and freshness; the proximity term for the best SEARCH_POSITIONS_TOP (`prox` keeps the ones read);
/// the form first for one typed word; the person rule; best first (ties: the index's own order, the newest indexed first, as
/// before), cut at `limit`. Returns the list, the places' time and the order's time.
#[allow(clippy::too_many_arguments)]
fn rank_pool(view: &View, rows: &HashMap<Doc, Row>, pool: &[Doc], n: usize, one_word: bool, persons: bool, phrases: bool, idf: &[f64],
             forms: &[Vec<Located>], gaps: &[u32], prox: &mut HashMap<Doc, f64>, limit: usize) -> Result<(Vec<Ranked>, f64, f64), Error> {
    let t = Instant::now();
    let empty = Row { words: vec![Counts::EMPTY; idf.len()], bits: 0 };
    let mut base: Vec<(Doc, f64)> = pool.iter().map(|d| (*d, bm25f(view, *d, rows.get(d).unwrap_or(&empty), idf) + fresh(view, *d))).collect();
    base.sort_by(|a, b| b.1.total_cmp(&a.1).then(b.0.cmp(&a.0)));
    let mut order_ms = ms(t);
    let t = Instant::now();
    if idf.len() >= 2 {
        let top: Vec<Doc> = base.iter().take(SEARCH_POSITIONS_TOP).map(|x| x.0).filter(|d| !prox.contains_key(d)).collect();
        if !top.is_empty() {
            prox.extend(proximity(view, forms, &top, idf, n, gaps)?);
        }
    }
    let places_ms = ms(t);
    let t = Instant::now();
    let persons = persons && base.iter().any(|(d, _)| sent(rows.get(d), n));
    let mut ranked: Vec<Ranked> = base
        .into_iter()
        .map(|(d, s)| {
            let row = rows.get(&d);
            let s = s + prox.get(&d).copied().unwrap_or(0.0);
            let score = if persons && sent(row, n) {
                SEARCH_SCORE_PERSON_BASE + view.received(d).map_or(0.0, |r| r as f64 / 1e13)
            } else if one_word {
                let form = row.map_or(NEAR, |r| r.words[0].best.min(NEAR));
                SEARCH_SCORE_FORM_STEP * f64::from(3 - form) + s
            } else {
                s
            };
            Ranked { doc: d, score, bits: if phrases { u8::MAX } else { row.map_or(0, |r| r.bits) } }
        })
        .collect();
    ranked.sort_by(|a, b| b.score.total_cmp(&a.score).then(b.doc.cmp(&a.doc)));
    ranked.truncate(limit);
    order_ms += ms(t);
    Ok((ranked, places_ms, order_ms))
}

/// The words the evidence marks, and each one's typed word (as before: a word with near words only is shown by its near words; a
/// phrase's words are one typed word for the passage).
fn typed_of(index: &Index, content: &[String], near_terms: &[Option<Vec<String>>], phrases: &[String]) -> (Vec<(String, bool)>, Vec<usize>) {
    let (mut typed, mut owner): (Vec<(String, bool)>, Vec<usize>) = (Vec::new(), Vec::new());
    for (w, word) in content.iter().enumerate() {
        match &near_terms[w] {
            Some(terms) => {
                for t in terms {
                    if !typed.iter().any(|(x, _)| x == t) {
                        typed.push((t.clone(), false));
                        owner.push(w);
                    }
                }
            }
            None => {
                typed.push((word.clone(), is_wide(word)));
                owner.push(w);
            }
        }
    }
    for (p, phrase) in phrases.iter().enumerate() {
        for (w, _, _) in words_of(index, phrase) {
            if !typed.iter().any(|(t, _)| *t == w) {
                typed.push((w, false));
                owner.push(content.len() + p + 1_000);
            }
        }
    }
    (typed, owner)
}

/// One hit: the stored id, the mail's facts (its text when a form stood in the body), the evidence.
#[allow(clippy::too_many_arguments)]
fn hit_of(index: &Index, searcher: &tantivy::Searcher, fields: &Fields, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>, typed: &[(String, bool)],
          owner: &[usize], r: &Ranked) -> Result<Option<SearchHit>, Error> {
    let body_bit: u8 = 1u8 << fields.searchable().iter().position(|f| *f == fields.body).unwrap_or(0);
    let stored: tantivy::TantivyDocument = searcher.doc(tantivy::DocAddress::new(r.doc.0, r.doc.1))?;
    let Some(id) = crate::engine::text_of(&stored, fields.id) else { return Ok(None) };
    let Some(facts) = facts_of(&id, r.bits & body_bit != 0) else { return Ok(None) };
    let (matched_in, attachment_name, snippet) = evidence_of(index, typed, owner, &facts);
    Ok(Some(SearchHit { message_id: id, score: r.score, snippet, matched_in, attachment_name, attachment_note: None }))
}

fn keep(stages: Stages) {
    *LAST.lock().unwrap_or_else(|e| e.into_inner()) = Some(stages);
}

/// The owner's search in two stages (module note). `first`: (n, page): with more than n hits ranked after stage 1, the first n with
/// their evidence go to `page` before stage 2 starts; the whole list is then returned (its head may differ from the page when the slow
/// forms bring mails above it: several typed words, or near words).
#[allow(clippy::too_many_arguments)]
pub(super) fn run_two_stages(index: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>,
                             near: bool, mut first: Option<(usize, &mut dyn FnMut(&[SearchHit]))>) -> Result<Vec<SearchHit>, Error> {
    if text.trim().is_empty() || limit == 0 {
        return Ok(Vec::new());
    }
    let searcher = reader.searcher();
    let view = View::new(index, &searcher, fields);
    let mut stages = Stages { segments: searcher.segment_readers().len(), ..Stages::default() };
    let (phrases, bare) = split_phrases(text);
    // SA1: the typed words once each, in the typed order; the content words decide (the small words out while a content word is typed)
    let mut all_words: Vec<String> = Vec::new();
    for (word, _, _) in words_of(index, &bare) {
        if !all_words.contains(&word) {
            all_words.push(word);
        }
    }
    let deciding = small_words::deciding(&all_words);
    let content: Vec<String> = all_words.iter().zip(&deciding).filter(|(_, d)| **d).map(|(w, _)| w.clone()).collect();
    let n = content.len();
    // SR7e (SA1): per content word, the room it may stand after the one before: 1, and one more per small word typed between them
    let (mut gaps, mut since): (Vec<u32>, u32) = (Vec::new(), 0);
    for d in &deciding {
        if *d {
            gaps.push(1 + since);
            since = 0;
        } else {
            since += 1;
        }
    }
    // the phrases' words are scored as typed words too (each by itself, the word whole), after the content words. SR7f: so are the
    // small words typed beside a content word: SA1 keeps them out of the match and the marks, not out of the score (the "06" of
    // "statement-2025-06" is what tells the June statement from the others; without it they tied, and the newest came first)
    // SR7g (ruling 8): only a small word small by its length alone (small_words.rs small_word_scores); a function word of the lists scores nothing
    let mut phrase_words: Vec<String> =
        all_words.iter().zip(&deciding).filter(|(w, d)| !**d && !content.contains(*w) && small_words::small_word_scores(w)).map(|(w, _)| w.clone()).collect();
    for p in &phrases {
        for (w, _, _) in words_of(index, p) {
            if !content.contains(&w) && !phrase_words.contains(&w) {
                phrase_words.push(w);
            }
        }
    }
    let slots = n + phrase_words.len();
    let one_word = n == 1 && phrases.is_empty();
    let persons = phrases.is_empty();

    // ---- stage 1: the fast forms
    let t = Instant::now();
    let mut forms: Vec<Vec<Located>> = Vec::with_capacity(slots);
    for w in &content {
        forms.push(forms_fast(&searcher, fields, w)?);
    }
    for w in &phrase_words {
        forms.push(forms_fast(&searcher, fields, w)?.into_iter().filter(|l| l.tier == WHOLE).collect());
    }
    let mut phrase_sets: Vec<HashSet<Doc>> = Vec::with_capacity(phrases.len());
    for p in &phrases {
        phrase_sets.push(docs_of_phrase(index, fields, &searcher, p)?.into_keys().collect());
    }
    stages.forms_ms = ms(t);
    if (n == 0 && phrases.is_empty()) || phrase_sets.iter().any(|s| s.is_empty()) {
        keep(stages);
        return Ok(Vec::new());
    }
    let t = Instant::now();
    let mut rows: HashMap<Doc, Row> = HashMap::new();
    for (w, list) in forms.iter().enumerate() {
        add_forms(&view, &mut rows, slots, w, list)?;
    }
    let pool1 = pool(&rows, n, &phrase_sets);
    let idf = idfs(&view, &rows, slots);
    stages.match_ms = ms(t);
    let mut prox: HashMap<Doc, f64> = HashMap::new();
    let (ranked, places_ms, order_ms) = rank_pool(&view, &rows, &pool1, n, one_word, persons, !phrases.is_empty(), &idf, &forms, &gaps, &mut prox, limit)?;
    stages.places_ms = places_ms;
    stages.order_ms = order_ms;
    stages.matches = pool1.len();
    let mut near_terms: Vec<Option<Vec<String>>> = vec![None; n];
    let (typed, owner) = typed_of(index, &content, &near_terms, &phrases);
    // the first page, its evidence read, handed before stage 2
    let mut read: HashMap<Doc, SearchHit> = HashMap::new();
    let t = Instant::now();
    if let Some((size, page)) = first.as_mut() {
        if ranked.len() > *size {
            let mut hits = Vec::with_capacity(*size);
            for r in ranked.iter().take(*size) {
                if let Some(h) = hit_of(index, &searcher, fields, facts_of, &typed, &owner, r)? {
                    read.insert(r.doc, h.clone());
                    hits.push(h);
                }
            }
            (*page)(&hits);
        }
    }
    stages.page_ms = ms(t);

    // ---- stage 2: the slow forms (inside forms, near words), unless a newer search has started
    let t = Instant::now();
    if !live() {
        stages.stopped = true;
        keep(stages);
        return Ok(ranked.iter().filter_map(|r| read.get(&r.doc).cloned()).collect());
    }
    let ts = Instant::now();
    // SR6b: the second stage with the per-segment kept forms, each word with its first stage (a full first stage takes none); the
    // engine's newer-search test as go-on: None when a newer search started (nothing read by it is kept)
    let asks: Vec<(&str, &[Located])> = content.iter().zip(&forms).map(|(w, f)| (w.as_str(), f.as_slice())).collect();
    let Some((slow_lists, walk)) = forms_slow_kept(&searcher, fields, &asks, near, &live)? else {
        stages.slow_forms_ms = ms(ts);
        stages.stopped = true;
        stages.rest_ms = ms(t);
        keep(stages);
        return Ok(ranked.iter().filter_map(|r| read.get(&r.doc).cloned()).collect());
    };
    drop(asks);
    // forms_join: the near rule and the cut to SUBSTRING_EXPANSIONS_MAX, as every list of the search before
    let joined: Vec<Vec<Located>> = content.iter().zip(slow_lists).enumerate().map(|(w, (word, slow))| forms_join(word, forms[w].clone(), slow)).collect();
    stages.slow_forms_ms = ms(ts);
    (stages.slow_walked, stages.slow_kept, stages.slow_guard_hits) = (walk.walked, walk.kept, walk.guard_hits);
    let mut added = false;
    for (w, list) in joined.into_iter().enumerate() {
        let slow: Vec<Located> = list.into_iter().filter(|l| l.tier == INSIDE || l.tier == NEAR).collect();
        if slow.is_empty() {
            continue;
        }
        if forms[w].is_empty() && slow[0].tier == NEAR {
            let mut terms: Vec<String> = Vec::new();
            for l in &slow {
                if !terms.contains(&l.term) {
                    terms.push(l.term.clone());
                }
            }
            near_terms[w] = Some(terms);
        }
        add_forms(&view, &mut rows, slots, w, &slow)?;
        // a near word counts and stands in places like a start form; an inside form adds no place
        forms[w].extend(slow.into_iter().filter(|l| l.tier == NEAR));
        added = true;
    }
    let (ranked, typed, owner) = if added {
        let pool2 = pool(&rows, n, &phrase_sets);
        let idf = idfs(&view, &rows, slots);
        if near_terms.iter().any(|t| t.is_some()) {
            // near words change the counts and places of mails already read: their proximity is read again
            prox.clear();
            read.clear();
        }
        stages.matches = pool2.len();
        let (ranked, _, _) = rank_pool(&view, &rows, &pool2, n, one_word, persons, !phrases.is_empty(), &idf, &forms, &gaps, &mut prox, limit)?;
        let (typed, owner) = typed_of(index, &content, &near_terms, &phrases);
        (ranked, typed, owner)
    } else {
        (ranked, typed, owner)
    };
    // the evidence of the whole list (the first page's kept when its words are the same), the engine's test looked at between
    let mut hits = Vec::with_capacity(ranked.len());
    for (i, r) in ranked.iter().enumerate() {
        if i % LIVE_EVERY == LIVE_EVERY - 1 && !live() {
            stages.stopped = true;
            break;
        }
        if let Some(mut h) = read.remove(&r.doc) {
            h.score = r.score;
            hits.push(h);
        } else if let Some(h) = hit_of(index, &searcher, fields, facts_of, &typed, &owner, r)? {
            hits.push(h);
        }
    }
    stages.rest_ms = ms(t);
    keep(stages);
    Ok(hits)
}
