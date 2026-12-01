//! UNIT SR2 (the lead's order of 30 Nov 12:4x), THE SPEED: where the time of today's search goes on an invented index of 42,000 mails
//! with bodies of mixed length (six in ten short, three in ten of about 60 to 100 words, one in ten a long newsletter of about 2,000
//! words holding the owner's five words far apart, with "news", "newsletter", "renewal<n>" and "p<n>review" around them), for the owner's
//! five-word shape and three shorter queries. NO line of the product changes.
//! What an example can time: only the crate's public calls (`search_ranked_paged`). The stages are read from four timings per query:
//! - cold: the first search of the query's words in the process (the words' forms are walked; forms_cache.rs keeps them after);
//! - warm, limit 1: the forms kept; the matching, the places (two words or more), the order, and ONE hit's evidence;
//! - warm, the first page out (SEARCH_FIRST_PAGE hits with their evidence) and the whole list (SEARCH_RANKED_MAX at most).
//! Derived: the walk of the forms = cold whole - warm whole; the evidence of the first page = first page - limit 1; the evidence after
//! the first page = whole - first page. The matching and the places cannot be told apart from outside: src/rank_split_tests.rs times
//! them through the private functions (100,000 mails, its own two queries); running it on this shape needs a line in src (not granted).
//! Usage: `cargo run -p search-text --example rank_speed 2>&1` (debug) and `cargo run -p search-text --release --example rank_speed 2>&1`.
//! The index is built in a temp folder and removed at the end.
#[path = "../tests/common/mod.rs"]
mod common;
#[path = "../tests/mail_corpus/methods.rs"]
mod methods;

use search_text::{SearchHit, TextIndex};
use std::sync::Arc;
use std::time::{Duration, Instant};

const MESSAGES: u64 = 42_000;
const RUNS: usize = 11;
const QUERIES: [&str; 4] = ["consulting firm client new project", "invoice", "budget review", "marta vellani"];

fn build(path: &std::path::Path) {
    let mut conn = rusqlite::Connection::open(path).unwrap();
    conn.pragma_update(None, "journal_mode", "OFF").unwrap();
    conn.pragma_update(None, "synchronous", "OFF").unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    tx.execute_batch(&format!(
        r#"INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
             VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0);
           WITH RECURSIVE s(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {m} / 4 - 1)
           INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || n, 'acc-a', 'Notice', '[]', 1700000000000 + n * 240000 FROM s;
           WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {m} - 1)
           INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
           SELECT 'm' || i, 't' || (i / 4), 'acc-a',
                  CASE WHEN i % 400 = 7 THEN 'Marta Vellani' ELSE 'Sender ' || (i % 997) END,
                  CASE WHEN i % 400 = 7 THEN 'marta.vellani@ext.test' ELSE 'sender' || (i % 997) || '@ext.test' END,
                  '["owner@example.test"]',
                  CASE WHEN i % 30 = 0 THEN 'Invoice ' || i WHEN i % 25 = 1 THEN 'Budget review ' || (i % 12) ELSE 'Notice ' || (i % 31) END,
                  'Preview',
                  CASE
                    WHEN i % 10 = 9 THEN 'Weekly news, issue ' || i || '. '
                      || replace(hex(zeroblob(100)), '00', 'the consulting market and the harbor w' || (i % 40000) || ' notes ')
                      || 'A firm view. '
                      || replace(hex(zeroblob(100)), '00', 'renewal' || (i % 3000) || ' items in the newsletter ')
                      || 'Client corner. '
                      || replace(hex(zeroblob(100)), '00', 'budget lines and p' || (i % 5000) || 'review ')
                      || 'New this week. '
                      || replace(hex(zeroblob(100)), '00', 'more of w' || ((i * 7) % 40000) || ' and the season ')
                      || 'Project desk: the review of the invoice terms. End.'
                    WHEN i % 500 = 3 THEN 'Our consulting firm has a new client; the project starts next week. Marta Vellani leads it.'
                    WHEN i % 10 >= 6 THEN 'A note about w' || (i % 40000) || ' and the news of w' || ((i * 3) % 40000) || '. '
                      || replace(hex(zeroblob(15)), '00', 'the group asked about w' || ((i * 11) % 40000) || ' and the plans ') || 'Thanks.'
                    ELSE 'Short note ' || (i % 1009) || ' about w' || ((i * 13) % 40000) || '.'
                  END,
                  1700000000000 + i * 60000, 1, 0, 'INBOX' FROM s;"#,
        m = MESSAGES
    ))
    .unwrap();
    tx.commit().unwrap();
}

fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1000.0
}

fn median(mut v: Vec<f64>) -> f64 {
    v.sort_by(|a, b| a.total_cmp(b));
    v[v.len() / 2]
}

/// One search as the engine calls it: (the first page out in ms, NaN when the whole list is not longer than the page; the whole list
/// in ms; the hits).
fn timed(index: &TextIndex, q: &str, limit: usize, page: usize) -> (f64, f64, usize) {
    let t = Instant::now();
    let mut first = f64::NAN;
    let hits = index.search_ranked_paged(q, limit, page, &mut |_: &[SearchHit]| first = ms(t)).unwrap();
    (first, ms(t), hits.len())
}

fn main() {
    let profile = if cfg!(debug_assertions) { "debug" } else { "release" };
    let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let dir = std::env::temp_dir().join(format!("whoosh-rank-speed-{}-{nanos}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let db = dir.join("whoosh.db");
    let t = Instant::now();
    build(&db);
    println!("build ({profile}): {MESSAGES} mails written in {:.1} s", t.elapsed().as_secs_f64());
    let store = Arc::new(store::Store::open(&db).unwrap());
    let t = Instant::now();
    let index = TextIndex::open(&store, &dir.join("text-index")).unwrap();
    println!("index built in {:.1} s, documents {}", t.elapsed().as_secs_f64(), index.documents());
    let mut waited = 0;
    while (index.busy() || index.pending() > 0) && waited < 600 {
        std::thread::sleep(Duration::from_millis(100));
        waited += 1;
    }
    let limit = common::constant("SEARCH_RANKED_MAX") as usize;
    let page = search_text::limits::SEARCH_FIRST_PAGE;
    println!("limit {limit}, first page {page}, {RUNS} warm runs per timing, medians in ms");
    for q in QUERIES {
        let (cold_first, cold_whole, hits) = timed(&index, q, limit, page);
        let (mut one, mut first, mut whole) = (Vec::new(), Vec::new(), Vec::new());
        for _ in 0..RUNS {
            one.push(timed(&index, q, 1, 1).1);
            let (f, w, _) = timed(&index, q, limit, page);
            first.push(f);
            whole.push(w);
        }
        let (one, first, whole) = (median(one), median(first), median(whole));
        println!("query {q:?}: {hits} hits");
        println!("  cold (the forms walked): first page {cold_first:.1}, whole list {cold_whole:.1}");
        println!("  warm (the forms kept): limit 1 (matching, places, order, one hit's evidence) {one:.1}; first page {first:.1}; whole list {whole:.1}");
        println!("  derived: walk of the forms {:.1}; evidence of the first page {:.1}; evidence after the first page {:.1}",
                 cold_whole - whole, first - one, whole - first);
    }
    cost(&index, &dir.join("text-index"), QUERIES[0], limit);
    drop(index);
    drop(store);
    match std::fs::remove_dir_all(&dir) {
        Ok(()) => println!("temp folder removed"),
        Err(e) => println!("temp folder NOT removed: {} ({e})", dir.display()),
    }
}

/// SR5 D, THE COST of the candidates T3, T4plain and C1 on the owner's five-word search (methods.rs, read through the read-only view of
/// this same index): medians of RUNS runs in ms of
/// - reading the counts each needs (`word`: whole, start, near and inside forms with frequencies and positions; C1 weighs inside forms
///   0, so its read without them is timed too, `word_with(.., false)`);
/// - building the pool: every typed word found in a form (T3), or all but one (T4plain, C1), from those counts in one pass; and, as the
///   comparison example builds it, the product's search with each typed word left out (five searches cut at SEARCH_RANKED_MAX);
/// - scoring and sorting every mail of the pool (`rank`).
/// The counts' pool is not the product's match: it reads four fields (not the recipients) and has no SA1 inside rule.
fn cost(index: &TextIndex, folder: &std::path::Path, q: &str, limit: usize) {
    use methods::{Cand, Doc, Item};
    use std::collections::HashMap;
    let v = methods::open_view(folder).unwrap_or_else(|c| panic!("the index does not open read only: code {c}"));
    let scoring = methods::scoring_words(q);
    let typed = methods::bare_words(q);
    let (mut t_counts, mut t_counts_no_inside, mut t_pool_all, mut t_pool_soft, mut t_pool_product) = (Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new());
    let (mut t_t3, mut t_t4, mut t_c1) = (Vec::new(), Vec::new(), Vec::new());
    let (mut n_all, mut n_soft, mut n_product) = (0usize, 0usize, 0usize);
    for _ in 0..RUNS {
        let t = Instant::now();
        let words: Vec<methods::Word> = scoring.iter().map(|w| methods::word(&v, w)).collect();
        t_counts.push(ms(t));
        let t = Instant::now();
        let lean: Vec<methods::Word> = scoring.iter().map(|w| methods::word_with(&v, w, false)).collect();
        t_counts_no_inside.push(ms(t));
        drop(lean);
        let pool = |soft: bool| -> Vec<Item> {
            let mut held: HashMap<Doc, usize> = HashMap::new();
            for w in &words {
                for d in w.occ.keys() {
                    *held.entry(*d).or_default() += 1;
                }
            }
            held.into_iter()
                .filter(|(_, n)| *n == words.len() || (soft && *n + 1 == words.len()))
                .map(|(d, n)| Item { doc: d, holds_all: n == words.len(), today: 0.0, group: 0, age: v.rowid_rank(d) as f64 / 10.0,
                                     when: v.rowid.get(&d).copied().unwrap_or(0) as f64 })
                .collect()
        };
        let t = Instant::now();
        let all = pool(false);
        t_pool_all.push(ms(t));
        let t = Instant::now();
        let soft = pool(true);
        t_pool_soft.push(ms(t));
        let t = Instant::now();
        let mut product = std::collections::HashSet::new();
        for i in 0..typed.len() {
            let sub: Vec<&str> = typed.iter().enumerate().filter(|(j, _)| *j != i).map(|(_, w)| w.as_str()).collect();
            product.extend(index.search_ranked(&sub.join(" "), limit).unwrap().into_iter().map(|h| h.message_id));
        }
        t_pool_product.push(ms(t));
        (n_all, n_soft, n_product) = (all.len(), soft.len(), product.len());
        let t = Instant::now();
        let _ = methods::rank(&v, &words, typed.len(), &all, Cand::All(methods::T3));
        t_t3.push(ms(t));
        let t = Instant::now();
        let _ = methods::rank(&v, &words, typed.len(), &soft, Cand::Soft);
        t_t4.push(ms(t));
        let t = Instant::now();
        let _ = methods::rank(&v, &words, typed.len(), &soft, Cand::Combined(methods::C1P, false));
        t_c1.push(ms(t));
    }
    println!("SR5 cost, query {q:?} ({RUNS} runs, medians in ms):");
    println!("  counts (whole, start, near, inside) {:.2}; counts without the inside forms {:.2}", median(t_counts), median(t_counts_no_inside));
    println!("  pool of every typed word {:.2} ({n_all} mails); pool of all but one {:.2} ({n_soft} mails); the product's five searches with one word left out {:.2} ({n_product} mails, each cut at {limit})",
             median(t_pool_all), median(t_pool_soft), median(t_pool_product));
    println!("  score and sort: T3 {:.2} ({n_all} mails); T4plain {:.2} ({n_soft}); C1 {:.2} ({n_soft})", median(t_t3), median(t_t4), median(t_c1));
}
