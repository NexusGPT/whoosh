//! Unit S5 (the lead's order of 27 Nov 2026; the owner's phone: a tally recomputed on the writer for 1,747 ms while the main thread
//! waited for it in `counts()`, then three freezes of 1.5 to 2.4 s, each one long write: `set_bodies` 2,222 and 2,377 ms,
//! `link_archived_copies` 1,466 ms): the store never makes the main thread wait. Made-up data only. Inside the crate because the
//! slow hook's records and the store's own readers are used as they are; every write goes through the store's public doors.
//!
//! A write that "would take seconds" is made so by a trigger on the test's own store (a cross join of a filler table run for each row
//! the write touches): no seam in the store's code, so the same tests run on the code before the unit (red) and after it.
//!
//! Each assertion names the ruling it holds (S5.1, S5.2, S5.3). S5.4's bench is the ignored test at the end (`-- --ignored`).
use crate::{BodyParts, NewMessage, SlowKind, SlowOp, Store, StoreError};
use contracts::{InboxQuery, Message};
use std::path::PathBuf;
use std::sync::{mpsc, Arc, Mutex};
use std::time::{Duration, Instant};

/// WRITE_SLICE_MS of contracts' constants (the ledger's row, unit S5): the longest one write may hold the writer.
const SLICE_MS: u64 = 40;
/// How long the held writer of S5.5 holds the writer thread.
const HOLD: Duration = Duration::from_millis(300);

struct TempStore {
    dir: PathBuf,
    store: Arc<Store>,
}

impl TempStore {
    fn new(tag: &str) -> TempStore {
        let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
        // TN1: a number per folder of this program beside the clock (two tests on two threads drew one name under load)
        static NEXT_DIR: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        let n = NEXT_DIR.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!("whoosh-s5-{tag}-{}-{n}-{nanos}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let store = Arc::new(Store::open(&dir.join("whoosh.sqlite")).unwrap());
        TempStore { dir, store }
    }
}

impl Drop for TempStore {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}

/// One hook call: its kind, its line as the hook would write it, its run.
#[derive(Clone, Debug)]
struct Seen {
    kind: SlowKind,
    run_ms: u64,
    wait_ms: u64,
    text: String,
}

fn recording_hook(store: &Store) -> Arc<Mutex<Vec<Seen>>> {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let sink = calls.clone();
    assert!(store.set_slow_hook(Box::new(move |op: &SlowOp| {
        sink.lock().unwrap().push(Seen { kind: op.kind, run_ms: op.run_ms, wait_ms: op.wait_ms, text: op.text() })
    })));
    calls
}

fn message(id: &str, thread: &str, account: &str, from: &str, at: i64, folder: &str, archived: bool) -> Message {
    Message {
        list_unsubscribe: vec![],
        list_unsubscribe_one_click: false,
        id: id.into(),
        thread_id: thread.into(),
        account_id: account.into(),
        sender_name: from.into(),
        from_address: from.into(),
        to: vec!["owner@example.test".into()],
        subject: format!("Subject {thread}"),
        preview: format!("Preview {id}"),
        received_at_ms: at,
        read: false,
        archived,
        folder: folder.into(),
        attachment_names: vec![],
        login_code: None,
        trackers_blocked: 0,
        reply_to_name: None,
        cc: vec![],
        bcc: vec![],
        is_outgoing: false,
    }
}

fn new_message(m: Message, remote_id: Option<String>) -> NewMessage {
    NewMessage { message: m, remote_id, body_text: None, body_html: None, has_list_header: false, size_bytes: None, tab_id: None }
}

/// `accounts` accounts (acc-0, acc-1, ...), each with the owner's address.
fn accounts(store: &Store, accounts: usize) {
    store
        .write(move |ctx| {
            for i in 0..accounts {
                ctx.tx.execute(
                    "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms) \
                     VALUES (?1, ?2, 'imap', ?1, '#336699', ?3, 'manual', 'svc' || char(31) || ?1, 0)",
                    rusqlite::params![format!("acc-{i}"), format!("owner{i}@example.test"), i as i64],
                )?;
            }
            Ok(())
        })
        .unwrap();
}

/// `n` inbound inbox messages over `accounts` accounts, one thread per two messages.
fn inbox_messages(store: &Store, n: usize, accounts: usize) {
    let batch: Vec<NewMessage> = (0..n)
        .map(|i| {
            let m = message(&format!("m{i:06}"), &format!("t{:06}", i / 2), &format!("acc-{}", i % accounts), &format!("sender{}@ext.test", i % 7),
                            1_700_000_000_000 + i as i64 * 1000, crate::INBOX_FOLDER, false);
            new_message(m, None)
        })
        .collect();
    for chunk in batch.chunks(2_000) {
        store.insert_messages(chunk.to_vec()).unwrap();
    }
}

/// Makes every row a write of the given kind touches cost a cross join of a filler table of `pad` rows (the test's own trigger).
fn slow_rows(store: &Store, pad: usize, trigger_on: &'static str) {
    store
        .write(move |ctx| {
            ctx.tx.execute("CREATE TABLE IF NOT EXISTS s5_pad (x INTEGER)", [])?;
            for i in 0..pad {
                ctx.tx.execute("INSERT INTO s5_pad (x) VALUES (?1)", [i as i64])?;
            }
            ctx.tx.execute(&format!("CREATE TRIGGER s5_slow AFTER {trigger_on} BEGIN SELECT count(*) FROM s5_pad a, s5_pad b; END"), [])?;
            Ok(())
        })
        .unwrap();
}

/// A write that tells the test it holds the writer, then holds it for HOLD.
fn hold_writer(store: &Arc<Store>) -> std::thread::JoinHandle<()> {
    let (tx, rx) = mpsc::channel::<()>();
    let s = store.clone();
    let h = std::thread::spawn(move || {
        s.write(move |_ctx| {
            let _ = tx.send(());
            std::thread::sleep(HOLD);
            Ok(())
        })
        .unwrap();
    });
    rx.recv().expect("the held write started on the writer");
    h
}

/// S5.2: a store just opened (no tally yet: the phone's first counts, 1,747 ms on the writer) with its writer held 300 ms by another
/// write: `counts()` on this (not main) thread answers in under 50 ms; once the writes rest and the store announced the counts,
/// `counts()` equals `recount()`.
#[test]
fn s5_2_counts_answer_under_50_ms_while_the_writer_is_held_then_equal_recount_after_the_announcement() {
    let t = TempStore::new("counts");
    accounts(&t.store, 2);
    inbox_messages(&t.store, 200, 2);
    // a fresh store on the same file: no tally yet, as at the app's start
    let store = Arc::new(Store::open(t.store.path()).unwrap());
    let held = hold_writer(&store);
    let start = Instant::now();
    let answered = store.counts();
    let took = start.elapsed();
    held.join().unwrap();
    assert!(answered.is_ok(), "S5.2: counts answers: {answered:?}");
    assert!(took < Duration::from_millis(50), "S5.2: counts() waited for the writer: {took:?} with the writer held {HOLD:?}");
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let (c, r) = (store.counts().unwrap(), store.recount().unwrap());
        if c == r {
            break;
        }
        assert!(Instant::now() < deadline, "S5.2: once the writes rest, counts() equals recount(): {c:?} against {r:?}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// S5.2 on the MAIN thread (the thread is the test's input, `counts_as(true)`: tests never run on the app's main thread): with the
/// tally dropped by a write and the writer held 300 ms, the counts answer in under 50 ms from the LAST tally the store held (the value
/// before the write), and ask the recompute, which runs on a reader and is announced: then they equal `recount()`.
/// Added with the code (it reaches the store's own seam, `counts_as`, and the recompute's test switch).
#[test]
fn s5_2_on_the_main_thread_counts_answer_from_the_last_tally_then_the_announced_recompute_equals_recount() {
    let t = TempStore::new("last");
    accounts(&t.store, 2);
    inbox_messages(&t.store, 200, 2);
    let before = t.store.counts().unwrap();
    t.store.write(|_ctx| Ok(())).unwrap(); // the writer has taken the tally the first counts offered
    t.store.recount.off.store(true, std::sync::atomic::Ordering::SeqCst);
    // a write that changes a counted table without declaring it: the tally is dropped; the last one is `before`'s
    t.store.write(|ctx| Ok(ctx.tx.execute("UPDATE message SET read = 1 WHERE id = 'm000000'", [])?)).unwrap();
    let held = hold_writer(&t.store);
    let start = Instant::now();
    let answered = t.store.counts_as(true).unwrap();
    let took = start.elapsed();
    held.join().unwrap();
    assert!(took < Duration::from_millis(50), "S5.2: the main thread's counts waited: {took:?}");
    assert_eq!(answered, before, "S5.2: the main thread's counts are the last tally's while the tally is unknown");
    assert_ne!(answered, t.store.recount().unwrap(), "the dropped write moved the counts (the test's own premise)");
    t.store.recount.off.store(false, std::sync::atomic::Ordering::SeqCst);
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let (c, r) = (t.store.counts_as(true).unwrap(), t.store.recount().unwrap());
        if c == r {
            break;
        }
        assert!(Instant::now() < deadline, "S5.2: the recompute on a reader was announced and the counts equal recount(): {c:?} against {r:?}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// Polls until `counts_as(main)` equals `recount()` (the announced recompute has set the tally), at most 5 s; the ruling in the message.
fn settle_as(store: &Store, main: bool, ruling: &str) {
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let (c, r) = (store.counts_as(main).unwrap(), store.recount().unwrap());
        if c == r {
            return;
        }
        assert!(Instant::now() < deadline, "{ruling}: once the writes rest, the announced counts equal recount(): {c:?} against {r:?}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// The file the store keeps its tally in, beside the database (S5r1.2): one line per tab, id, unread, waiting, tab-separated.
fn kept_file(store: &Store) -> PathBuf {
    kept_beside(store.path())
}

fn kept_beside(database: &std::path::Path) -> PathBuf {
    let mut p = database.as_os_str().to_owned();
    p.push("-counts");
    PathBuf::from(p)
}

/// A store that starts no recompute of its own (`recount.off`), with mail, its tally set by its first counts off the main thread
/// (`offer`), and the writer's queue run to its end: nothing of it writes the kept file after this, until it closes.
fn quiet_store_with_mail(store: &Store, ruling: &str) {
    store.recount.off.store(true, std::sync::atomic::Ordering::SeqCst);
    accounts(store, 2);
    inbox_messages(store, 200, 2);
    settle_as(store, false, ruling);
    store.write(|_ctx| Ok(())).unwrap();
}

/// The kept file written by hand, in the form the lead accepted: the first line `tabs` and the store's tab ids (its `split_tab` ids,
/// sorted, read here on the store's reader) plus `extra`, tab-separated; then `body` (its tally lines and the last line `end`).
fn kept_by_hand(store: &Store, extra: &[&str], body: &str) {
    let mut tabs: Vec<String> = store
        .read(|c| {
            let mut st = c.prepare("SELECT id FROM split_tab ORDER BY id")?;
            let ids = st.query_map([], |r| r.get::<_, String>(0))?;
            Ok(ids.collect::<Result<Vec<_>, _>>()?)
        })
        .unwrap();
    assert!(!tabs.is_empty(), "the store has its seeded tabs (the test's own premise)");
    tabs.extend(extra.iter().map(|t| t.to_string()));
    let head = std::iter::once("tabs".to_string()).chain(tabs).collect::<Vec<_>>().join("\t");
    std::fs::write(kept_file(store), format!("{head}\n{body}")).unwrap();
}

/// A folder of the test's own, removed at the end (the stores of S5r1.4 are closed and opened again inside it).
struct TempDir(PathBuf);

impl TempDir {
    fn new(tag: &str) -> TempDir {
        let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
        // TN1: a number per folder of this program beside the clock (two tests on two threads drew one name under load)
        static NEXT_DIR: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        let n = NEXT_DIR.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!("whoosh-s5-{tag}-{}-{n}-{nanos}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        TempDir(dir)
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

/// The main thread's first counts of a store opened at `path` with a kept file of `ruling`'s case: zeros at once (nothing kept), then
/// equal to `recount()` once announced.
fn opened_answers_zeros_then_settles(path: &std::path::Path, ruling: &str) {
    let store = Arc::new(Store::open(path).unwrap());
    let start = Instant::now();
    let first = store.counts_as(true).unwrap();
    let took = start.elapsed();
    assert!(took < Duration::from_millis(50), "{ruling}: the main thread's first counts waited: {took:?}");
    assert!(first.tabs.iter().all(|t| t.unread == 0 && t.waiting == 0), "{ruling}: nothing kept, the main thread's first counts are zeros: {first:?}");
    settle_as(&store, true, ruling);
}

/// S5r1.1 and S5r1.2, the lead's first test of round 1: a store that holds messages and a KEPT tally (written here by hand, so it
/// differs from the mail: a tally of the run before), opened again with its writer held 300 ms; the FIRST call after open on the main
/// thread (`counts_as(true)`) answers in under 50 ms with the kept tally, makes no slow read on the caller, and equals `recount()` after
/// the announcement.
#[test]
fn s5r1_on_the_main_thread_the_first_counts_after_open_are_the_kept_tally_under_50_ms_then_equal_recount() {
    let t = TempStore::new("r1-kept");
    quiet_store_with_mail(&t.store, "S5r1.1");
    kept_by_hand(&t.store, &[], "primary\t4242\t7\nend\n");
    let store = Arc::new(Store::open(t.store.path()).unwrap());
    let calls = recording_hook(&store);
    let held = hold_writer(&store);
    let start = Instant::now();
    let first = store.counts_as(true).unwrap();
    let took = start.elapsed();
    held.join().unwrap();
    assert!(took < Duration::from_millis(50), "S5r1.1: the main thread's first counts waited: {took:?}");
    let primary = first.tabs.iter().find(|t| t.tab_id == "primary").map(|t| (t.unread, t.waiting));
    assert_eq!(primary, Some((4242, 7)), "S5r1.1, S5r1.2: the main thread's first counts are the KEPT tally, never one computed on it: {first:?}");
    let reads: Vec<Seen> = calls.lock().unwrap().iter().filter(|c| c.kind != SlowKind::Write).cloned().collect();
    assert!(reads.is_empty(), "S5r1.1: no slow read on the caller: {reads:?}");
    settle_as(&store, true, "S5r1.1");
}

/// S5r1.2, the lead's second test of round 1: a store with messages and NO kept tally answers zeros at once on the main thread, then
/// the announced counts equal `recount()`.
#[test]
fn s5r1_on_the_main_thread_a_store_with_no_kept_tally_answers_zeros_at_once_then_equal_recount() {
    let t = TempStore::new("r1-zeros");
    quiet_store_with_mail(&t.store, "S5r1.2");
    let _ = std::fs::remove_file(kept_file(&t.store));
    let store = Arc::new(Store::open(t.store.path()).unwrap());
    let start = Instant::now();
    let first = store.counts_as(true).unwrap();
    let took = start.elapsed();
    assert!(took < Duration::from_millis(50), "S5r1.2: the main thread's first counts waited: {took:?}");
    assert!(first.tabs.iter().all(|t| t.unread == 0 && t.waiting == 0), "S5r1.2: nothing kept, the main thread's first counts are zeros: {first:?}");
    assert!(store.recount().unwrap().tabs.iter().any(|t| t.unread > 0), "the store holds unread mail (the test's own premise)");
    settle_as(&store, true, "S5r1.2");
}

/// S5r1.4, the lead's condition 2 (answer of 27 Nov on S5): a kept file whose tabs differ from the store's (it names a tab the store
/// does not have) counts as nothing kept: zeros at once on the main thread, then the announcement.
#[test]
fn s5r1_4_a_kept_file_whose_tabs_differ_from_the_stores_counts_as_nothing_kept() {
    let t = TempStore::new("r1-tabs");
    quiet_store_with_mail(&t.store, "S5r1.4 tabs");
    kept_by_hand(&t.store, &["zz-a-tab-gone"], "primary\t4242\t7\nend\n");
    opened_answers_zeros_then_settles(t.store.path(), "S5r1.4 tabs");
}

/// S5r1.4, condition 2: a kept file with the store's tabs whose tally line does not parse counts as nothing kept.
#[test]
fn s5r1_4_a_kept_file_that_does_not_parse_counts_as_nothing_kept() {
    let t = TempStore::new("r1-parse");
    quiet_store_with_mail(&t.store, "S5r1.4 parse");
    kept_by_hand(&t.store, &[], "primary\tforty-two\t7\nend\n");
    opened_answers_zeros_then_settles(t.store.path(), "S5r1.4 parse");
}

/// S5r1.4, condition 1: a file cut short (its tally lines with the store's tabs, but no last line `end`, as a power loss may leave
/// it) counts as nothing kept.
#[test]
fn s5r1_4_a_kept_file_cut_short_counts_as_nothing_kept() {
    let t = TempStore::new("r1-short");
    quiet_store_with_mail(&t.store, "S5r1.4 short");
    kept_by_hand(&t.store, &[], "primary\t4242\t7\n");
    opened_answers_zeros_then_settles(t.store.path(), "S5r1.4 short");
}

/// S5r1.4, condition 3: the database file removed (with its -wal and -shm) while the file kept beside it stays: the new database at the
/// same path keeps nothing of the old one's tally (zeros at once, then the announcement).
#[test]
fn s5r1_4_a_new_database_at_the_same_path_keeps_nothing_of_the_removed_ones_tally() {
    let dir = TempDir::new("r1-new-file");
    let path = dir.0.join("whoosh.sqlite");
    {
        let old = Store::open(&path).unwrap();
        quiet_store_with_mail(&old, "S5r1.4 removed");
        assert!(old.recount().unwrap().tabs.iter().any(|t| t.unread > 0), "the old store holds unread mail (the test's own premise)");
    }
    assert!(kept_beside(&path).exists(), "the closed store kept its tally beside its file (the test's own premise)");
    for end in ["", "-wal", "-shm"] {
        let mut f = path.as_os_str().to_owned();
        f.push(end);
        let _ = std::fs::remove_file(PathBuf::from(f));
    }
    assert!(!path.exists(), "the database file is removed (the test's own premise)");
    opened_answers_zeros_then_settles(&path, "S5r1.4 removed");
}

/// S5r1.4, the file as the store itself writes it: a store closed with a tally and opened again answers its first counts on the main
/// thread from the kept file, at once, and they equal `recount()` (nothing moved between the close and the open).
#[test]
fn s5r1_4_a_store_closed_and_opened_again_answers_the_tally_it_kept_at_its_close() {
    let dir = TempDir::new("r1-again");
    let path = dir.0.join("whoosh.sqlite");
    {
        let old = Store::open(&path).unwrap();
        quiet_store_with_mail(&old, "S5r1.4 again");
    }
    assert!(kept_beside(&path).exists(), "the closed store kept its tally beside its file (the test's own premise)");
    let store = Arc::new(Store::open(&path).unwrap());
    let start = Instant::now();
    let first = store.counts_as(true).unwrap();
    let took = start.elapsed();
    assert!(took < Duration::from_millis(50), "S5r1.4 again: the main thread's first counts waited: {took:?}");
    assert!(first.tabs.iter().any(|t| t.unread > 0), "S5r1.4 again: the first counts are the kept tally, not zeros: {first:?}");
    assert_eq!(first, store.recount().unwrap(), "S5r1.4 again: the kept tally equals the mail (nothing moved since the close)");
}

/// S5.3: a `set_bodies` of a batch whose plain write takes seconds leaves no slow write whose run passes two slices, and a write
/// started beside it waits (and runs) under 100 ms.
#[test]
fn s5_3_set_bodies_in_slices_no_write_runs_past_two_slices_and_a_write_beside_it_waits_under_100_ms() {
    let t = TempStore::new("bodies");
    accounts(&t.store, 2);
    inbox_messages(&t.store, 300, 2);
    slow_rows(&t.store, 700, "UPDATE OF body_text ON message");
    let calls = recording_hook(&t.store);
    let bodies: Vec<BodyParts> = (0..300)
        .map(|i| BodyParts {
            message_id: format!("m{i:06}"), account_id: String::new(), folder: String::new(), remote_id: None,
            preview: format!("Body preview {i}"), body_text: Some(format!("Body {i}")), body_html: None, trackers_blocked: 0, prepared: None,
        })
        .collect();
    let s = t.store.clone();
    let batch = std::thread::spawn(move || s.set_bodies(bodies));
    std::thread::sleep(Duration::from_millis(150));
    let start = Instant::now();
    t.store.write(|_ctx| Ok(())).unwrap();
    let beside = start.elapsed();
    let written = batch.join().unwrap().unwrap();
    assert_eq!(written, 300, "S5.3: every body of the batch is written");
    assert!(beside < Duration::from_millis(100), "S5.3: a write beside set_bodies waited {beside:?}: the batch held the writer");
    let long: Vec<Seen> = calls.lock().unwrap().iter().filter(|s| s.kind == SlowKind::Write && s.run_ms > 2 * SLICE_MS).cloned().collect();
    assert!(long.is_empty(), "S5.3: set_bodies held the writer past two slices ({} ms): {long:?}", 2 * SLICE_MS);
}

/// S5.3: the same for `link_archived_copies`: its pairs found by a read, their places written in slices.
#[test]
fn s5_3_link_archived_copies_in_slices_no_write_runs_past_two_slices_and_a_write_beside_it_waits_under_100_ms() {
    let t = TempStore::new("link");
    accounts(&t.store, 1);
    let mut batch = Vec::new();
    for i in 0..300usize {
        let thread = format!("t{i:06}");
        let at = 1_700_000_000_000 + i as i64 * 1000;
        // the owner's archived row (INBOX, archived, no place) and the server's copy in Archive (same thread, date, sender, subject)
        batch.push(new_message(message(&format!("o{i:06}"), &thread, "acc-0", "sender@ext.test", at, crate::INBOX_FOLDER, true), None));
        batch.push(new_message(message(&format!("c{i:06}"), &thread, "acc-0", "sender@ext.test", at, "Archive", false), Some(format!("{}", 1000 + i))));
    }
    t.store.insert_messages(batch).unwrap();
    slow_rows(&t.store, 700, "INSERT ON message_location");
    let calls = recording_hook(&t.store);
    let s = t.store.clone();
    let link = std::thread::spawn(move || s.link_archived_copies("acc-0", "Archive", 7));
    std::thread::sleep(Duration::from_millis(150));
    let start = Instant::now();
    t.store.write(|_ctx| Ok(())).unwrap();
    let beside = start.elapsed();
    let linked = link.join().unwrap().unwrap();
    assert_eq!(linked, 300, "S5.3: every copy is linked to its archived row");
    assert!(beside < Duration::from_millis(100), "S5.3: a write beside link_archived_copies waited {beside:?}: the link held the writer");
    let long: Vec<Seen> = calls.lock().unwrap().iter().filter(|s| s.kind == SlowKind::Write && s.run_ms > 2 * SLICE_MS).cloned().collect();
    assert!(long.is_empty(), "S5.3: link_archived_copies held the writer past two slices ({} ms): {long:?}", 2 * SLICE_MS);
}

/// S5.1: a slow read and a slow write made on a spawned thread (never the process's main thread) say ` main=0` after `run_ms=`.
#[test]
fn s5_1_a_slow_line_from_a_spawned_thread_says_main_0() {
    let t = TempStore::new("main");
    let calls = recording_hook(&t.store);
    let s = t.store.clone();
    std::thread::spawn(move || {
        s.write(|_ctx| {
            std::thread::sleep(Duration::from_millis(contracts::constants::OPERATION_MS + 30));
            Ok(())
        })
        .unwrap();
    })
    .join()
    .unwrap();
    let seen = calls.lock().unwrap().clone();
    let write = seen.iter().find(|s| s.kind == SlowKind::Write).unwrap_or_else(|| panic!("S5.1: the slow write reached the hook: {seen:?}"));
    assert!(
        write.text.ends_with(&format!("run_ms={} main=0", write.run_ms)),
        "S5.1: the slow line says main=0 after run_ms= for a spawned thread: {:?} (wait {})",
        write.text,
        write.wait_ms
    );
}

/// S5.4, FACTS ONLY, not run by default: a store of N messages (WHOOSH_S5_MESSAGES, default 60,000) over A accounts
/// (WHOOSH_S5_ACCOUNTS, default 30), then `inbox_limit(50)` on the primary tab, cold (the first call after open) and warm, and the
/// query plan of its two statements. Run: `cargo test -p store --lib s5_4_inbox_limit_bench -- --ignored --nocapture`.
#[test]
#[ignore]
fn s5_4_inbox_limit_bench() -> Result<(), StoreError> {
    let n: usize = std::env::var("WHOOSH_S5_MESSAGES").ok().and_then(|v| v.parse().ok()).unwrap_or(60_000);
    let a: usize = std::env::var("WHOOSH_S5_ACCOUNTS").ok().and_then(|v| v.parse().ok()).unwrap_or(30);
    let t = TempStore::new("bench");
    accounts(&t.store, a);
    let built = Instant::now();
    inbox_messages(&t.store, n, a);
    println!("s5.4: built {n} messages over {a} accounts in {:?}", built.elapsed());
    let path = t.store.path().to_path_buf();
    let query = InboxQuery { tab_id: "primary".into(), account_id: None, label_id: None, mailbox: None, account_ids: vec![], filters: vec![], smart_folder_id: None };
    let reopened = Store::open(&path)?;
    let cold = Instant::now();
    let rows = reopened.inbox_limit(&query, 50)?;
    let cold = cold.elapsed();
    let warm = Instant::now();
    let again = reopened.inbox_limit(&query, 50)?;
    let warm = warm.elapsed();
    println!("s5.4: inbox_limit(50) cold {cold:?} ({} rows), warm {warm:?} ({} rows)", rows.len(), again.len());
    let c = rusqlite::Connection::open(&path)?;
    use rusqlite::types::Value;
    let text = |s: &str| Value::Text(s.to_string());
    for (name, sql, values) in [
        ("pinned", crate::read::inbox_pinned_sql(), vec![text("primary"), text("primary"), Value::Null, Value::Null, Value::Integer(50)]),
        ("walk", crate::read::inbox_walk_sql(), vec![text("primary"), text("primary"), text("acc-0"), Value::Null, Value::Integer(50)]),
    ] {
        let mut st = c.prepare(&format!("EXPLAIN QUERY PLAN {sql}"))?;
        let plan: Vec<String> = st
            .query_map(rusqlite::params_from_iter(values.iter()), |r| Ok(format!("{} {} {}", r.get::<_, i64>(0)?, r.get::<_, i64>(1)?, r.get::<_, String>(3)?)))?
            .collect::<Result<_, _>>()?;
        println!("s5.4: plan of the {name} statement:\n  {}", plan.join("\n  "));
    }
    Ok(())
}
