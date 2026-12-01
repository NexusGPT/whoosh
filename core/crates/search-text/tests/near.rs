//! near-words (unit T1, the lead's order of 27 Nov 2026; the owner, a query with one wrong letter
//! answered "0 matches"): `search_ranked` lets a typed word of NEAR_MIN_CHARS letters or more that has NO form (no index word is it,
//! starts with it or holds it) stand for the index words at distance 1 from it: one letter changed, one missing, one added, or two
//! neighbouring letters swapped. A near match ranks in a last tier. A typed word that has a form gets no near word; a quoted phrase
//! takes none. Each test names its broken copy: the one-line change to core/crates/search-text/src/query.rs that turns it red.
//! The corpus is made here; no test prints a mail's text.
mod common;
use common::*;
use contracts::SearchHit;
use search_text::TextIndex;

fn rows() -> usize {
    constant("SEARCH_RANKED_MAX") as usize
}

/// The made corpus of the known-answer set: one mail per key word, the word in the subject and in the text, the rest shared filler.
pub const WORDS: [&str; 23] = [
    "invoice", "meeting", "schedule", "contract", "payment", "delivery", "warehouse", "quarterly", "proposal", "approval", "receipt",
    "calendar", "budget", "shipment", "customer", "password", "holiday", "vendor", "refund", "transfer", "interview", "mortgage", "discount",
];

/// The known-answer set: a misspelt query and the id of the mail expected first (`m-<word>`), each one error of the four kinds.
pub const MISSPELT: [(&str, &str); 25] = [
    ("invoce", "invoice"),         // a letter missing
    ("meetimg", "meeting"),        // a letter changed
    ("schedlue", "schedule"),      // two neighbours swapped
    ("contarct", "contract"),      // two neighbours swapped
    ("paymment", "payment"),       // a letter added
    ("delivary", "delivery"),      // a letter changed
    ("warhouse", "warehouse"),     // a letter missing
    ("quartrly", "quarterly"),     // a letter missing
    ("propsoal", "proposal"),      // two neighbours swapped
    ("aproval", "approval"),       // a letter missing
    ("reciept", "receipt"),        // two neighbours swapped
    ("calender", "calendar"),      // a letter changed
    ("budgte", "budget"),          // two neighbours swapped
    ("shipmnet", "shipment"),      // two neighbours swapped
    ("custommer", "customer"),     // a letter added
    ("pasword", "password"),       // a letter missing
    ("holliday", "holiday"),       // a letter added
    ("vendro", "vendor"),          // two neighbours swapped
    ("refnud", "refund"),          // two neighbours swapped
    ("tranfser", "transfer"),      // two neighbours swapped
    ("interveiw", "interview"),    // two neighbours swapped
    ("morgage", "mortgage"),       // a letter missing
    ("discoumt", "discount"),      // a letter changed
    ("invoce today", "invoice"),   // the other word met as before
    ("Budgte", "budget"),          // case folded by the analyzer first
];

fn corpus(store: &store::Store) {
    let mut batch = Vec::new();
    for (i, w) in WORDS.iter().enumerate() {
        let subject = format!("{}{} for the team", &w[..1].to_uppercase(), &w[1..]);
        let body = format!("Hello team, please see the details about the {w} today.");
        batch.push(new_msg(msg(&format!("m-{w}"), &subject, "Ops", "owner@example.test", 1_000 + i as i64 * 1_000), Some(&body), None));
    }
    insert(store, batch);
}

fn first(hits: &[SearchHit]) -> Option<String> {
    hits.first().map(|h| h.message_id.clone())
}

/// One letter missing ("invoce"), changed ("meetimg"), added ("paymment"), two neighbours swapped ("contarct"): each finds its mail first.
/// Broken copy (red): in `forms_of`, `if located.is_empty() && !near.is_empty() {` -> `if false && !near.is_empty() {` (no near word is kept).
#[test]
fn a_each_kind_of_error_finds_its_mail_first() {
    let dir = TempDir::new("near-kinds");
    let store = open_store(&dir);
    corpus(&store);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    for (typed, want) in [("invoce", "invoice"), ("meetimg", "meeting"), ("paymment", "payment"), ("contarct", "contract")] {
        let hits = index.search_ranked(typed, rows()).unwrap();
        assert_eq!(first(&hits), Some(format!("m-{want}")), "{want}: one error away is found first");
        assert_eq!(hits.len(), 1, "{want}: only the mail of the near word");
    }
}

/// A word of NEAR_MIN_CHARS - 1 letters with one wrong letter finds nothing ("rint" for "rent").
/// Broken copy (red): in `forms_of`, `let near_on = allow_near && word.chars().count() >= crate::limits::NEAR_MIN_CHARS;` -> `let near_on = allow_near;`.
#[test]
fn b_a_word_under_the_floor_takes_no_near_word() {
    let floor = constant("NEAR_MIN_CHARS") as usize;
    assert_eq!(floor, 5, "the ledger's floor this test is written for");
    let dir = TempDir::new("near-floor");
    let store = open_store(&dir);
    insert(&store, vec![new_msg(msg("rent", "Rent due", "Ops", "owner@example.test", 1_000), Some("The rent is due."), None)]);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    assert!(index.search_ranked("rint", rows()).unwrap().is_empty(), "four letters: no near word");
    assert_eq!(ids(&index.search_ranked("rent", rows()).unwrap()), vec!["rent".to_string()], "the word itself still finds it");
}

/// A near match ranks below every match of the right word (SR7a: the value under 1.0 and the subject first are no longer pinned).
/// Broken copy (red): in `forms_of`, `tier: NEAR,` -> `tier: WHOLE,` (a near word ranks as the word itself).
#[test]
fn c_a_near_match_ranks_below_the_right_word() {
    let dir = TempDir::new("near-tier");
    let store = open_store(&dir);
    insert(&store, vec![
        new_msg(msg("in-text", "Hello", "Ops", "owner@example.test", 2_000), Some("Here is the invoice."), None),
        new_msg(msg("in-head", "Invoice attached", "Ops", "owner@example.test", 1_000), Some("Hello."), None),
        new_msg(msg("right", "Hello", "Ops", "owner@example.test", 3_000), Some("Holding the letters inside: preinvoices."), None),
    ]);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    let near = index.search_ranked("invoce", rows()).unwrap();
    // SR7a (the lead's ruling 3 of 30 Nov): a near match still ranks below every match of the right word; the absolute value (under
    // 1.0) and the subject before the text inside the near matches are no longer pinned; the scores fall with the order (ruling 4).
    // Before SR7a: ids [in-head, in-text] in that order, every near score under 1.0.
    let mut got = ids(&near);
    got.sort_unstable();
    assert_eq!(got, vec!["in-head".to_string(), "in-text".to_string()], "the two near matches");
    assert!(near.windows(2).all(|p| p[0].score >= p[1].score), "the scores fall with the order: {:?}", near.iter().map(|h| h.score).collect::<Vec<_>>());
    let right = index.search_ranked("invoice", rows()).unwrap();
    let least_right = right.iter().map(|h| h.score).fold(f64::INFINITY, f64::min);
    assert!(near.iter().all(|h| h.score < least_right), "a near match ranks below any match of the right word");
}

/// A typed word that has a form gets no near word: "budget" finds the mail holding it and not the mail of "badget" (distance 1),
/// the answer of today exactly.
/// Broken copy (red): in `forms_of`, `if located.is_empty() && !near.is_empty() {` -> `if !near.is_empty() { located.extend(near.drain(..)); }
/// if false {` (near words join every typed word).
#[test]
fn d_a_word_with_a_form_gets_no_near_word() {
    let dir = TempDir::new("near-form");
    let store = open_store(&dir);
    insert(&store, vec![
        new_msg(msg("budget", "Budget review", "Ops", "owner@example.test", 1_000), Some("The budget."), None),
        new_msg(msg("badget", "Badget review", "Ops", "owner@example.test", 2_000), Some("The badget."), None),
    ]);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    assert_eq!(ids(&index.search_ranked("budget", rows()).unwrap()), vec!["budget".to_string()], "today's answer, nothing near added");
}

/// A quoted phrase takes no near word.
/// Broken copy (red): none in `forms_of` (phrases never reach it); the guard is `docs_of_phrase`, unchanged by this unit.
#[test]
fn e_a_quoted_phrase_takes_no_near_word() {
    let dir = TempDir::new("near-phrase");
    let store = open_store(&dir);
    corpus(&store);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    assert!(index.search_ranked("\"invoce today\"", rows()).unwrap().is_empty(), "an exact phrase stays exact");
}

/// THE KNOWN-ANSWER SET: 25 misspelt queries over the made corpus, each with the mail expected first.
/// Broken copy (red): in `near_word`, `la.abs_diff(lb) > 1` -> `la != lb` (a letter missing or added is never near: 9 queries lost).
#[test]
fn f_the_known_answer_set_finds_each_expected_mail_first() {
    let dir = TempDir::new("near-known");
    let store = open_store(&dir);
    corpus(&store);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    let mut missed = Vec::new();
    for (typed, want) in MISSPELT {
        let hits = index.search_ranked(typed, rows()).unwrap();
        if first(&hits) != Some(format!("m-{want}")) {
            missed.push(format!("{want} (got {:?})", first(&hits)));
        }
    }
    assert!(MISSPELT.len() >= 20, "the set holds at least 20 queries");
    assert!(missed.is_empty(), "{} of {} misspelt queries did not find their mail first: {missed:?}", missed.len(), MISSPELT.len());
}
