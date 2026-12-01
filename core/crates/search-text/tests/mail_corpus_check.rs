//! UNIT SR2: the wider corpus (tests/mail_corpus/mod.rs) is as written, before any method is compared on it. Not a test of the order.
//! The lead runs `cargo test -p search-text --test mail_corpus_check 2>&1`; expected by reading: 3 passed (SR7c: the third renamed, every expected mail a match).
mod common;
mod mail_corpus;
use common::*;
use mail_corpus::*;

#[test]
fn the_corpus_holds_about_300_mails_and_31_queries_with_known_ids() {
    let all = mails();
    assert!((280..=330).contains(&all.len()), "mails: {}", all.len());
    let mut seen = std::collections::HashSet::new();
    for m in &all {
        assert!(seen.insert(m.id.clone()), "{} twice", m.id);
    }
    let qs = queries(&all);
    assert_eq!(qs.len(), 31, "queries");
    for q in &qs {
        for w in &q.want {
            assert!(seen.contains(w), "query {:?} expects {w}, which is not in the corpus", q.text);
        }
    }
    let span = all.last().unwrap().day - all.first().unwrap().day;
    assert!(span >= 700, "the corpus spans {span} days");
}

#[test]
fn no_filler_word_holds_a_typed_word() {
    let all = mails();
    let typed = typed_words(&queries(&all));
    for f in FILLER {
        for t in &typed {
            assert!(!f.contains(t.as_str()), "the filler word {f} holds the typed word {t}");
        }
    }
}

/// SR7c (the lead's ruling 5 of 30 Nov): every query's expected mails are matches of today's search, the one lacking a typed word
/// included (bram-702 for "lease apartment deposit return": since SR7b a search of three typed words or more admits a mail lacking
/// one). Before SR7c: every typed word was required, and bram-702 had to be NO match.
#[test]
fn every_expected_mail_matches_today() {
    let (_dir, index, all) = corpus("sr2-check");
    for q in queries(&all) {
        let got = ids(&index.search_ranked(q.text, rows()).unwrap());
        for w in &q.want {
            assert!(got.contains(w), "query {:?}: {w} is not a match today; matches: {got:?}", q.text);
        }
    }
}
