//! UNIT SR1 (the lead's order of 30 Nov 12:1x): the search's order for a query of several plain words, on a small corpus written for it
//! (tests/rank_corpus/mod.rs: invented mails only). Written BEFORE any change of the ranking code: the method is the lead's to choose.
//! The lead runs `cargo test -p search-text --test owner_order 2>&1`.
//!
//! SR2: every order test reads the SCORES the search returns; a tie is a broken pair named "EQUAL" (query.rs:688 breaks a tie by the
//! document address, and the index is written by two workers, each its own segment). SR3: the rules live in ONE module,
//! tests/rank_corpus/rules.rs, read here and by examples/rank_compare.rs.
//! SR3 corpus fix: words meant to stand side by side in a newsletter were two entries inserted at places p and p + 1 of the filler,
//! which left one filler word between them; letter-08 and letter-09 therefore did NOT hold "quarterly review", and c passed with no
//! other hit to beat (the lead's runs on 9cdf0196c and d9d0a9ba3: 3 hits). Each side-by-side pair is now one entry.
//! What each test expects today, by reading the code on c63270497 (query.rs score_for :714-720; none of it run here):
//! - `corpus_is_as_written`: green.
//! - a: RED (short-1, short-4 at 5.0: EQUAL to letter-01..10 and 26..30, below letter-11..18 at 5.17; the lead's run of d9d0a9ba3).
//! - b: RED (name-3, 35.0, above name-1 and name-2, 6.67).
//! - c: RED after the corpus fix: letter-08 and letter-09 hold the phrase in their text (5.0), EQUAL to phrase-3 (5.0).
//! - d: RED (order-1 EQUAL to letter-10 and letter-27); e: RED (small-3 EQUAL to letter-12 and letter-28).
mod common;
mod rank_corpus;
use common::*;
use rank_corpus::rules;
use rank_corpus::*;

/// The ids of a query's hits, best first.
fn order(index: &search_text::TextIndex, q: &str) -> Vec<String> {
    ids(&index.search_ranked(q, rows()).unwrap())
}

/// The hits of a query: (id, score).
fn scored(index: &search_text::TextIndex, q: &str) -> Vec<(String, f64)> {
    index.search_ranked(q, rows()).unwrap().into_iter().map(|h| (h.message_id, h.score)).collect()
}

/// Run `rule` on today's scores for `q`; the broken pairs in the assertion.
fn holds(tag: &str, q: &str, rule: rules::Rule) {
    let (_dir, index) = corpus(tag);
    let got = scored(&index, q);
    let bad = rule(&got);
    assert!(bad.is_empty(), "query {q:?}: the rule is broken ({} pairs): {bad:?}; the hits: {got:?}", bad.len());
}

#[test]
fn corpus_is_as_written() {
    assert!(filler_is_clean(), "a filler word holds a typed word");
    let (_dir, index) = corpus("sr1-corpus");
    let got = order(&index, MAIN);
    // every short mail and every newsletter matches the main query (none is lost by SA1's inside rule: only "new" is inside in 23..25);
    // SR7e (the lead's run of 0f6a94673: "left: 44 right: 40"): since SR7b a search of three typed words or more admits a mail lacking
    // one, so the four short mails of rule g (LACK) match too, and nothing else
    for id in SHORT.iter().chain(LACK).map(|s| s.to_string()).chain(letters()) {
        assert!(got.contains(&id), "{id} does not match {MAIN:?}; matches: {got:?}");
    }
    assert_eq!(got.len(), SHORT.len() + LACK.len() + letters().len(), "only the short mails, the four lacking a word and the newsletters match {MAIN:?}: {got:?}");
}

#[test]
fn a_short_mails_about_the_subject_before_every_newsletter() {
    holds("sr1-main", MAIN, rules::a_short_before_letters);
}

/// The lead's correction of 30 Nov 12:4x: a mail FROM the person comes first.
#[test]
fn b_two_word_name() {
    holds("sr1-name", NAME, rules::b_sent_first);
}

#[test]
fn c_quoted_phrase() {
    holds("sr1-phrase", PHRASE, rules::c_phrase);
}

#[test]
fn d_three_words_in_another_order() {
    holds("sr1-order", OTHER_ORDER, rules::d_other_order);
}

#[test]
fn e_small_word_between() {
    holds("sr1-small", SMALL_BETWEEN, rules::e_small_between);
}

/// SR3 (the lead's addition on the forms): a mail holding every typed word whole above every mail holding a typed word only through a
/// longer word. By reading, green today: the whole ones score 5.0 or more, the others 3.0 (a START form, worst tier) or 1.0 (INSIDE).
#[test]
fn f_whole_words_before_forms() {
    holds("sr3-forms", MAIN, rules::f_whole_before_forms);
}

/// SR5: a short mail about the subject that lacks one typed word above every newsletter (the owner typed a description). By reading,
/// RED today: every typed word is required, so no mail of LACK is listed (four "is not listed").
#[test]
fn g_short_mail_lacking_a_word_before_newsletters() {
    holds("sr5-lack", MAIN, rules::g_lacking_short_before_letters);
}

/// SR7a (the lead's ruling 1): one typed word keeps the strict form order whatever the mails' age and length. By reading, GREEN today:
/// the whole ones score 6 (subject) and 5 (text), the start ones 4 and 3, the inside ones 2 and 1 (score_for, one word).
#[test]
fn h_one_word_strict_form_order() {
    holds("sr7a-one", ONE, rules::h_one_word_strict_forms);
}

/// SR7f: an attachment's name typed as it reads ("receipt-2024-07"): the mail whose attachment holds every typed word, the small "07"
/// included, above the newer mails whose attachment holds the others. By reading, RED on 6433f40d1 ("07" decided nothing and scored
/// nothing: the three tied, the newest first) and GREEN since SR7f (the small words score).
#[test]
fn i_attachment_name_as_typed() {
    holds("sr7f-attach", ATTACHED, rules::i_attachment_name_as_typed);
}

/// SR7g (the lead's ruling 8): a function word of the lists typed beside the content words changes nothing: the same mails, order and
/// scores with it and without it, in English ("from") and in French ("de"). By reading RED on a117df452 (the function word scored: the
/// mails holding "from" or "de" in a subject or text gained), GREEN since SR7g.
#[test]
fn j_a_function_word_changes_nothing() {
    let (_dir, index) = corpus("sr7g-function");
    let mut bad = Vec::new();
    for (with, without) in J_PAIRS {
        let (a, b) = (scored(&index, with), scored(&index, without));
        assert!(!b.is_empty(), "{without:?} matches the j mails");
        bad.extend(rules::j_same(&a, &b).into_iter().map(|x| format!("{with:?}: {x}")));
    }
    assert!(bad.is_empty(), "a function word changed the answer ({} differences): {bad:?}", bad.len());
}
