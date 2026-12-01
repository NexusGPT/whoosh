//! search-rank (unit T2.1, T2.4): with two typed words or more, the order is (a) the typed words side by side in the typed order, in the
//! subject, then in the text; (b) all of them within SEARCH_NEAR_WINDOW words of each other in the typed order, the subject then the text;
//! (c) SPEC A149's rank as today (the weakest word's tier and place); (d) more of the typed words in the subject or the sender; then the
//! newest. In (a) and (b) a word counts by itself or by a word that starts with it (a half-typed last word keeps the order). One typed
//! word: the order and the scores of today, to the id.
//! A known-answer set of 13 queries of two and three words over one made corpus that holds, for the queries, long digests with every
//! word far apart (the newest mails), a sender whose name starts with a query's half-typed last word, and one mail with the words together.
//! Written with the tests, before the code: red on today's order (the date decides among equal A149 ranks); the lead runs
//! `cargo test -p search-text --test together 2>&1`.
//! Broken copies (red), each named in the test it turns red:
//! - in `run_ranked_near`, the together pass skipped (`let together = ...` -> an empty map): every "together first" test;
//! - in `near_in`, `<= window` -> `< 0` (no mail is near): `e_near_before_far_inside_the_window` and the (b) lines of the others;
//! - in `together_in`, the subject's field read as the text's (`HEAD_FIELD` -> `TEXT_FIELD`): `d_the_subjects_together_before_the_texts`;
//! - the head count `heads` never raised: `h_more_words_in_the_subject_or_sender_first`.
mod common;
use common::*;
use search_text::TextIndex;

/// Thirteen words of filler between two typed words: past SEARCH_NEAR_WINDOW (8), as a long digest holds them.
const FAR: &str = "and then one two three four five six seven eight nine ten eleven twelve more words later";

fn corpus() -> (TempDir, TextIndex) {
    let dir = TempDir::new("together");
    let store = open_store(&dir);
    let far2 = |a: &str, b: &str| format!("{a} {FAR} {b}.");
    let far3 = |a: &str, b: &str, c: &str| format!("{a} {FAR} {b} {FAR} {c}.");
    // inserted oldest first: the later a mail, the newer, and today's order among equal ranks puts it first
    let mails: Vec<(&str, &str, &str, String)> = vec![
        ("q2-together", "Hello", "Ops", "A marlin kestrel pair.".into()),
        ("q1-together", "Hello", "Ops", "We saw a kestrel marlin today.".into()),
        ("q3-together", "Hello", "Ops", "The tundra quorum zephyr at last.".into()),
        ("q4-subj", "Basalt cobalt samples", "Ops", "Hello.".into()),
        ("q12-subj", "Cobalt velvet lantern", "Ops", "Hello.".into()),
        ("q8-head", "Orchid notes", "Ops", far2("orchid", "saffron")),
        ("q9-text", "Hello", "Ops", "The pylon basalt line.".into()),
        ("q1-near", "Hello", "Ops", "The kestrel and the old grey marlin met.".into()),
        ("q3-near", "Hello", "Ops", "The tundra and quorum and zephyr.".into()),
        ("q5-near", "Hello", "Ops", "A velvet one two three four five six lantern.".into()),
        ("q9-subjsplit", "Pylon report and basalt", "Ops", "Hello.".into()),
        ("q4-text", "Hello", "Ops", "The basalt cobalt mix.".into()),
        ("q12-text", "Hello", "Ops", "The cobalt velvet lantern shop.".into()),
        ("q9-neartext", "Hello", "Ops", "A pylon one two basalt.".into()),
        ("q8-plain", "Hello", "Ops", far2("orchid", "saffron")),
        ("q5-far", "Hello", "Ops", "A velvet one two three four five six seven eight nine ten lantern.".into()),
        ("q1-far", "Hello", "Ops", far2("kestrel", "marlin")),
        ("q3-far", "Hello", "Ops", far3("tundra", "quorum", "zephyr")),
        ("q4-far", "Hello", "Ops", far2("basalt", "cobalt")),
        ("q12-far", "Hello", "Ops", far3("cobalt", "velvet", "lantern")),
        ("q6-sender", "Hello", "Marsha Quill", "A kestrel was seen.".into()),
        // one typed word: today's order, to the id and the score
        ("f-inside", "Hello", "Ops", "A gyrfalcon.".into()),
        ("f-start", "Hello", "Ops", "Two falcons.".into()),
        ("f-text", "Hello", "Ops", "A falcon flew.".into()),
        ("f-head", "Falcon talk", "Ops", "Hello.".into()),
    ];
    let batch = mails.iter().enumerate()
        .map(|(i, (id, subject, from, body))| new_msg(msg(id, subject, from, "owner@example.test", 1_000 * (i as i64 + 1)), Some(body), None))
        .collect();
    insert(&store, batch);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    (dir, index)
}

fn rows() -> usize {
    constant("SEARCH_RANKED_MAX") as usize
}

thread_local! {
    /// SR7f (the lead's order): the scores of the last list `order` read on this thread, printed by `in_order`'s failure.
    static LAST: std::cell::RefCell<Vec<(String, f64)>> = std::cell::RefCell::new(Vec::new());
}

/// The ids of `q`'s hits, best first (their scores kept for the failure message).
fn order(index: &TextIndex, q: &str) -> Vec<String> {
    let hits = index.search_ranked(q, rows()).unwrap();
    LAST.with(|l| *l.borrow_mut() = hits.iter().map(|h| (h.message_id.clone(), h.score)).collect());
    ids(&hits)
}

/// The last list's scores, "id score" each, for the failure messages.
fn scores() -> String {
    LAST.with(|l| l.borrow().iter().map(|(i, s)| format!("{i} {s:.3}")).collect::<Vec<_>>().join(", "))
}

/// `want` stand in this order in `got` (each present; other mails may stand between them).
fn in_order(q: &str, got: &[String], want: &[&str]) {
    let at: Vec<usize> = want.iter().map(|w| got.iter().position(|g| g == w).unwrap_or_else(|| panic!("{q}: {w} not listed in {got:?}; scores: {}", scores()))).collect();
    assert!(at.windows(2).all(|p| p[0] < p[1]), "{q}: want {want:?} in this order, got {got:?}; scores: {}", scores());
}

#[test]
fn a_two_words_together_first_then_near_then_far() {
    let (_d, index) = corpus();
    let q = "kestrel marlin";
    let got = order(&index, q);
    assert_eq!(got.first().map(String::as_str), Some("q1-together"), "{q}: the words together first: {got:?}");
    in_order(q, &got, &["q1-together", "q1-near", "q1-far"]);
}

#[test]
fn b_the_typed_order_counts() {
    let (_d, index) = corpus();
    let q = "marlin kestrel";
    let got = order(&index, q);
    assert_eq!(got.first().map(String::as_str), Some("q2-together"), "{q}: the words together in the typed order first: {got:?}");
}

#[test]
fn c_three_words_together_first_then_near_then_far() {
    let (_d, index) = corpus();
    let q = "tundra quorum zephyr";
    let got = order(&index, q);
    in_order(q, &got, &["q3-together", "q3-near", "q3-far"]);
    assert_eq!(got.first().map(String::as_str), Some("q3-together"), "{q}: {got:?}");
    let q = "quorum zephyr";
    in_order(q, &order(&index, q), &["q3-together", "q3-near", "q3-far"]);
}

#[test]
fn d_the_subjects_together_before_the_texts() {
    let (_d, index) = corpus();
    let q = "basalt cobalt";
    in_order(q, &order(&index, q), &["q4-subj", "q4-text", "q4-far"]);
    let q = "cobalt velvet lantern";
    in_order(q, &order(&index, q), &["q12-subj", "q12-text", "q12-far"]);
}

#[test]
fn e_near_before_far_inside_the_window() {
    let (_d, index) = corpus();
    let q = "velvet lantern";
    in_order(q, &order(&index, q), &["q5-near", "q5-far"]);
}

#[test]
fn f_a_half_typed_last_word_keeps_the_order() {
    let (_d, index) = corpus();
    // "mar" stands for "marlin" (a start) and for "Marsha" (the sender's name starts with it): the words together still lead
    let q = "kestrel mar";
    let got = order(&index, q);
    assert_eq!(got.first().map(String::as_str), Some("q1-together"), "{q}: the words together first, before the sender's name: {got:?}");
    in_order(q, &got, &["q1-together", "q1-near", "q6-sender"]);
    let q = "tundra quorum zep";
    in_order(q, &order(&index, q), &["q3-together", "q3-near", "q3-far"]);
    let q = "tundra quo zephyr";
    in_order(q, &order(&index, q), &["q3-together", "q3-near", "q3-far"]);
}

#[test]
fn g_together_before_near_across_the_fields() {
    let (_d, index) = corpus();
    // the text's words together (a) before the subject's words near (b), before the text's words near (b)
    let q = "pylon basalt";
    let got = order(&index, q);
    in_order(q, &got, &["q9-text", "q9-subjsplit", "q9-neartext"]);
}

#[test]
fn h_more_words_in_the_subject_or_sender_first() {
    let (_d, index) = corpus();
    // both far apart in the text (the same A149 rank): the mail holding one of them in its subject first, though older
    let q = "orchid saffron";
    in_order(q, &order(&index, q), &["q8-head", "q8-plain"]);
}

/// SR7a (the lead's ruling 1 of 30 Nov): one typed word keeps the STRICT form order the owner signed: every mail holding the word
/// whole, then every mail holding a word that starts with it, then every mail holding it inside; inside one form the order is the
/// score's (the subject before the text is no longer pinned: the field weights decide). The scores fall with the order (ruling 4).
/// Before SR7a: today's ids, order and scores exactly ([f-head 6, f-text 5, f-start 3, f-inside 1]). Green today by reading.
#[test]
fn i_one_word_keeps_the_strict_form_order() {
    let (_d, index) = corpus();
    let hits = index.search_ranked("falcon", rows()).unwrap();
    let got = ids(&hits);
    let mut whole: Vec<&str> = got.iter().take(2).map(String::as_str).collect();
    whole.sort_unstable();
    assert_eq!(whole, vec!["f-head", "f-text"], "falcon: the two mails holding the word whole first: {got:?}");
    assert_eq!(got[2..].to_vec(), vec!["f-start".to_string(), "f-inside".to_string()], "falcon: then the start, then the inside: {got:?}");
    assert!(hits.windows(2).all(|p| p[0].score >= p[1].score), "falcon: the scores fall with the order: {:?}", hits.iter().map(|h| h.score).collect::<Vec<_>>());
    let score = |id: &str| hits.iter().find(|h| h.message_id == id).unwrap().score;
    assert!(score("f-head").min(score("f-text")) > score("f-start") && score("f-start") > score("f-inside"), "falcon: each form strictly above the next");
}

#[test]
fn j_the_score_says_the_order() {
    let (_d, index) = corpus();
    // the engine sorts by the score, then the newest (engine/src/search_cmd.rs:324): each query's right first mail must hold the one
    // highest score of its list, strictly, or the engine's sort puts another first. Red on today's code where A149's score alone ties
    // or ranks another mail above it (the lead's run of eeb7c57d5 found j green when it only asked the scores to fall)
    let firsts = [("kestrel marlin", "q1-together"), ("marlin kestrel", "q2-together"), ("tundra quorum zephyr", "q3-together"), ("basalt cobalt", "q4-subj"),
                  ("cobalt velvet lantern", "q12-subj"), ("velvet lantern", "q12-subj"), ("kestrel mar", "q1-together"), ("tundra quorum zep", "q3-together"),
                  ("tundra quo zephyr", "q3-together"), ("pylon basalt", "q9-text"), ("orchid saffron", "q8-head"), ("quorum zephyr", "q3-together")];
    // SR7a: ("falcon", "f-head") left this list: one word's first mail inside its form is the score's (ruling 1), test i holds the form order
    for (q, first) in firsts {
        let hits = index.search_ranked(q, rows()).unwrap();
        let top = hits.iter().find(|h| h.message_id == first).unwrap_or_else(|| panic!("{q}: {first} not listed")).score;
        let others: Vec<(&str, f64)> = hits.iter().filter(|h| h.message_id != first && h.score >= top).map(|h| (h.message_id.as_str(), h.score)).collect();
        assert!(others.is_empty(), "{q}: {first} ({top}) must hold the one highest score; as high or higher: {others:?}");
        assert!(hits.windows(2).all(|p| p[0].score >= p[1].score), "{q}: the scores fall with the order");
    }
}
