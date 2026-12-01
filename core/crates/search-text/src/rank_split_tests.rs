//! search-rank (unit T2.3): where the time of one ranked search goes, before any change of the order or of the lists. A made index of
//! 100,000 mails; the query "budget review" (and, the owner's shape, "budget rev" over long texts) is held by 2,000 of them, so the ranked list is SEARCH_RANKED_MAX (1,000) hits. Each step of
//! `run_ranked_near` is timed on its own, through the same private functions the search calls, in the same order: the walk of the word
//! lists (`forms_of`), the postings (`docs_of`, `meet`, the sort), and the evidence (the stored id, `facts_of` from the store, `evidence`)
//! for every ranked hit; then the evidence of the first SEARCH_FIRST_PAGE hits alone. On the code's commit (T2.1) also the positions pass
//! (`together`: the typed words' own and start forms in the subject and the body, with positions, the matched mails only). Medians of RUNS runs, printed in ms; nothing is
//! asserted (a measure for the lead's ruling T2.3). Ignored: the lead runs it with
//! `cargo test -p search-text --release --lib rank_split -- --ignored --nocapture`. Built into a temp folder, never committed.
use super::*;
use rusqlite::Connection;
use std::sync::Arc;
use std::time::Instant;

const MESSAGES: u64 = 100_000;
/// One mail in this many holds both words of the query (2,000 of 100,000).
const HOLDERS_EVERY: u64 = 50;
const RUNS: usize = 11;
/// The first page the ruling names (SEARCH_FIRST_PAGE, docs/CONSTANTS.md); read from the ledger when its row is there.
const FIRST_PAGE_DEFAULT: usize = 30;

fn ledger(name: &str) -> Option<u64> {
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../docs/CONSTANTS.md");
    let text = std::fs::read_to_string(path).ok()?;
    let line = text.lines().find(|l| l.trim_start().starts_with(&format!("| {name} |")))?;
    line.split('|').nth(2)?.trim().replace(',', "").split_whitespace().next()?.parse().ok()
}

/// The two shapes: `long` false, the made digests of the first run (a sentence each); `long` true, the owner's shape (unit T2.3, the
/// lead's addition): the holders' texts are long (about 26,000 characters), and the other mails hold a word that starts with the last
/// typed letters ("reviews") and one of 5,000 words that hold them inside ("prev<n>ious"), so the walk and the evidence both meet
/// his query's shape: a word, then a half-typed word of three letters.
fn build(path: &std::path::Path, long: bool) {
    let mut conn = Connection::open(path).unwrap();
    conn.pragma_update(None, "journal_mode", "OFF").unwrap();
    conn.pragma_update(None, "synchronous", "OFF").unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    // every mail a body of filler; one in HOLDERS_EVERY holds "budget" and "review" far apart, as a long digest does
    tx.execute_batch(&format!(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0);
         WITH RECURSIVE s(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {m} / 4 - 1)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || n, 'acc-a', 'Notice', '[]', 1700000000000 + n * 4000 FROM s;
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {m} - 1)
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
         SELECT 'm' || i, 't' || (i / 4), 'acc-a', 'Sender ' || (i % 997), 'sender' || (i % 997) || '@ext.test', '[\"owner@example.test\"]', 'Notice ' || (i % 31), 'Preview',
                CASE WHEN {long} = 0 AND i % {h} = 0
                  THEN 'The budget line of the week, then a long run of filler text about the office and the team and the plans and the dates, and at the end the review of it all.'
                  WHEN {long} = 0 THEN 'Filler text about the office and the team, number ' || (i % 1009) || '.'
                  WHEN i % {h} = 0
                  THEN 'The budget of the week. ' || replace(hex(zeroblob(600)), '00', 'and the review of the previous revenue line ') || 'End.'
                  ELSE 'Filler about prev' || (i % 5000) || 'ious and the reviews, number ' || (i % 1009) || '.' END,
                1700000000000 + i * 1000, 1, 0, 'INBOX' FROM s;",
        m = MESSAGES, h = HOLDERS_EVERY, long = u8::from(long)
    ))
    .unwrap();
    tx.commit().unwrap();
}

fn median(mut ms: Vec<f64>) -> f64 {
    ms.sort_by(|a, b| a.partial_cmp(b).unwrap());
    ms[ms.len() / 2]
}

fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1000.0
}

#[test]
#[ignore]
fn rank_split_of_one_search_with_1000_hits_on_100000_mails() {
    split(false, "budget review");
}

/// The lead's addition: the owner's shape, a word then a half-typed word of three letters, over long texts.
#[test]
#[ignore]
fn rank_split_owners_shape_a_half_typed_word_over_long_texts() {
    split(true, "budget rev");
}

fn split(long: bool, query: &str) {
    let dir = std::env::temp_dir().join(format!("whoosh-rank-split-{}-{}-{}", std::process::id(), next_dir(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let db = dir.join("whoosh.db");
    let t = Instant::now();
    build(&db, long);
    println!("fixture: {MESSAGES} messages, {} hold the query, long texts {long}, built in {:.1}s", MESSAGES / HOLDERS_EVERY, t.elapsed().as_secs_f64());
    let store = Arc::new(store::Store::open(&db).unwrap());
    let t = Instant::now();
    let index = crate::TextIndex::open(&store, &dir.join("text-index")).unwrap();
    println!("index built in {:.1}s", t.elapsed().as_secs_f64());
    let (idx, fields, reader) = (&index.shared.index, &index.shared.fields, &index.shared.reader);
    let conn = Connection::open(&db).unwrap();
    let facts_of = |id: &str, with_text: bool| crate::source::hit_facts(&conn, id, with_text).ok().flatten();
    let limit = ledger("SEARCH_RANKED_MAX").unwrap_or(1000) as usize;
    let first_page = ledger("SEARCH_FIRST_PAGE").map(|v| v as usize).unwrap_or(FIRST_PAGE_DEFAULT);
    let (mut walk, mut postings, mut places, mut evid, mut first, mut whole) = (Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new());
    let mut listed = 0;
    for _ in 0..RUNS {
        let all = Instant::now();
        let searcher = reader.searcher();
        // the walk of the word lists
        let t = Instant::now();
        let mut forms = Vec::new();
        let mut typed: Vec<(String, bool)> = Vec::new();
        for (word, _, _) in words_of(idx, query) {
            forms.push(forms_of(&searcher, fields, &word, true).unwrap());
            typed.push((word.clone(), is_wide(&word)));
        }
        walk.push(ms(t));
        // the postings, the meeting and the sort
        let t = Instant::now();
        let mut matched: Option<Found> = None;
        for f in &forms {
            meet(docs_of(&searcher, fields, f).unwrap(), &mut matched);
        }
        let matched = matched.unwrap_or_default();
        postings.push(ms(t));
        // unit T2.1 (the code's commit): the positions of the typed words' own and start forms in the subject and the body
        let t = Instant::now();
        let bare: Vec<Vec<Located>> = forms.into_iter().map(|f| f.into_iter().filter(|l| l.tier <= START).collect()).collect();
        let _groups = together(&searcher, fields, &bare, &matched).unwrap();
        places.push(ms(t));
        let mut ranked: Vec<((u32, u32), ((u8, u8), u8))> = matched.into_iter().collect();
        ranked.sort_by(|a, b| (a.1).0.cmp(&(b.1).0).then(b.0.cmp(&a.0)));
        ranked.truncate(limit);
        // the evidence of every ranked hit, timed at the first page and at the end
        let body_bit: u8 = 1u8 << fields.searchable().iter().position(|f| *f == fields.body).unwrap_or(0);
        let t = Instant::now();
        let mut n = 0;
        for (i, ((seg, doc), (_, bits))) in ranked.iter().enumerate() {
            let stored: tantivy::TantivyDocument = searcher.doc(tantivy::DocAddress::new(*seg, *doc)).unwrap();
            let Some(id) = crate::engine::text_of(&stored, fields.id) else { continue };
            let Some(facts) = facts_of(&id, bits & body_bit != 0) else { continue };
            let _ = evidence(idx, &typed, &facts);
            n += 1;
            if i + 1 == first_page {
                first.push(ms(t));
            }
        }
        evid.push(ms(t));
        whole.push(ms(all));
        listed = n;
    }
    println!("query {query:?}: {listed} hits listed (limit {limit}), {RUNS} runs, medians in ms:");
    println!("  walk of the word lists {:.2}; postings and meeting {:.2}; positions for (a) and (b) {:.2}; evidence of every hit {:.2}; whole {:.2}",
             median(walk), median(postings), median(places), median(evid), median(whole));
    println!("  evidence of the first {first_page} hits {:.2}", if first.is_empty() { f64::NAN } else { median(first) });
    // the search as the engine calls it (T2.3, the code's commit): the time until the first page is handed, and the whole list's
    let (mut to_page, mut to_whole) = (Vec::new(), Vec::new());
    for _ in 0..RUNS {
        let t = Instant::now();
        let at = std::cell::Cell::new(f64::NAN);
        let mut on_first = |_: &[SearchHit]| at.set(ms(t));
        let whole = run_ranked_paged(idx, fields, reader, query, limit, &facts_of, true, Some((first_page, &mut on_first as &mut dyn FnMut(&[SearchHit])))).unwrap();
        to_whole.push(ms(t));
        to_page.push(at.get());
        assert!(!whole.is_empty());
    }
    println!("  run_ranked_paged: the first page out at {:.2}, the whole list at {:.2}", median(to_page), median(to_whole));
    let _ = std::fs::remove_dir_all(&dir);
}

// ---- UNIT SR2 (the lead's grant of 30 Nov 12:4x: this test file only): the stage split on 42,000 mails of the speed shape
// (examples/rank_speed.rs: six in ten short, three in ten medium, one in ten a long newsletter of about 2,000 words holding the owner's
// five words far apart among "news", "newsletter", "renewal<n>" and "p<n>review"), the owner's five-word query and three others. Each
// stage runs through the private functions in the order run_ranked_paged (query.rs:600-710) runs them, with SA1's small words and gaps:
// the words' forms (forms_of, kept per index generation), the matching (docs_of, heads, inside-only, meet, SA1's rule), the places
// (together_gaps), the order (score_for, the sort, the cut at SEARCH_RANKED_MAX), the evidence of the first page (the stored id,
// facts_of, evidence_of for SEARCH_FIRST_PAGE hits). Medians of RUNS runs in ms. Before the runs, each typed word's walk of the word
// lists WITHOUT the kept forms (walk_forms, what a first search pays) and the index words it stands for, per tier. Then
// run_ranked_paged itself. No phrase in these queries (a phrase's pass is not timed). Nothing is asserted.
// The lead runs `cargo test -p search-text --release --lib rank_split_sr2 -- --ignored --nocapture 2>&1` (and without --release).
const SR2_MESSAGES: u64 = 42_000;
const SR2_QUERIES: [&str; 4] = ["consulting firm client new project", "invoice", "budget review", "marta vellani"];

/// The speed shape of examples/rank_speed.rs (the same SQL).
fn build_sr2(path: &std::path::Path) {
    let mut conn = Connection::open(path).unwrap();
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
        m = SR2_MESSAGES
    ))
    .unwrap();
    tx.commit().unwrap();
}

#[test]
#[ignore]
fn rank_split_sr2_speed_shape_42000_mails() {
    let profile = if cfg!(debug_assertions) { "debug" } else { "release" };
    let dir = std::env::temp_dir().join(format!("whoosh-rank-sr2-{}-{}-{}", std::process::id(), next_dir(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let db = dir.join("whoosh.db");
    let t = Instant::now();
    build_sr2(&db);
    println!("fixture ({profile}): {SR2_MESSAGES} messages, built in {:.1}s", t.elapsed().as_secs_f64());
    let store = Arc::new(store::Store::open(&db).unwrap());
    let t = Instant::now();
    let index = crate::TextIndex::open(&store, &dir.join("text-index")).unwrap();
    println!("index built in {:.1}s, documents {}", t.elapsed().as_secs_f64(), index.documents());
    let mut waited = 0;
    while (index.busy() || index.pending() > 0) && waited < 600 {
        std::thread::sleep(std::time::Duration::from_millis(100));
        waited += 1;
    }
    let (idx, fields, reader) = (&index.shared.index, &index.shared.fields, &index.shared.reader);
    let conn = Connection::open(&db).unwrap();
    let facts_of = |id: &str, with_text: bool| crate::source::hit_facts(&conn, id, with_text).ok().flatten();
    let limit = ledger("SEARCH_RANKED_MAX").unwrap_or(1000) as usize;
    let first_page = ledger("SEARCH_FIRST_PAGE").map(|v| v as usize).unwrap_or(FIRST_PAGE_DEFAULT);
    println!("limit {limit}, first page {first_page}, {RUNS} runs, medians in ms; segments {}", reader.searcher().segment_readers().len());
    for query in SR2_QUERIES {
        sr2_stages(idx, fields, reader, query, limit, first_page, &facts_of);
    }
    drop(index);
    let _ = std::fs::remove_dir_all(&dir);
}

fn sr2_stages(idx: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, first_page: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>) {
    let searcher = reader.searcher();
    let mut all_words: Vec<String> = Vec::new();
    for (w, _, _) in words_of(idx, text) {
        if !all_words.contains(&w) {
            all_words.push(w);
        }
    }
    let deciding = small_words::deciding(&all_words);
    println!("query {text:?}:");
    // each typed word's walk of the word lists without the kept forms, and the index words it stands for
    for (i, w) in all_words.iter().enumerate() {
        if !deciding[i] {
            println!("  word {w:?}: a small word, not searched");
            continue;
        }
        let t = Instant::now();
        let forms = walk_forms(&searcher, fields, w, true).unwrap();
        let walk = ms(t);
        let mut terms: [std::collections::HashSet<&str>; 4] = Default::default();
        for l in &forms {
            terms[l.tier as usize].insert(l.term.as_str());
        }
        println!("  word {w:?} ({} letters): index words whole {}, start {}, inside {}, near {} ({} entries over segments and fields); walk without the kept forms {walk:.2}",
                 w.chars().count(), terms[0].len(), terms[1].len(), terms[2].len(), terms[3].len(), forms.len());
    }
    let searchable = fields.searchable();
    let head_bits: u8 = searchable.iter().enumerate().filter(|(_, f)| **f == fields.subject || **f == fields.from).fold(0u8, |b, (i, _)| b | (1u8 << i));
    let body_bit: u8 = 1u8 << searchable.iter().position(|f| *f == fields.body).unwrap_or(0);
    let (mut t_forms, mut t_match, mut t_places, mut t_order, mut t_page) = (Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new());
    let (mut matches, mut listed) = (0usize, 0usize);
    for _ in 0..RUNS {
        let searcher = reader.searcher();
        // the words' forms (forms_of: kept after the first run), with SA1's room before each content word
        let t = Instant::now();
        let (mut per_word, mut content, mut gaps, mut since): (Vec<Vec<Located>>, Vec<String>, Vec<u32>, u32) = (Vec::new(), Vec::new(), Vec::new(), 0);
        for (i, w) in all_words.iter().enumerate() {
            if !deciding[i] {
                since += 1;
                continue;
            }
            gaps.push(1 + since);
            since = 0;
            per_word.push(forms_of(&searcher, fields, w, true).unwrap());
            content.push(w.clone());
        }
        t_forms.push(ms(t));
        // the matching
        let t = Instant::now();
        let mut heads: std::collections::HashMap<(u32, u32), u8> = std::collections::HashMap::new();
        let mut inside_only: std::collections::HashMap<(u32, u32), u8> = std::collections::HashMap::new();
        let (mut typed, mut owner, mut bare_forms): (Vec<(String, bool)>, Vec<usize>, Vec<Vec<Located>>) = (Vec::new(), Vec::new(), Vec::new());
        let mut matched: Option<Found> = None;
        for (k, forms) in per_word.iter().enumerate() {
            let found = if forms.is_empty() { Found::new() } else { docs_of(&searcher, fields, forms).unwrap() };
            if forms.first().is_some_and(|l| l.tier == NEAR) {
                for l in forms {
                    if !typed.iter().any(|(t, _)| *t == l.term) {
                        typed.push((l.term.clone(), false));
                        owner.push(bare_forms.len());
                    }
                }
            } else {
                typed.push((content[k].clone(), is_wide(&content[k])));
                owner.push(bare_forms.len());
            }
            for (d, ((tier, _), bits)) in &found {
                if bits & head_bits != 0 {
                    *heads.entry(*d).or_default() += 1;
                }
                if *tier == INSIDE {
                    *inside_only.entry(*d).or_default() += 1;
                }
            }
            bare_forms.push(forms.iter().filter(|l| l.tier <= START).cloned().collect());
            meet(found, &mut matched);
        }
        let mut matched = matched.unwrap_or_default();
        let words = bare_forms.len();
        if words >= 2 {
            matched.retain(|d, _| inside_only.get(d).copied().unwrap_or(0) <= 1);
        }
        matches = matched.len();
        t_match.push(ms(t));
        // the places
        let t = Instant::now();
        let groups = if words >= 2 && bare_forms.iter().all(|f| !f.is_empty()) { together_gaps(&searcher, fields, &bare_forms, &gaps, &matched).unwrap() } else { Groups::new() };
        t_places.push(ms(t));
        // the order
        let t = Instant::now();
        let mut ranked: Vec<((u32, u32), ((u8, u8), u8), f64)> = matched.into_iter()
            .map(|(d, (k, bits))| (d, (k, bits), score_for(words, groups.get(&d).copied().unwrap_or(0), heads.get(&d).copied().unwrap_or(0), k)))
            .collect();
        ranked.sort_by(|a, b| b.2.total_cmp(&a.2).then(b.0.cmp(&a.0)));
        ranked.truncate(limit);
        listed = ranked.len();
        t_order.push(ms(t));
        // the evidence of the first page
        let t = Instant::now();
        for ((seg, doc), (_, bits), _) in ranked.iter().take(first_page) {
            let stored: tantivy::TantivyDocument = searcher.doc(tantivy::DocAddress::new(*seg, *doc)).unwrap();
            let Some(id) = crate::engine::text_of(&stored, fields.id) else { continue };
            let Some(facts) = facts_of(&id, bits & body_bit != 0) else { continue };
            let _ = evidence_of(idx, &typed, &owner, &facts);
        }
        t_page.push(ms(t));
    }
    println!("  matches {matches}, listed {listed}");
    println!("  forms (kept) {:.2}; matching {:.2}; places {:.2}; order {:.2}; evidence of the first page {:.2}",
             median(t_forms), median(t_match), median(t_places), median(t_order), median(t_page));
    let (mut to_page, mut to_whole) = (Vec::new(), Vec::new());
    for _ in 0..RUNS {
        let t = Instant::now();
        let at = std::cell::Cell::new(f64::NAN);
        let mut on_first = |_: &[SearchHit]| at.set(ms(t));
        let _ = run_ranked_paged(idx, fields, reader, text, limit, facts_of, true, Some((first_page, &mut on_first as &mut dyn FnMut(&[SearchHit])))).unwrap();
        to_whole.push(ms(t));
        if !at.get().is_nan() {
            to_page.push(at.get());
        }
    }
    // no page is handed when the whole list is not longer than the page: NaN then
    let page_out = if to_page.is_empty() { f64::NAN } else { median(to_page) };
    println!("  run_ranked_paged: the first page out at {page_out:.2}, the whole list at {:.2}", median(to_whole));
    // SR7b: the two stages of the last run (rank_score.rs), in ms
    println!("  SR7b stages {}", sr7b_line());
}

// ---- UNIT SR4 (the lead's grant of 30 Nov: this test file only): the stage times of today's search on a REAL index, numbers only. The
// index folder (RANK_SPLIT_INDEX) is read through `ReadOnlyDir`, tantivy's own folder reader with every write refused: no lock file, no
// delete, no writer. The product's entry point `TextIndex::open` cannot run on it (lib.rs:116-131: it deletes and rebuilds a folder whose
// schema differs, writes the store's index_manifest, and opens a writer, which takes the writer lock): the test opens the index, its
// fields and a Manual reader itself and calls the same functions `TextIndex::search_ranked_paged` calls (lib.rs:208-214 ->
// query.rs:600). The mail's facts for the evidence come from RANK_SPLIT_DB, opened read-only and immutable (no -wal, no -shm, no lock).
// Nothing prints a typed word, an index word, a name, an address or a mail id: "word 1 (10 letters)". The searches are RANK_SPLIT_QUERIES,
// separated by `|`. Each time line gives the first run alone (cold) and the median of RUNS runs, in ms.
// The lead runs: RANK_SPLIT_INDEX=<folder> RANK_SPLIT_DB=<file> RANK_SPLIT_QUERIES='<a>|<b>' \
//   cargo test -p search-text --release --lib rank_split_sr4 -- --include-ignored --nocapture 2>&1
use tantivy::directory::error::{DeleteError, LockError, OpenReadError, OpenWriteError};
use tantivy::directory::{Directory, DirectoryLock, FileHandle, Lock, MmapDirectory, WatchCallback, WatchHandle, WritePtr};

/// SR4: a folder read through tantivy's MmapDirectory with every write refused. A write, an atomic write, a delete, a sync and the
/// writer's lock are refused (and counted); the readers' lock (META_LOCK, reader/mod.rs:204 of tantivy 0.27) is given with no file
/// (and counted): nothing writes in this folder while a reader opens its segments, so there is nothing to hold off. No watch: the
/// reader is Manual.
#[derive(Clone, Debug)]
struct ReadOnlyDir {
    inner: MmapDirectory,
    refused: Arc<std::sync::atomic::AtomicUsize>,
    locks: Arc<std::sync::atomic::AtomicUsize>,
}

impl ReadOnlyDir {
    fn open(path: &std::path::Path) -> Option<ReadOnlyDir> {
        let inner = MmapDirectory::open(path).ok()?;
        Some(ReadOnlyDir { inner, refused: Arc::default(), locks: Arc::default() })
    }
    fn refused(&self) -> usize {
        self.refused.load(std::sync::atomic::Ordering::SeqCst)
    }
    fn locks(&self) -> usize {
        self.locks.load(std::sync::atomic::Ordering::SeqCst)
    }
    fn refuse(&self) -> std::io::Error {
        self.refused.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        std::io::Error::new(std::io::ErrorKind::PermissionDenied, "SR4: this folder is read only")
    }
}

impl Directory for ReadOnlyDir {
    fn get_file_handle(&self, path: &std::path::Path) -> Result<Arc<dyn FileHandle>, OpenReadError> {
        self.inner.get_file_handle(path)
    }
    fn delete(&self, path: &std::path::Path) -> Result<(), DeleteError> {
        Err(DeleteError::IoError { io_error: Arc::new(self.refuse()), filepath: path.to_path_buf() })
    }
    fn exists(&self, path: &std::path::Path) -> Result<bool, OpenReadError> {
        self.inner.exists(path)
    }
    fn open_write(&self, path: &std::path::Path) -> Result<WritePtr, OpenWriteError> {
        Err(OpenWriteError::IoError { io_error: Arc::new(self.refuse()), filepath: path.to_path_buf() })
    }
    fn atomic_read(&self, path: &std::path::Path) -> Result<Vec<u8>, OpenReadError> {
        self.inner.atomic_read(path)
    }
    fn atomic_write(&self, _path: &std::path::Path, _data: &[u8]) -> std::io::Result<()> {
        Err(self.refuse())
    }
    fn sync_directory(&self) -> std::io::Result<()> {
        Err(self.refuse())
    }
    fn acquire_lock(&self, lock: &Lock) -> Result<DirectoryLock, LockError> {
        if lock.filepath == tantivy::directory::INDEX_WRITER_LOCK.filepath {
            return Err(LockError::IoError(Arc::new(self.refuse())));
        }
        self.locks.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        Ok(DirectoryLock::from(Box::new(())))
    }
    fn watch(&self, _callback: WatchCallback) -> tantivy::Result<WatchHandle> {
        Ok(WatchHandle::empty())
    }
}

/// SR4: each file of the folder (tantivy writes no sub-folder) and of the database (with its -wal, -shm and -journal when there) by
/// path, size and change time, sorted: the before and after of a run.
fn sr4_snapshot(folder: &std::path::Path, db: Option<&std::path::Path>) -> Vec<(String, u64, Option<std::time::SystemTime>)> {
    let mut paths: Vec<std::path::PathBuf> = std::fs::read_dir(folder).map(|rd| rd.flatten().map(|e| e.path()).collect()).unwrap_or_default();
    if let Some(db) = db {
        for suffix in ["", "-wal", "-shm", "-journal"] {
            paths.push(std::path::PathBuf::from(format!("{}{suffix}", db.display())));
        }
    }
    paths.sort();
    paths.iter().filter_map(|p| std::fs::metadata(p).ok().map(|m| (p.to_string_lossy().to_string(), m.len(), m.modified().ok()))).collect()
}

/// SR4: the fields by their names in the index's own schema, and what the search needs of them: every field of this build, the
/// positions of the subject and the body (the places, query.rs:736) and the stored id (the evidence, query.rs:696). Err: ONE code line
/// naming what is absent.
fn sr4_fields(schema: &tantivy::schema::Schema) -> Result<Fields, String> {
    let names = ["id", "rowid", "stamp", "subject", "from", "to", "body", "attachments"];
    let got: Vec<Option<Field>> = names.iter().map(|n| schema.get_field(n).ok()).collect();
    let mut absent: Vec<String> = names.iter().zip(&got).filter(|(_, f)| f.is_none()).map(|(n, _)| format!("field {n}")).collect();
    if !absent.is_empty() {
        return Err(format!("SR4 ABSENT: {}", absent.join(", ")));
    }
    let f: Vec<Field> = got.into_iter().flatten().collect();
    let fields = Fields { id: f[0], rowid: f[1], stamp: f[2], subject: f[3], from: f[4], to: f[5], body: f[6], attachments: f[7] };
    for (name, field) in [("subject", fields.subject), ("body", fields.body)] {
        if !schema.get_field_entry(field).field_type().get_index_record_option().is_some_and(|o| o.has_positions()) {
            absent.push(format!("positions {name}"));
        }
    }
    if !schema.get_field_entry(fields.id).is_stored() {
        absent.push("stored id".to_string());
    }
    if absent.is_empty() { Ok(fields) } else { Err(format!("SR4 ABSENT: {}", absent.join(", "))) }
}

/// SR4: the index in `folder` through `ReadOnlyDir`, its fields, a Manual reader (no watch), and whether its schema is this build's (a
/// different one is deleted and rebuilt by `TextIndex::open`, lib.rs:97-101 and 118-124). Err: ONE code line.
fn sr4_open(folder: &std::path::Path) -> Result<(Index, Fields, IndexReader, ReadOnlyDir, bool), String> {
    let dir = ReadOnlyDir::open(folder).ok_or_else(|| "SR4 OPEN_FAILED: the folder cannot be read".to_string())?;
    let index = Index::open(dir.clone()).map_err(|_| "SR4 OPEN_FAILED: no index this build reads in the folder".to_string())?;
    let schema = index.schema();
    let fields = sr4_fields(&schema)?;
    crate::schema::register_analyzer(&index);
    let reader: IndexReader = index.reader_builder().reload_policy(tantivy::ReloadPolicy::Manual).try_into().map_err(|_| "SR4 OPEN_FAILED: the reader".to_string())?;
    let same = schema == crate::schema::build().0;
    Ok((index, fields, reader, dir, same))
}

/// SR4: the database's facts, read only and immutable (SQLite opens no -wal, no -shm and takes no lock; it also reads nothing that is
/// still in a -wal file). None: not opened.
fn sr4_db(path: &std::path::Path) -> Option<Connection> {
    let mut uri = String::from("file:");
    for c in path.to_string_lossy().chars() {
        match c {
            '%' => uri.push_str("%25"),
            '?' => uri.push_str("%3f"),
            '#' => uri.push_str("%23"),
            c => uri.push(c),
        }
    }
    uri.push_str("?mode=ro&immutable=1");
    let flags = rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_URI | rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX;
    let conn = Connection::open_with_flags(uri, flags).ok()?;
    conn.query_row("SELECT count(*) FROM message", [], |r| r.get::<_, i64>(0)).ok()?;
    Some(conn)
}

/// SR4: the first run alone and the median of all runs, as "cold | median".
fn sr4_cm(v: &[f64]) -> String {
    format!("{:.2} | {:.2}", v.first().copied().unwrap_or(f64::NAN), median(v.to_vec()))
}

#[test]
#[ignore]
fn rank_split_sr4_real_index() {
    let Some(folder) = std::env::var_os("RANK_SPLIT_INDEX") else {
        println!("SR4 NO_INDEX: RANK_SPLIT_INDEX is not set, nothing is measured");
        return;
    };
    let folder = std::path::PathBuf::from(folder);
    let db = std::env::var_os("RANK_SPLIT_DB").map(std::path::PathBuf::from);
    let queries: Vec<String> = std::env::var("RANK_SPLIT_QUERIES").unwrap_or_default().split('|').map(|q| q.trim().to_string()).filter(|q| !q.is_empty()).collect();
    let before = sr4_snapshot(&folder, db.as_deref());
    let conn = db.as_deref().and_then(sr4_db);
    match (&db, &conn) {
        (None, _) => println!("SR4 NO_DATABASE: RANK_SPLIT_DB is not set, the evidence reads no mail"),
        (Some(_), None) => println!("SR4 DB_NOT_OPENED: RANK_SPLIT_DB holds no message table this build reads, the evidence reads no mail"),
        (Some(p), Some(c)) => {
            let messages: i64 = c.query_row("SELECT count(*) FROM message", [], |r| r.get(0)).unwrap_or(-1);
            let wal = std::fs::metadata(format!("{}-wal", p.display())).map(|m| m.len()).unwrap_or(0);
            println!("database: messages {messages}, -wal bytes not read {wal}");
        }
    }
    if queries.is_empty() {
        println!("SR4 NO_QUERIES: RANK_SPLIT_QUERIES is empty, the index's counts only");
    }
    let measured = {
        let facts_of = |id: &str, with_text: bool| conn.as_ref().and_then(|c| crate::source::hit_facts(c, id, with_text).ok().flatten());
        sr4_run(&folder, &facts_of, &queries)
    };
    drop(conn);
    let after = sr4_snapshot(&folder, db.as_deref());
    let (refused, locks) = measured.unwrap_or((0, 0));
    println!("SR4 folder unchanged {} ({} files), writes refused {refused}, locks given with no file {locks}", u8::from(before == after), after.len());
    assert_eq!(before.len(), after.len(), "SR4: the folder's files changed");
    assert!(before == after, "SR4: a file of the folder changed");
}

/// SR4: the index's documents, segments and, per text field, its distinct index words and the entries over segments.
fn sr4_counts(reader: &IndexReader, fields: &Fields) {
    let searcher = reader.searcher();
    println!("  documents {}, segments {}", searcher.num_docs(), searcher.segment_readers().len());
    for (name, field) in [("subject", fields.subject), ("from", fields.from), ("to", fields.to), ("body", fields.body), ("attachments", fields.attachments)] {
        let (mut distinct, mut over): (std::collections::HashSet<Vec<u8>>, usize) = (Default::default(), 0);
        for seg in searcher.segment_readers() {
            let Ok(inverted) = seg.inverted_index(field) else { continue };
            let dict = inverted.terms();
            over += dict.num_terms();
            let Ok(mut all) = dict.stream() else { continue };
            while all.advance() {
                distinct.insert(all.key().to_vec());
            }
        }
        println!("  index words in {name}: {} distinct, {over} entries over segments", distinct.len());
    }
}

/// SR4: the inside walk's reach (walk_forms, query.rs:198-226): one counter over every segment and field but the recipients, each
/// index word read counts one, the walk ends at SUBSTRING_SCAN_MAX. The same for every wide typed word (the counter counts every word
/// read, whatever the typed word). (words read, the limit, (segment, field) pairs cut inside, pairs never reached, pairs in all, the
/// words the walk would read with no limit: every entry of those fields over the segments).
fn sr4_reach(searcher: &tantivy::Searcher, fields: &Fields) -> (usize, usize, usize, usize, usize, usize) {
    let max = crate::limits::SUBSTRING_SCAN_MAX;
    let (mut read, mut cut, mut unreached, mut pairs, mut all) = (0usize, 0usize, 0usize, 0usize, 0usize);
    for seg in searcher.segment_readers() {
        for field in fields.searchable() {
            if field == fields.to {
                continue;
            }
            pairs += 1;
            let n = seg.inverted_index(field).map(|i| i.terms().num_terms()).unwrap_or(0);
            all += n;
            if read >= max {
                unreached += 1;
                continue;
            }
            let r = n.min(max - read);
            cut += usize::from(r < n);
            read += r;
        }
    }
    (read, max, cut, unreached, pairs, all)
}

/// SR4: the counts of the index and each search's stages. Some((writes refused, locks given with no file)); None when a code line
/// said why nothing was measured.
fn sr4_run(folder: &std::path::Path, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>, queries: &[String]) -> Option<(usize, usize)> {
    let profile = if cfg!(debug_assertions) { "debug" } else { "release" };
    let (index, fields, reader, dir, same) = match sr4_open(folder) {
        Ok(o) => o,
        Err(code) => {
            println!("{code}");
            return None;
        }
    };
    println!("index ({profile}): schema as this build {}", u8::from(same));
    sr4_counts(&reader, &fields);
    let limit = ledger("SEARCH_RANKED_MAX").unwrap_or(1000) as usize;
    let first_page = ledger("SEARCH_FIRST_PAGE").map(|v| v as usize).unwrap_or(FIRST_PAGE_DEFAULT);
    println!("limit {limit}, first page {first_page}, {RUNS} runs; each time: the first run alone (cold) | the median of the {RUNS}, in ms");
    for (n, text) in queries.iter().enumerate() {
        if sr4_search(&index, &fields, &reader, n + 1, text, limit, first_page, facts_of).is_err() {
            println!("  search {}: SR4 SEARCH_FAILED", n + 1);
        }
    }
    drop(reader);
    drop(index);
    Some((dir.refused(), dir.locks()))
}

/// SR4: one search's stages, in the order and through the functions run_ranked_paged (query.rs:600-710) runs them, as SR2's split
/// (sr2_stages) with the first run kept: the forms (forms_of, kept per index generation after their first walk), the matching, the
/// places, the order, the evidence of the first page. Then each typed word's walk WITHOUT the kept forms (after the runs, so the runs'
/// first is the first read of this search's word lists in this process), then run_ranked_paged itself.
#[allow(clippy::too_many_arguments)]
fn sr4_search(idx: &Index, fields: &Fields, reader: &IndexReader, n: usize, text: &str, limit: usize, first_page: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>) -> Result<[f64; 5], Error> {
    let (phrases, bare) = split_phrases(text);
    let mut all_words: Vec<String> = Vec::new();
    for (w, _, _) in words_of(idx, &bare) {
        if !all_words.contains(&w) {
            all_words.push(w);
        }
    }
    let deciding = small_words::deciding(&all_words);
    let searchable = fields.searchable();
    let head_bits: u8 = searchable.iter().enumerate().filter(|(_, f)| **f == fields.subject || **f == fields.from).fold(0u8, |b, (i, _)| b | (1u8 << i));
    let body_bit: u8 = 1u8 << searchable.iter().position(|f| *f == fields.body).unwrap_or(0);
    let mut t: [Vec<f64>; 5] = Default::default();
    let (mut matches, mut listed, mut no_facts) = (0usize, 0usize, 0usize);
    for _ in 0..RUNS {
        let searcher = reader.searcher();
        // the words' forms
        let at = Instant::now();
        let (mut per_word, mut content, mut gaps, mut since): (Vec<Vec<Located>>, Vec<String>, Vec<u32>, u32) = (Vec::new(), Vec::new(), Vec::new(), 0);
        for (i, w) in all_words.iter().enumerate() {
            if !deciding[i] {
                since += 1;
                continue;
            }
            gaps.push(1 + since);
            since = 0;
            content.push(w.clone());
        }
        // SR6: the forms as run_ranked_paged asks them now (the kept ones, the others by ONE walk for all words)
        per_word = forms_many(&searcher, fields, &content, true)?;
        t[0].push(ms(at));
        // the matching
        let at = Instant::now();
        let mut heads: std::collections::HashMap<(u32, u32), u8> = std::collections::HashMap::new();
        let mut inside_only: std::collections::HashMap<(u32, u32), u8> = std::collections::HashMap::new();
        let (mut typed, mut owner, mut bare_forms): (Vec<(String, bool)>, Vec<usize>, Vec<Vec<Located>>) = (Vec::new(), Vec::new(), Vec::new());
        let mut matched: Option<Found> = None;
        for (k, forms) in per_word.iter().enumerate() {
            let found = if forms.is_empty() { Found::new() } else { docs_of(&searcher, fields, forms)? };
            if forms.first().is_some_and(|l| l.tier == NEAR) {
                for l in forms {
                    if !typed.iter().any(|(t, _)| *t == l.term) {
                        typed.push((l.term.clone(), false));
                        owner.push(bare_forms.len());
                    }
                }
            } else {
                typed.push((content[k].clone(), is_wide(&content[k])));
                owner.push(bare_forms.len());
            }
            for (d, ((tier, _), bits)) in &found {
                if bits & head_bits != 0 {
                    *heads.entry(*d).or_default() += 1;
                }
                if *tier == INSIDE {
                    *inside_only.entry(*d).or_default() += 1;
                }
            }
            bare_forms.push(forms.iter().filter(|l| l.tier <= START).cloned().collect());
            meet(found, &mut matched);
        }
        let mut matched = matched.unwrap_or_default();
        let words = bare_forms.len();
        if words >= 2 {
            matched.retain(|d, _| inside_only.get(d).copied().unwrap_or(0) <= 1);
        }
        matches = matched.len();
        t[1].push(ms(at));
        // the places
        let at = Instant::now();
        let groups = if words >= 2 && bare_forms.iter().all(|f| !f.is_empty()) { together_gaps(&searcher, fields, &bare_forms, &gaps, &matched)? } else { Groups::new() };
        t[2].push(ms(at));
        // the order
        let at = Instant::now();
        let mut ranked: Vec<((u32, u32), ((u8, u8), u8), f64)> = matched.into_iter()
            .map(|(d, (k, bits))| (d, (k, bits), score_for(words, groups.get(&d).copied().unwrap_or(0), heads.get(&d).copied().unwrap_or(0), k)))
            .collect();
        ranked.sort_by(|a, b| b.2.total_cmp(&a.2).then(b.0.cmp(&a.0)));
        ranked.truncate(limit);
        listed = ranked.len();
        t[3].push(ms(at));
        // the evidence of the first page
        let at = Instant::now();
        no_facts = 0;
        for ((seg, doc), (_, bits), _) in ranked.iter().take(first_page) {
            let stored: tantivy::TantivyDocument = searcher.doc(tantivy::DocAddress::new(*seg, *doc))?;
            let Some(id) = crate::engine::text_of(&stored, fields.id) else { no_facts += 1; continue };
            let Some(facts) = facts_of(&id, bits & body_bit != 0) else { no_facts += 1; continue };
            let _ = evidence_of(idx, &typed, &owner, &facts);
        }
        t[4].push(ms(at));
    }
    // each typed word's walk of the word lists without the kept forms, and the index words it stands for
    let searcher = reader.searcher();
    let mut lines: Vec<String> = Vec::new();
    for (i, w) in all_words.iter().enumerate() {
        if !deciding[i] {
            lines.push(format!("  word {} ({} letters): a small word, not searched", i + 1, w.chars().count()));
            continue;
        }
        let at = Instant::now();
        let forms = walk_forms(&searcher, fields, w, true)?;
        let walk = ms(at);
        let mut terms: [std::collections::HashSet<&str>; 4] = Default::default();
        for l in &forms {
            terms[l.tier as usize].insert(l.term.as_str());
        }
        lines.push(format!("  word {} ({} letters): index words whole {}, start {}, inside {}, near {} ({} entries over segments and fields); walk without the kept forms {walk:.2}",
                           i + 1, w.chars().count(), terms[0].len(), terms[1].len(), terms[2].len(), terms[3].len(), forms.len()));
        if is_wide(w) {
            let (read, max, cut, unreached, pairs, all) = sr4_reach(&searcher, fields);
            lines.push(format!("    word {}: the inside walk read {read} index words of its limit {max}; with no limit it would read {all}; segment and field pairs cut inside {cut}, never reached {unreached}, of {pairs}", i + 1));
        }
    }
    // SR6: the forms of the searched words without the kept forms, before (one walk per word) and after (one walk for all words), the
    // two compared element by element; and the kept forms a search needs to stay kept (forms_cache.rs: an entry counts its forms and one)
    let searched: Vec<&str> = all_words.iter().zip(&deciding).filter(|(_, d)| **d).map(|(w, _)| w.as_str()).collect();
    let at = Instant::now();
    let one_by_one: Vec<Vec<Located>> = searched.iter().map(|w| walk_forms(&searcher, fields, w, true)).collect::<Result<_, _>>()?;
    let before_ms = ms(at);
    let at = Instant::now();
    let all_at_once = walk_forms_many(&searcher, fields, &searched, true)?;
    let after_ms = ms(at);
    let key = |l: &Located| (l.seg, l.field, l.term.clone(), l.tier, l.info.clone());
    let same = one_by_one.len() == all_at_once.len() && one_by_one.iter().zip(&all_at_once).all(|(a, b)| a.iter().map(key).eq(b.iter().map(key)));
    let needed: usize = one_by_one.iter().map(|f| f.len() + 1).sum();
    lines.push(format!("  the forms without the kept forms: one walk per word (before SR6) {before_ms:.2}, one walk for all words (SR6) {after_ms:.2}; the same lists {}; kept forms this search needs {needed} (bound {})",
                       u8::from(same), crate::limits::SEARCH_FORMS_CACHE_MAX));
    // SR6b ruling 3: the two stages with per-segment kept forms (each segment read whole, the limit a guard per segment and field),
    // first and again, and per searched word the differences with today's lists (counts of index words, numbers only)
    let at = Instant::now();
    let two = forms_two_stage(&searcher, fields, &searched, true, &|| true)?;
    let two_ms = ms(at);
    let at = Instant::now();
    let again = forms_two_stage(&searcher, fields, &searched, true, &|| true)?.map(|(_, w)| w);
    let again_ms = ms(at);
    if let Some((two, walk)) = two {
        lines.push(format!("  per-segment kept forms (SR6b): first {two_ms:.2} (segments read {}, kept {}, guard hits {}), again {again_ms:.2} (segments read {})",
                           walk.walked, walk.kept, walk.guard_hits, again.map(|w| w.walked).unwrap_or(0)));
        let searched_at: Vec<usize> = (0..all_words.len()).filter(|i| deciding[*i]).collect();
        let words_in = |v: &[Located], tier: u8| -> std::collections::HashSet<String> { v.iter().filter(|l| l.tier == tier).map(|l| l.term.clone()).collect() };
        for ((today, per_segment), at_word) in one_by_one.iter().zip(&two).zip(&searched_at) {
            let mut parts: Vec<String> = Vec::new();
            for (name, tier) in [("whole and start", START), ("inside", INSIDE), ("near", NEAR)] {
                let (a, b) = if tier == START {
                    (words_in(today, WHOLE).union(&words_in(today, START)).cloned().collect::<std::collections::HashSet<String>>(),
                     words_in(per_segment, WHOLE).union(&words_in(per_segment, START)).cloned().collect::<std::collections::HashSet<String>>())
                } else {
                    (words_in(today, tier), words_in(per_segment, tier))
                };
                parts.push(format!("{name} today {}, per segment {} (added {}, gone {})", a.len(), b.len(), b.difference(&a).count(), a.difference(&b).count()));
            }
            lines.push(format!("    word {}: {}; entries today {}, per segment {}", at_word + 1, parts.join("; "), today.len(), per_segment.len()));
        }
    }
    // the search as the engine calls it
    let (mut to_page, mut to_whole) = (Vec::new(), Vec::new());
    let mut cold_page = f64::NAN;
    for r in 0..RUNS {
        let at = Instant::now();
        let out = std::cell::Cell::new(f64::NAN);
        let mut on_first = |_: &[SearchHit]| out.set(ms(at));
        let _ = run_ranked_paged(idx, fields, reader, text, limit, facts_of, true, Some((first_page, &mut on_first as &mut dyn FnMut(&[SearchHit]))))?;
        to_whole.push(ms(at));
        if r == 0 {
            cold_page = out.get();
        }
        if !out.get().is_nan() {
            to_page.push(out.get());
        }
    }
    let deciding_n = deciding.iter().filter(|d| **d).count();
    println!("search {n}: {} typed words, {deciding_n} searched, {} phrases (a phrase's pass is timed in run_ranked_paged only)", all_words.len(), phrases.len());
    for l in lines {
        println!("{l}");
    }
    println!("  matches {matches}, listed {listed}, first page hits with no facts {no_facts}");
    println!("  forms {}; matching {}; places {}; order {}; evidence of the first page {}", sr4_cm(&t[0]), sr4_cm(&t[1]), sr4_cm(&t[2]), sr4_cm(&t[3]), sr4_cm(&t[4]));
    // no page is handed when the whole list is not longer than the page: NaN then
    let page_median = if to_page.is_empty() { f64::NAN } else { median(to_page) };
    println!("  run_ranked_paged: the first page out at {cold_page:.2} | {page_median:.2}, the whole list at {}", sr4_cm(&to_whole));
    Ok([0usize, 1, 2, 3, 4].map(|k| t[k].first().copied().unwrap_or(f64::NAN)))
}

/// SR4: the wrapper on an invented index. A search through it (the real test's own path, two searches, one with a phrase) leaves the
/// folder's files, sizes and change times as they were, and refuses nothing (it tried no write); a write, an atomic write, a delete
/// and a writer through it are refused and change nothing. The control: tantivy's own folder reader leaves its lock file, and the same
/// comparison sees it.
#[test]
fn rank_split_sr4_read_only_folder_is_left_as_it_was() {
    let dir = std::env::temp_dir().join(format!("whoosh-rank-sr4-{}-{}-{}", std::process::id(), next_dir(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // the invented index, written by tantivy's own writer (this test's one writer)
    {
        let (schema, fields) = crate::schema::build();
        let index = Index::create_in_dir(&dir, schema).unwrap();
        crate::schema::register_analyzer(&index);
        let mut writer = index.writer_with_num_threads::<tantivy::TantivyDocument>(1, crate::limits::WRITER_HEAP_BYTES).unwrap();
        let mails = [("Budget review", "The budget of the week and the review of it."), ("Notice", "A note about the previous revenue line."), ("Weekly news", "budget lines and the reviews")];
        for (i, (subject, body)) in mails.into_iter().enumerate() {
            let mut d = tantivy::TantivyDocument::default();
            d.add_text(fields.id, format!("m{i}"));
            d.add_u64(fields.rowid, i as u64 + 1);
            d.add_u64(fields.stamp, 1);
            d.add_text(fields.subject, subject);
            d.add_text(fields.from, "Sender sender@ext.test");
            d.add_text(fields.to, "owner@example.test");
            d.add_text(fields.body, body);
            d.add_text(fields.attachments, "");
            writer.add_document(d).unwrap();
        }
        writer.commit().unwrap();
        writer.wait_merging_threads().unwrap();
    }
    // the writer's commit leaves the readers' lock file; it is taken away so the control below can show a reader making it
    let meta_lock = dir.join(".tantivy-meta.lock");
    if meta_lock.exists() {
        std::fs::remove_file(&meta_lock).unwrap();
    }
    let before = sr4_snapshot(&dir, None);
    assert!(before.iter().any(|(p, _, _)| p.ends_with("meta.json")), "the invented index has its meta.json");
    // a search through the wrapper, by the real test's path
    let facts_of = |id: &str, _with_text: bool| {
        let body = if id == "m1" { "A note about the previous revenue line." } else { "The budget of the week and the review of it, budget lines and the reviews." };
        Some(HitFacts { body: body.to_string(), subject: "Budget review".to_string(), sender_name: "Sender".to_string(), from_address: "sender@ext.test".to_string(), attachments: Vec::new() })
    };
    let measured = sr4_run(&dir, &facts_of, &["budget rev".to_string(), "\"budget lines\" reviews".to_string()]);
    let (refused, locks) = measured.expect("the invented index is measured");
    assert_eq!(refused, 0, "a search tried to write");
    assert!(locks >= 1, "the reader asked for its lock through the wrapper");
    assert_eq!(sr4_snapshot(&dir, None), before, "a search through the wrapper changed the folder");
    // the writes, refused
    let ro = ReadOnlyDir::open(&dir).unwrap();
    assert!(ro.open_write(std::path::Path::new("sr4-probe")).is_err());
    assert!(ro.atomic_write(std::path::Path::new("meta.json"), b"{}").is_err());
    assert!(ro.delete(std::path::Path::new("meta.json")).is_err());
    let index = Index::open(ro.clone()).unwrap();
    assert!(index.writer_with_num_threads::<tantivy::TantivyDocument>(1, crate::limits::WRITER_HEAP_BYTES).is_err(), "a writer through the wrapper is refused");
    assert_eq!(ro.refused(), 4);
    drop(index);
    assert_eq!(sr4_snapshot(&dir, None), before, "a refused write changed the folder");
    // the control: tantivy's own folder reader leaves its lock file, and the same comparison sees it
    {
        let plain = Index::open_in_dir(&dir).unwrap();
        let _reader: IndexReader = plain.reader_builder().reload_policy(tantivy::ReloadPolicy::Manual).try_into().unwrap();
    }
    assert_ne!(sr4_snapshot(&dir, None), before, "the comparison sees the lock file a plain reader leaves");
    std::fs::remove_dir_all(&dir).unwrap();
}

// ---- UNIT SR4, the lead's change of 30 Nov: the main measure is a GENERATED index with a real-size vocabulary (invented text only).
// 42,000 mails; bodies of 50 to 300 words, one in ten a newsletter of 1,500 to 4,000 words; a Zipf vocabulary of GEN_BASE_WORDS base
// words, plus thousands of index words that start with or hold inside each typed word, plus tokens found in one mail only (numbers,
// hexadecimal ids, parts of web addresses) so the body reaches the target count of distinct index words. Three targets (300,000,
// 1,000,000, 3,000,000; RANK_SPLIT_VOCAB, comma separated) and three segment plans (2, 12, 40; RANK_SPLIT_SEGMENTS): the database is
// built once per target, the index once per plan, by tantivy's writer with ONE thread, a heap large enough that no segment is flushed
// before its commit, NoMergePolicy (no merge ever runs) and a commit every 42,000 / plan mails. The product's writer instead runs the
// default LogMergePolicy (no merge policy is set in search-text; tantivy merges 8 segments of one size level into one) with 1 thread
// and 50 MB on the phone (engine/src/indexer.rs:33-34), so its segment count moves with its commits and merges. The search is SR2's
// five-word query. After the stages, ONE more mail is added and committed (a new generation: the kept forms are not found for it,
// forms_cache.rs key_of) and the same search runs again. Each index folder and database is removed after its measure (one database and
// one index on disk at a time). The lead runs:
//   cargo test -p search-text --release --lib rank_split_sr4_real_size -- --ignored --nocapture 2>&1
// The lead's calibration (30 Nov): the subject, sender and attachment lists keep the proportions of the Mac app's own index to its body
// (GEN_REAL_*); under each wide typed word a line gives what the walk would read with no limit.
const GEN_MESSAGES: usize = 42_000;
const GEN_BASE_WORDS: usize = 60_000;
/// SR6b (the lead's ruling 4): per typed word of SUBSTRING_MIN_CHARS letters or more, the index words that start with it and that
/// hold it inside follow the REAL index's proportion: its count of such words for that word (RANK_SPLIT_REAL_FORMS, e.g.
/// "start=1,4,10,2,3;inside=6,9,40,3,2", one figure per typed word in the typed order, read from the real-index test's word lines),
/// over its distinct body words (GEN_REAL_BODY), times the target; at least 1. Without the variable: GEN_REAL_FORMS_DEFAULT for each,
/// the top of the lead's "1 to 10" start forms on the 448-mail index (30 Nov); the inside default is the same figure, not measured.
const GEN_REAL_FORMS_DEFAULT: usize = 10;
/// The writer's heap for its one thread: no segment is written before its commit (tantivy's bound per thread is about 4 GB).
const GEN_WRITER_HEAP: usize = 2_000_000_000;
/// The typed words' places in the Zipf order (0 the most frequent), in the typed order.
const GEN_TYPED_RANKS: [usize; 5] = [50, 300, 800, 1_500, 3_000];
const GEN_SEED: u64 = 0x5eed_5a4e;

/// splitmix64: the same text on every run.
struct GenRng(u64);

impl GenRng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
    fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    /// `n` invented syllables (a consonant and a vowel each).
    fn syllables(&mut self, n: usize) -> String {
        const C: &[u8] = b"bcdfghklmnprstvz";
        const V: &[u8] = b"aeiou";
        let mut s = String::with_capacity(n * 2);
        for _ in 0..n {
            s.push(C[self.below(C.len())] as char);
            s.push(V[self.below(V.len())] as char);
        }
        s
    }
}

/// The vocabulary in its Zipf order and the cumulative weights (1 / (rank + 1)).
struct GenVocab {
    words: Vec<String>,
    cdf: Vec<f64>,
}

impl GenVocab {
    fn new(rng: &mut GenRng, typed: &[String], target: usize) -> GenVocab {
        let mut seen: std::collections::HashSet<String> = typed.iter().cloned().collect();
        let mut words: Vec<String> = Vec::new();
        while words.len() < GEN_BASE_WORDS {
            let n = 1 + rng.below(4);
            let mut w = rng.syllables(n);
            if rng.below(3) == 0 {
                let end = b"nrstlk"[rng.below(6)] as char;
                w.push(end);
            }
            if seen.insert(w.clone()) {
                words.push(w);
            }
        }
        for k in ["confirm", "confirmation", "affirm", "firmware", "firmly", "firms", "news", "newsletter", "newsletters", "renew", "renewal", "newly",
                  "clients", "clientele", "projects", "projector", "consultant", "consultancy", "consultation"] {
            if seen.insert(k.to_string()) {
                words.push(k.to_string());
            }
        }
        // the base words in a Zipf order: shuffled
        for i in (1..words.len()).rev() {
            let j = rng.below(i + 1);
            words.swap(i, j);
        }
        // the forms of the typed words, by the real proportion, go to the Zipf TAIL (the rarer half): a start or inside form is
        // rarer than its word
        let (start_real, inside_real) = gen_real_forms(typed.len());
        let scale = |real: usize| ((real as u128 * target as u128 / GEN_REAL_BODY as u128) as usize).max(1);
        let mut forms: Vec<String> = Vec::new();
        for (k, w) in typed.iter().enumerate().filter(|(_, w)| w.chars().count() >= crate::limits::SUBSTRING_MIN_CHARS) {
            let (starts, insides) = (scale(start_real[k]), scale(inside_real[k]));
            let mut made = 0;
            while made < starts {
                let n = 1 + rng.below(2);
                let f = format!("{w}{}", rng.syllables(n));
                if seen.insert(f.clone()) {
                    forms.push(f);
                    made += 1;
                }
            }
            made = 0;
            while made < insides {
                let n = 1 + rng.below(2);
                let before = rng.syllables(n);
                let after = if rng.below(2) == 0 { rng.syllables(1) } else { String::new() };
                let f = format!("{before}{w}{after}");
                if seen.insert(f.clone()) {
                    forms.push(f);
                    made += 1;
                }
            }
        }
        let mut tail = words.split_off(words.len() / 2);
        tail.extend(forms);
        for i in (1..tail.len()).rev() {
            let j = rng.below(i + 1);
            tail.swap(i, j);
        }
        words.extend(tail);
        // each typed word at its place
        for (w, rank) in typed.iter().zip(GEN_TYPED_RANKS) {
            words.insert(rank.min(words.len()), w.clone());
        }
        let mut cdf = Vec::with_capacity(words.len());
        let mut sum = 0.0;
        for r in 0..words.len() {
            sum += 1.0 / (r as f64 + 1.0);
            cdf.push(sum);
        }
        GenVocab { words, cdf }
    }
    fn pick(&self, rng: &mut GenRng) -> &str {
        self.pick_head(rng, self.words.len())
    }
    /// A word of the first `n` places only, in the same Zipf order.
    fn pick_head(&self, rng: &mut GenRng, n: usize) -> &str {
        let n = n.clamp(1, self.words.len());
        let u = rng.unit() * self.cdf[n - 1];
        &self.words[self.cdf[..n].partition_point(|c| *c < u).min(n - 1)]
    }
}

/// SR6b: the real index's start and inside forms per typed word (RANK_SPLIT_REAL_FORMS "start=a,b,..;inside=c,d,.."), `n` figures
/// each, GEN_REAL_FORMS_DEFAULT where none is given.
fn gen_real_forms(n: usize) -> (Vec<usize>, Vec<usize>) {
    let (mut start, mut inside) = (vec![GEN_REAL_FORMS_DEFAULT; n], vec![GEN_REAL_FORMS_DEFAULT; n]);
    let given = std::env::var("RANK_SPLIT_REAL_FORMS").unwrap_or_default();
    for part in given.split(';') {
        let Some((name, figures)) = part.split_once('=') else { continue };
        let into = match name.trim() {
            "start" => &mut start,
            "inside" => &mut inside,
            _ => continue,
        };
        for (k, v) in figures.split(',').enumerate().take(n) {
            if let Ok(v) = v.trim().parse::<usize>() {
                into[k] = v;
            }
        }
    }
    (start, inside)
}

/// A token found in this mail only: a number, a hexadecimal id or a part of a web address, by `counter`.
fn gen_unique(rng: &mut GenRng, counter: u64) -> String {
    match counter % 3 {
        0 => format!("{}", 1_000_000_000 + counter),
        1 => format!("x{:x}", counter.wrapping_mul(0x9E37_79B9_7F4A_7C15) & 0xFF_FFFF_FFFF),
        _ => {
            let n = 1 + rng.below(2);
            format!("{}{counter}", rng.syllables(n))
        }
    }
}

/// The Mac app's own index as the lead read it (30 Nov, counts only, 448 mails): distinct index words per field. The generated
/// subject, sender and attachment lists keep these proportions to the body's target.
const GEN_REAL_BODY: usize = 21_090;
const GEN_REAL_SUBJECT: usize = 1_023;
const GEN_REAL_SENDER: usize = 381;
const GEN_REAL_ATTACHMENTS: usize = 2_067;
/// The subject's words come from this many first Zipf places; its other distinct words are tokens found in one subject.
const GEN_SUBJECT_HEAD: usize = 2_000;
/// One mail in this many has an attachment: a file name and an extracted text of 100 to 600 words.
const GEN_ATTACHMENT_EVERY: usize = 5;

/// `x` spread over `n` parts: the share of part `i` (the shares sum to `x`).
fn gen_share(x: usize, i: usize, n: usize) -> usize {
    let n = n.max(1) as u128;
    (x as u128 * (i as u128 + 1) / n - x as u128 * i as u128 / n) as usize
}

/// The generated database: the store's own tables (store::migrations), one account, a thread per 4 mails, GEN_MESSAGES mails.
/// `target`: the body's distinct index words wanted; the vocabulary gives about its own size, the tokens found in one mail the rest.
/// The subject, the sender and the attachments are sized by the real proportions (GEN_REAL_*); the recipients are the owner's address.
fn gen_db(path: &std::path::Path, target: usize, typed: &[String]) {
    let mut rng = GenRng(GEN_SEED);
    let vocab = GenVocab::new(&mut rng, typed, target);
    let of_real = |real: usize| (target as u128 * real as u128 / GEN_REAL_BODY as u128) as usize;
    let (subject_target, sender_target, attachment_target) = (of_real(GEN_REAL_SUBJECT), of_real(GEN_REAL_SENDER), of_real(GEN_REAL_ATTACHMENTS));
    // a sender gives about two distinct words (the first and last name, also in the address), a domain one more
    let domains = (sender_target / 10).max(10);
    let pool = (sender_target.saturating_sub(domains) / 2).max(50);
    let names: Vec<(String, String)> = (0..pool)
        .map(|k| {
            let (a, b) = (2 + rng.below(2), 2 + rng.below(3));
            let (first, last) = (rng.syllables(a), rng.syllables(b));
            (format!("{} {}", cap(&first), cap(&last)), format!("{first}.{last}@d{}.test", k % domains))
        })
        .collect();
    let subject_extra = subject_target.saturating_sub(GEN_SUBJECT_HEAD);
    // the attachments: half their distinct words from the first Zipf places, half tokens found in one attachment
    let attachment_head = (attachment_target / 2).max(100);
    let attachment_extra = attachment_target.saturating_sub(attachment_head);
    let attached = GEN_MESSAGES.div_ceil(GEN_ATTACHMENT_EVERY);
    let lengths: Vec<usize> = (0..GEN_MESSAGES).map(|i| if i % 10 == 9 { 1_500 + rng.below(2_501) } else { 50 + rng.below(251) }).collect();
    let total: u128 = lengths.iter().map(|l| *l as u128).sum();
    let extra = target.saturating_sub(vocab.words.len()) as u128;
    let mut conn = Connection::open(path).unwrap();
    conn.pragma_update(None, "journal_mode", "OFF").unwrap();
    conn.pragma_update(None, "synchronous", "OFF").unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    tx.execute_batch(&format!(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0);
         WITH RECURSIVE s(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {m} / 4)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || n, 'acc-a', 'Notice', '[]', 1700000000000 + n * 240000 FROM s;",
        m = GEN_MESSAGES
    ))
    .unwrap();
    {
        let mut at_st = tx
            .prepare("INSERT INTO attachment (id, message_id, file_name, mime_type, size_bytes, extracted_text) VALUES (?1, ?2, ?3, 'application/pdf', ?4, ?5)")
            .unwrap();
        let mut st = tx
            .prepare("INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
                      VALUES (?1, ?2, 'acc-a', ?3, ?4, '[\"owner@example.test\"]', ?5, ?6, ?7, ?8, 1, 0, 'INBOX')")
            .unwrap();
        let (mut counter, mut given, mut upto) = (0u64, 0u128, 0u128);
        for (i, len) in lengths.iter().enumerate() {
            upto += *len as u128;
            let due = extra * upto / total;
            let uniques = (due - given) as usize;
            given = due;
            let mut words: Vec<String> = (0..*len).map(|_| vocab.pick(&mut rng).to_string()).collect();
            for _ in 0..uniques {
                let at = rng.below(words.len() + 1);
                let token = gen_unique(&mut rng, counter);
                words.insert(at, token);
                counter += 1;
            }
            if i % 10 == 9 {
                // a newsletter holds each typed word, far apart
                for w in typed {
                    let at = rng.below(words.len() + 1);
                    words.insert(at, w.clone());
                }
            } else if i % 200 == 3 {
                // the typed words side by side, in the typed order
                let at = rng.below(words.len() + 1);
                for (k, w) in typed.iter().enumerate() {
                    words.insert(at + k, w.clone());
                }
            }
            let body = words.join(" ");
            let subject_n = 3 + rng.below(6);
            let mut subject: Vec<String> = (0..subject_n).map(|_| vocab.pick_head(&mut rng, GEN_SUBJECT_HEAD).to_string()).collect();
            for _ in 0..gen_share(subject_extra, i, GEN_MESSAGES) {
                subject.push(gen_unique(&mut rng, counter));
                counter += 1;
            }
            let (name, address) = &names[rng.below(names.len())];
            let preview: String = body.chars().take(100).collect();
            st.execute(rusqlite::params![format!("m{i}"), format!("t{}", i / 4), name, address, cap(&subject.join(" ")), preview, body, 1_700_000_000_000i64 + i as i64 * 60_000])
                .unwrap();
            if i % GEN_ATTACHMENT_EVERY == 0 {
                let k = i / GEN_ATTACHMENT_EVERY;
                let text_n = 100 + rng.below(501);
                let mut text: Vec<String> = (0..text_n).map(|_| vocab.pick_head(&mut rng, attachment_head).to_string()).collect();
                for _ in 0..gen_share(attachment_extra, k, attached) {
                    let at = rng.below(text.len() + 1);
                    let token = gen_unique(&mut rng, counter);
                    text.insert(at, token);
                    counter += 1;
                }
                let file = format!("{}-{k}.pdf", vocab.pick_head(&mut rng, GEN_SUBJECT_HEAD));
                let text = text.join(" ");
                at_st.execute(rusqlite::params![format!("a{k}"), format!("m{i}"), file, text.len() as i64, text]).unwrap();
            }
        }
    }
    tx.commit().unwrap();
}

fn cap(s: &str) -> String {
    let mut c = s.chars();
    match c.next() {
        Some(f) => f.to_uppercase().chain(c).collect(),
        None => String::new(),
    }
}

/// One indexed mail as engine.rs `to_doc` makes it (the same eight fields, the same values).
fn gen_doc(f: &Fields, m: &crate::source::Indexed) -> tantivy::TantivyDocument {
    let mut d = tantivy::TantivyDocument::default();
    d.add_text(f.id, &m.id);
    d.add_u64(f.rowid, m.rowid as u64);
    d.add_u64(f.stamp, m.stamp);
    d.add_text(f.subject, &m.subject);
    d.add_text(f.from, &m.from);
    d.add_text(f.to, &m.to);
    d.add_text(f.body, &m.body);
    d.add_text(f.attachments, &m.attachments);
    // SR7c ruling 7: the date as engine.rs to_doc writes it, so the generated index has the freshness term
    if let Some(r) = *GEN_RECEIVED.get_or_init(|| crate::schema::received_field(&crate::schema::build().0)) {
        d.add_u64(r, m.received_ms.max(0) as u64);
    }
    d
}

/// SR7c ruling 7: the date field of this build's schema (gen_index builds the index with it), looked up once.
static GEN_RECEIVED: std::sync::OnceLock<Option<tantivy::schema::Field>> = std::sync::OnceLock::new();

/// The index of the database's mails (read as the product reads them, source::fetch_after) in `folder`, a commit every
/// GEN_MESSAGES / `plan` mails, no merge. The writer is kept for the one more mail.
fn gen_index(folder: &std::path::Path, db: &std::path::Path, plan: usize) -> Result<(Index, Fields, tantivy::IndexWriter<tantivy::TantivyDocument>), Error> {
    std::fs::create_dir_all(folder)?;
    let (schema, fields) = crate::schema::build();
    let index = Index::create_in_dir(folder, schema)?;
    crate::schema::register_analyzer(&index);
    let mut writer = index.writer_with_num_threads::<tantivy::TantivyDocument>(1, GEN_WRITER_HEAP)?;
    writer.set_merge_policy(Box::new(tantivy::indexer::NoMergePolicy));
    let conn = crate::source::open_reader(db)?;
    let every = GEN_MESSAGES.div_ceil(plan.max(1));
    let (mut after, mut n) = (0i64, 0usize);
    loop {
        let batch = crate::source::fetch_after(&conn, after, crate::limits::BATCH_ROWS)?;
        let Some(last) = batch.last() else { break };
        after = last.rowid;
        for m in &batch {
            writer.add_document(gen_doc(&fields, m))?;
            n += 1;
            if n % every == 0 {
                writer.commit()?;
            }
        }
    }
    writer.commit()?;
    Ok((index, fields, writer))
}

/// The bytes of the files in `path` (a file, or a flat folder), in MB.
fn gen_mb(path: &std::path::Path) -> f64 {
    let bytes: u64 = match std::fs::read_dir(path) {
        Ok(rd) => rd.flatten().filter_map(|e| e.metadata().ok()).map(|m| m.len()).sum(),
        Err(_) => std::fs::metadata(path).map(|m| m.len()).unwrap_or(0),
    };
    bytes as f64 / 1_048_576.0
}

#[test]
#[ignore]
fn rank_split_sr4_real_size_vocabulary() {
    let list = |name: &str, default: &[usize]| -> Vec<usize> {
        let given: Vec<usize> = std::env::var(name).unwrap_or_default().split(',').filter_map(|x| x.trim().replace('_', "").parse().ok()).collect();
        if given.is_empty() { default.to_vec() } else { given }
    };
    let sizes = list("RANK_SPLIT_VOCAB", &[300_000, 1_000_000, 3_000_000]);
    let plans = list("RANK_SPLIT_SEGMENTS", &[2, 12, 40]);
    let query = SR2_QUERIES[0];
    let typed: Vec<String> = query.split_whitespace().map(str::to_string).collect();
    let profile = if cfg!(debug_assertions) { "debug" } else { "release" };
    let limit = ledger("SEARCH_RANKED_MAX").unwrap_or(1000) as usize;
    let first_page = ledger("SEARCH_FIRST_PAGE").map(|v| v as usize).unwrap_or(FIRST_PAGE_DEFAULT);
    let root = std::env::temp_dir().join(format!("whoosh-rank-sr4-gen-{}-{}-{}", std::process::id(), next_dir(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&root).unwrap();
    let all = Instant::now();
    println!("SR4 generated ({profile}): {GEN_MESSAGES} mails, the five-word search of SR2, targets {sizes:?}, segment plans {plans:?}; limit {limit}, first page {first_page}, {RUNS} runs");
    println!("each time: the first run alone (cold) | the median of the {RUNS}, in ms");
    for &target in &sizes {
        let db = root.join(format!("gen-{target}.db"));
        let t = Instant::now();
        gen_db(&db, target, &typed);
        println!("== target {target} distinct body words: database built in {:.1}s, {:.0} MB", t.elapsed().as_secs_f64(), gen_mb(&db));
        for &plan in &plans {
            let folder = root.join(format!("gen-{target}-{plan}"));
            let t = Instant::now();
            let (index, fields, mut writer) = gen_index(&folder, &db, plan).unwrap();
            let reader: IndexReader = index.reader_builder().reload_policy(tantivy::ReloadPolicy::Manual).try_into().unwrap();
            println!("-- segment plan {plan} (a commit every {} mails, no merge): index built in {:.1}s, {:.0} MB", GEN_MESSAGES.div_ceil(plan.max(1)), t.elapsed().as_secs_f64(), gen_mb(&folder));
            sr4_counts(&reader, &fields);
            let conn = crate::source::open_reader(&db).unwrap();
            let facts_of = |id: &str, with_text: bool| crate::source::hit_facts(&conn, id, with_text).ok().flatten();
            match sr4_search(&index, &fields, &reader, 1, query, limit, first_page, &facts_of) {
                Ok(c) => {
                    let page = c.iter().sum::<f64>();
                    let walk_places = c[0] + c[2];
                    let share = walk_places / page * 100.0;
                    println!("  hypothesis (written before the run: the first page over 300 ms, the forms and the places over 80 % of it): the cold stages to the first page {page:.2}, over 300 {}; forms plus places {walk_places:.2}, {share:.1} %, over 80 {}",
                             u8::from(page > 300.0), u8::from(share > 80.0));
                }
                Err(_) => println!("  SR4 SEARCH_FAILED"),
            }
            // ONE more mail, committed: a new generation of the searcher
            {
                let w = Connection::open(&db).unwrap();
                let body = format!("A late note: {} and the plans of the week.", typed.join(" "));
                w.execute("INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, body_text, received_at_ms, read, archived, folder)
                           VALUES ('m-late', 't0', 'acc-a', 'Late Sender', 'late@d1.test', '[\"owner@example.test\"]', 'Late note', 'A late note', ?1, 1800000000000, 1, 0, 'INBOX')",
                          rusqlite::params![body])
                    .unwrap();
            }
            for m in crate::source::fetch_ids(&conn, &["m-late".to_string()]).unwrap() {
                writer.add_document(gen_doc(&fields, &m)).unwrap();
            }
            writer.commit().unwrap();
            reader.reload().unwrap();
            let at = Instant::now();
            let out = std::cell::Cell::new(f64::NAN);
            let mut on_first = |_: &[SearchHit]| out.set(ms(at));
            let _ = run_ranked_paged(&index, &fields, &reader, query, limit, &facts_of, true, Some((first_page, &mut on_first as &mut dyn FnMut(&[SearchHit])))).unwrap();
            let whole = ms(at);
            // SR7b: the two stages of this run (rank_score.rs), in ms
            println!("  SR7b stages {}", sr7b_line());
            // SR7g: the same search with one short scored word of the generated words ("d1": the domain of some senders' addresses, d0 to
            // d<n>.test): its first page beside the one above (ruling 8's cost: the short word's lookups and lists)
            let short = format!("{query} d1");
            let at_short = Instant::now();
            let out_short = std::cell::Cell::new(f64::NAN);
            let mut on_short = |_: &[SearchHit]| out_short.set(ms(at_short));
            let _ = run_ranked_paged(&index, &fields, &reader, &short, limit, &facts_of, true, Some((first_page, &mut on_short as &mut dyn FnMut(&[SearchHit])))).unwrap();
            println!("  SR7g with a short scored word: the first page out at {:.2}, the whole list at {:.2}; SR7b stages {}", out_short.get(), ms(at_short), sr7b_line());
            let searcher = reader.searcher();
            let mut words: Vec<String> = Vec::new();
            for (w, _, _) in words_of(&index, query) {
                if !words.contains(&w) {
                    words.push(w);
                }
            }
            let deciding = small_words::deciding(&words);
            let at = Instant::now();
            for (w, _) in words.iter().zip(&deciding).filter(|(_, d)| **d) {
                let _ = walk_forms(&searcher, &fields, w, true).unwrap();
            }
            let walk = ms(at);
            println!("  after one more mail and its commit: segments {}; the same search once: the first page out at {:.2}, the whole list at {whole:.2}; the walk of its words without the kept forms {walk:.2}",
                     searcher.segment_readers().len(), out.get());
            // SR6b: the per-segment kept forms after the commit: only the new segment is read
            let searched: Vec<&str> = words.iter().zip(&deciding).filter(|(_, d)| **d).map(|(w, _)| w.as_str()).collect();
            let at = Instant::now();
            let walked = forms_two_stage(&searcher, &fields, &searched, true, &|| true).unwrap().map(|(_, w)| w);
            println!("  after the commit, the per-segment kept forms: {:.2} ms, segments read {}, kept {}, guard hits {}",
                     ms(at), walked.map(|w| w.walked).unwrap_or(0), walked.map(|w| w.kept).unwrap_or(0), walked.map(|w| w.guard_hits).unwrap_or(0));
            drop(searcher);
            drop(reader);
            drop(index);
            drop(conn);
            writer.wait_merging_threads().unwrap();
            std::fs::remove_dir_all(&folder).unwrap();
        }
        std::fs::remove_file(&db).unwrap();
    }
    std::fs::remove_dir_all(&root).unwrap();
    println!("SR4 generated: end, {:.0} s in all", all.elapsed().as_secs_f64());
}

/// SR7b: the last search's two stages (rank_score.rs `last_stages`), one line, numbers only.
fn sr7b_line() -> String {
    match rank_score::last_stages() {
        Some(s) => format!("forms {:.2} match {:.2} places {:.2} order {:.2} page {:.2} | stage 2 {:.2} (slow forms {:.2}: segments walked {} kept {} guard {}) | matches {} segments {} stopped {}",
                           s.forms_ms, s.match_ms, s.places_ms, s.order_ms, s.page_ms, s.rest_ms, s.slow_forms_ms, s.slow_walked, s.slow_kept, s.slow_guard_hits, s.matches, s.segments, s.stopped),
        None => "none".to_string(),
    }
}

/// SR7h: a number per temp folder of this test program (the clock alone can give two threads one name).
fn next_dir() -> u64 {
    static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
}
