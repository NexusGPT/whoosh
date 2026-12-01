//! unit SA1 ruling 6: the time of the owner's two searches on a made mailbox of 40,000 mails whose word lists hold 320,000 distinct
//! made words (over the ruling's 300,000): a 6-letter word, and the four-word query (a 10-letter noun, a 4-letter noun, "in", an
//! 8-letter city, in made-up words). COLD is the first search of the process on the index (no form of any typed word kept yet:
//! the forms' map of src/forms_cache.rs is empty); the disk cache of the machine is not emptied. WARM is each later run of the same
//! search. Prints every time; FAILS when a warm run takes over 100 ms (the owner's bar, "no pass over 100 ms"). Ignored: the lead
//! runs `cargo test -p search-text --test words_speed -- --ignored --nocapture`. Built into a temp folder, never committed.
mod common;
use common::*;
use rusqlite::Connection;
use search_text::TextIndex;
use std::sync::Arc;
use std::time::Instant;

const MESSAGES: u64 = 40_000;
/// Distinct made words per mail ("zq0" .. "zq319999"): 320,000 in the body's word list.
const WORDS_PER_MAIL: u64 = 8;
const WARM_RUNS: usize = 11;
const WARM_MAX_MS: f64 = 100.0;
const SIX: &str = "talvor";
const FOUR: &str = "Quillorben vask in Dravenol";

fn build(path: &std::path::Path) {
    let mut conn = Connection::open(path).unwrap();
    conn.pragma_update(None, "journal_mode", "OFF").unwrap();
    conn.pragma_update(None, "synchronous", "OFF").unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    // every mail: 8 words of its own, filler, and on some mails the searched words: "talvor" on every 1,000th (40 mails), the four
    // words together in the text on every 2,000th (20 mails), scattered on every 2,000th + 7 (20), and "vask" inside a longer word
    // ("prevaskor<n>") on every 50th (800 distinct words that hold it)
    let words: Vec<String> = (0..WORDS_PER_MAIL).map(|k| format!("'zq' || (i * {WORDS_PER_MAIL} + {k})")).collect();
    tx.execute_batch(&format!(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0);
         WITH RECURSIVE s(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {m} - 1)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || n, 'acc-a', 'Notice', '[]', 1700000000000 + n * 1000 FROM s;
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {m} - 1)
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
         SELECT 'm' || i, 't' || i, 'acc-a', 'Sender', 'sender@ext.test', '[\"owner@example.test\"]', 'Notice', 'Preview',
                {w} || ' filler text for the body'
                || CASE WHEN i % 1000 = 0 THEN ' talvor' ELSE '' END
                || CASE WHEN i % 2000 = 0 THEN ' quillorben vask in dravenol' ELSE '' END
                || CASE WHEN i % 2000 = 7 THEN ' quillorben then one two three four five six seven eight nine ten vask more words later dravenol' ELSE '' END
                || CASE WHEN i % 50 = 0 THEN ' prevaskor' || i ELSE '' END,
                1700000000000 + i * 1000, 1, 0, 'INBOX' FROM s;",
        m = MESSAGES, w = words.join(" || ' ' || ")
    ))
    .unwrap();
    tx.commit().unwrap();
}

fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1000.0
}

#[test]
#[ignore]
fn a_six_letter_word_and_the_four_word_query_answer_warm_under_100_ms() {
    let dir = TempDir::new("words-speed");
    let t = Instant::now();
    build(&dir.db());
    println!("fixture: {MESSAGES} mails, {} made words, built in {:.1}s", MESSAGES * WORDS_PER_MAIL, t.elapsed().as_secs_f64());
    let store = Arc::new(store::Store::open(&dir.db()).unwrap());
    let t = Instant::now();
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    println!("index built in {:.1}s, {} documents", t.elapsed().as_secs_f64(), index.documents());
    assert_eq!(index.documents(), MESSAGES, "every mail indexed");
    let rows = constant("SEARCH_RANKED_MAX") as usize;
    let mut over = Vec::new();
    for q in [SIX, FOUR] {
        let label = if q == SIX { "6-letter word" } else { "four-word query" };
        let t = Instant::now();
        let found = index.search_ranked(q, rows).unwrap().len();
        let cold = ms(t);
        let mut warm = Vec::new();
        for _ in 0..WARM_RUNS {
            let t = Instant::now();
            let again = index.search_ranked(q, rows).unwrap().len();
            warm.push(ms(t));
            assert_eq!(again, found, "{label}: the same matches warm and cold");
        }
        let mut sorted = warm.clone();
        sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let (median, max) = (sorted[sorted.len() / 2], sorted[sorted.len() - 1]);
        println!("{label}: {found} matches; cold {cold:.2} ms; warm {WARM_RUNS} runs median {median:.2} ms max {max:.2} ms; every warm run {warm:.2?}");
        assert!(found > 0, "{label}: the made mailbox holds its words");
        if max > WARM_MAX_MS {
            over.push(format!("{label}: warm max {max:.2} ms"));
        }
    }
    assert!(over.is_empty(), "over {WARM_MAX_MS} ms warm: {over:?}");
}
