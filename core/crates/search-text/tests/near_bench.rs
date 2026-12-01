//! near-words (unit T1.5): the cost of the near rule on a made index of 400,000 distinct words and 1,000,000 mails (the size of
//! million.rs). The time of a query whose word has no form, with the near rule and without it (`search_ranked_without_near`), printed;
//! the near walk is the walk the "holds it" rule already makes (no second pass over the word list). Ignored: the lead runs it with
//! `cargo test -p search-text --release --test near_bench -- --ignored --nocapture`. Built here into a temp folder, never committed.
mod common;
use common::*;
use rusqlite::Connection;
use search_text::TextIndex;
use std::sync::Arc;
use std::time::Instant;

const MESSAGES: u64 = 1_000_000;
const WORDS: u64 = 400_000;
const RUNS: usize = 21;

fn build(path: &std::path::Path) {
    let mut conn = Connection::open(path).unwrap();
    conn.pragma_update(None, "journal_mode", "OFF").unwrap();
    conn.pragma_update(None, "synchronous", "OFF").unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    // every mail: one of WORDS made words ("word0" .. "word399999") and the same filler; the subject, sender and recipient shared
    tx.execute_batch(&format!(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0);
         WITH RECURSIVE s(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {m} / 4 - 1)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || n, 'acc-a', 'Notice', '[]', 1700000000000 + n * 4000 FROM s;
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {m} - 1)
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
         SELECT 'm' || i, 't' || (i / 4), 'acc-a', 'Sender', 'sender@ext.test', '[\"owner@example.test\"]', 'Notice', 'Preview',
                'word' || (i % {w}) || ' filler text for the body', 1700000000000 + i * 1000, 1, 0, 'INBOX' FROM s;",
        m = MESSAGES, w = WORDS
    ))
    .unwrap();
    tx.commit().unwrap();
}

fn median(mut ms: Vec<f64>) -> f64 {
    ms.sort_by(|a, b| a.partial_cmp(b).unwrap());
    ms[ms.len() / 2]
}

#[test]
#[ignore]
fn the_near_rule_costs_on_400000_words_and_1000000_mails() {
    let dir = TempDir::new("near-bench");
    let t = Instant::now();
    build(&dir.db());
    println!("fixture: {MESSAGES} messages, {WORDS} made words, built in {:.1}s", t.elapsed().as_secs_f64());
    let store = Arc::new(store::Store::open(&dir.db()).unwrap());
    let t = Instant::now();
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    println!("index built in {:.1}s", t.elapsed().as_secs_f64());
    let rows = constant("SEARCH_RANKED_MAX") as usize;
    // "wurd12345": no word is it, starts with it or holds it; "word12345" is one letter away
    let typed = "wurd12345";
    let (mut with, mut without) = (Vec::new(), Vec::new());
    let mut found = 0;
    for _ in 0..RUNS {
        let t = Instant::now();
        found = index.search_ranked(typed, rows).unwrap().len();
        with.push(t.elapsed().as_secs_f64() * 1000.0);
        let t = Instant::now();
        let none = index.search_ranked_without_near(typed, rows).unwrap().len();
        without.push(t.elapsed().as_secs_f64() * 1000.0);
        assert_eq!(none, 0, "without the near rule the word has no mail");
    }
    println!("near rule: a word with no form, {RUNS} runs: with {:.2} ms median (max {:.2}), without {:.2} ms median (max {:.2}); mails found with it {found}",
             median(with.clone()), with.iter().cloned().fold(0.0, f64::max), median(without.clone()), without.iter().cloned().fold(0.0, f64::max));
    // not asserted: the near walk shares SUBSTRING_SCAN_MAX with the "holds it" walk; on many segments it may stop before the near word (said in the notes)
}
