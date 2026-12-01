//! unit SA1 (several typed words, the owner's query of 29 Nov: a 10-letter noun, a 4-letter noun, "in", an 8-letter city): the small
//! words (src/small_words.rs: under SUBSTRING_MIN_CHARS letters, or in the 14 languages' lists) decide no match and are never marked
//! while the query holds a content word; the content words rank (a) together in the subject, (b) together in the text, then the
//! rest of today's order, a small word's place in the typed order kept free; a mail holding two content words only inside longer
//! words is no match (docs/CONSTANTS.md SEARCH_SMALL_WORDS, the table of the SA1 plan, _captures/search-words/notes.md).
//! Made-up words only: "quillorben" (10 letters), "vask" (4), "dravenol" (8). Written before the code: each test is red on the
//! base 243f0fb58, where "in" must be held as a whole word by every match and is marked where it stands. The lead runs
//! `cargo test -p search-text --test words_together 2>&1`. No test prints a mail's text.
//! Broken copies (red), each named in its test: one-line changes to core/crates/search-text/src/query.rs or small_words.rs.
mod common;
use common::*;
use contracts::{MatchedIn, SearchHit};
use search_text::TextIndex;

/// The owner's query, in made-up words.
const Q: &str = "Quillorben vask in Dravenol";
/// Thirteen words of filler with no small word of the lists and no typed letters: past SEARCH_NEAR_WINDOW (8).
const FAR: &str = "then one two three four five six seven eight nine ten eleven twelve more words later";

/// The made corpus: (id, subject, body), inserted oldest first.
fn mails() -> Vec<(&'static str, &'static str, String)> {
    let far3 = |a: &str, b: &str, c: &str, tail: &str| format!("{a} {FAR} {b} {FAR} {c}{tail}.");
    vec![
        // (b) together in the text, with the small word and without it
        ("b1-text", "Hello", "We saw quillorben vask in dravenol today.".into()),
        ("b2-text-no-small", "Hello", "We saw quillorben vask dravenol today.".into()),
        // scattered over a long text, with the small word (as a word) and without it; newer than (b): only the order rule puts them after
        ("c1-far", "Hello", far3("quillorben", "vask", "dravenol", ", written in the old way")),
        ("c2-far-no-small", "Hello", far3("quillorben", "vask", "dravenol", "")),
        // the small word and the city as words; the two nouns only inside longer words (the owner's lines with no noun shown)
        ("d-inside", "Xquillorbenz notes in Dravenol", "The prevaskor met.".into()),
        // a long text whose first typed letters are the small word, the content words together far after it
        ("p-passage", "Hello", format!("In the morning {FAR} {FAR} {FAR} the quillorben vask in dravenol stood there.")),
        // the small word's letters inside longer words of the subject, beside the content words
        ("s-letters", "Quillorben printing vask Dravenol", "Plain notes.".into()),
        // (a) together in the subject, with the small word and without it (newest: only the order rule puts them first anyway)
        ("a1-subj", "Quillorben vask in Dravenol", "Plain notes.".into()),
        ("a2-subj-no-small", "Quillorben vask, Dravenol", "Plain notes.".into()),
        // none of the words
        ("e-none", "Weekly notes", "Nothing here.".into()),
    ]
}

fn corpus(tag: &str) -> (TempDir, TextIndex) {
    let dir = TempDir::new(tag);
    let store = open_store(&dir);
    let batch = mails().into_iter().enumerate()
        .map(|(i, (id, subject, body))| new_msg(msg(id, subject, "Ops", "owner@example.test", 1_000 * (i as i64 + 1)), Some(&body), None))
        .collect();
    insert(&store, batch);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    (dir, index)
}

fn hits(index: &TextIndex) -> Vec<SearchHit> {
    index.search_ranked(Q, constant("SEARCH_RANKED_MAX") as usize).unwrap()
}

/// `want` stand in this order in `got` (each present; other mails may stand between them).
fn in_order(got: &[String], want: &[&str]) {
    let at: Vec<usize> = want.iter().map(|w| got.iter().position(|g| g == w).unwrap_or_else(|| panic!("{w} not listed in {got:?}"))).collect();
    assert!(at.windows(2).all(|p| p[0] < p[1]), "want {want:?} in this order, got {got:?}");
}

/// The (a) group first: the content words side by side in the subject, the small word's place free (a1 holds it, a2 does not).
/// Broken copy (red): in query.rs `together_in`, the room a typed small word leaves read as 1 (`q > a && q - a <= gap` ->
/// `q > a && q - a <= 1`: a1's subject is then only
/// near, after b1's text together; a2's words stand side by side and stay together).
#[test]
fn four_words_together_in_the_subject_rank_first() {
    let (_d, index) = corpus("sa1-first");
    let got = ids(&hits(&index));
    let first: std::collections::HashSet<&str> = got.iter().take(2).map(String::as_str).collect();
    assert_eq!(first, ["a1-subj", "a2-subj-no-small"].into_iter().collect(), "the subject's words together first: {got:?}");
    in_order(&got, &["a2-subj-no-small", "b1-text"]);
}

/// The (b) group after (a): the content words side by side in the text, before the scattered ones.
/// Broken copy (red): in small_words.rs `deciding`, `!is_small(w)` -> `true` (the small word must be held again: b2 is lost).
#[test]
fn together_in_the_text_rank_second() {
    let (_d, index) = corpus("sa1-second");
    let got = ids(&hits(&index));
    for b in ["b1-text", "b2-text-no-small"] {
        in_order(&got, &["a1-subj", b]);
        in_order(&got, &["a2-subj-no-small", b]);
        in_order(&got, &[b, "c1-far"]);
        in_order(&got, &[b, "c2-far-no-small"]);
    }
}

/// The scattered mails are matches, after every together mail, though newer.
/// Broken copy (red): in query.rs `score_for`, `f64::from(group) * 10.0` -> `0.0` (the date decides: the newer scattered mails first).
#[test]
fn scattered_over_a_long_text_rank_third() {
    let (_d, index) = corpus("sa1-third");
    let got = ids(&hits(&index));
    for c in ["c1-far", "c2-far-no-small"] {
        for before in ["a1-subj", "a2-subj-no-small", "b1-text", "b2-text-no-small", "p-passage"] {
            in_order(&got, &[before, c]);
        }
    }
}

/// A mail holding the small word and the city as words and the two nouns only inside longer words is no match; nor is a mail with
/// none of the words.
/// Broken copy (red): in query.rs `run_ranked_paged`, the inside-only rule off (`inside_only.get(d).copied().unwrap_or(0) <= 1` -> `true`).
#[test]
fn the_small_word_and_the_city_alone_are_no_match() {
    let (_d, index) = corpus("sa1-alone");
    let got = ids(&hits(&index));
    assert!(!got.iter().any(|g| g == "d-inside"), "two content words only inside longer words: no match: {got:?}");
    assert!(!got.iter().any(|g| g == "e-none"), "no word: no match: {got:?}");
    assert!(got.iter().any(|g| g == "a1-subj"), "the query matches: {got:?}");
}

/// No mark covers the small word: not inside a longer word ("printing"), not as a word ("in" of a1's subject); the passage of a
/// long text stands around the content words together, never around the small word, with each content word marked there.
/// Broken copy (red): in query.rs `run_ranked_paged`, the small word kept for the marks (`if !deciding[i] { since += 1; continue; }` ->
/// `if !deciding[i] { since += 1; typed.push((word.clone(), false)); continue; }`).
#[test]
fn the_small_word_is_never_marked_inside_a_longer_word() {
    let (_d, index) = corpus("sa1-marks");
    let all = hits(&index);
    let subjects: std::collections::HashMap<&str, &str> = mails().iter().map(|(id, s, _)| (*id, *s)).collect();
    for h in &all {
        let (text, ranges) = match &h.matched_in {
            MatchedIn::SubjectWords { ranges } => (subjects[h.message_id.as_str()].to_string(), ranges.clone()),
            MatchedIn::TextWords { ranges } => (h.snippet.clone(), ranges.clone()),
            _ => continue,
        };
        for r in &ranges {
            let marked = text[r.start as usize..r.end as usize].to_lowercase();
            assert!(!marked.contains("in"), "{}: the small word is marked: {marked:?} in its {:?}", h.message_id, h.matched_in);
            assert!(["quillorben", "vask", "dravenol"].iter().any(|w| marked.contains(w)), "{}: a mark is a content word: {marked:?}", h.message_id);
        }
    }
    let p = all.iter().find(|h| h.message_id == "p-passage").unwrap_or_else(|| panic!("p-passage is a match: {:?}", ids(&all)));
    let MatchedIn::TextWords { ranges } = &p.matched_in else { panic!("p-passage matched in its text: {:?}", p.matched_in) };
    let marked: Vec<String> = ranges.iter().map(|r| p.snippet[r.start as usize..r.end as usize].to_lowercase()).collect();
    for w in ["quillorben", "vask", "dravenol"] {
        assert!(marked.iter().any(|m| m == w), "the passage marks {w}: marks {marked:?}");
    }
    assert!(!p.snippet.starts_with("In the morning"), "the passage is cut around the content words, not the small word");
}

/// A mail holding the three content words and not the small word is a match, in each place.
/// Broken copy (red): in small_words.rs `deciding`, the content rule off (`if content.iter().any(|c| *c) { content } else` -> `if false { content } else`).
#[test]
fn the_small_word_decides_no_match() {
    let (_d, index) = corpus("sa1-decides");
    let got = ids(&hits(&index));
    for id in ["a2-subj-no-small", "b2-text-no-small", "c2-far-no-small"] {
        assert!(got.iter().any(|g| g == id), "{id} holds every content word: a match: {got:?}");
    }
}
