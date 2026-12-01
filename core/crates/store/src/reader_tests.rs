//! Unit S4 (the lead's ruling, 24 Nov 2026): two reader connections, one only the main thread uses, one for every other thread, so
//! a read the screen makes never waits behind a background read (ruling S4.1), both see every committed write (S4.2), the slow hook
//! names a slow read of each reader with the wait for the connection it used (S4.2, S4.5 test 4), and the main reader's page cache
//! is a quarter of the other's (S4.4). Made-up data only. Inside the crate because a read goes through the private `Store::read`.
//! The reader is the tests' input (`read_on`): tests never run on the app's main thread.
use crate::{Reader, SlowKind, SlowOp, Store, StoreError};
use contracts::constants::OPERATION_MS;
use rusqlite::Connection;
use std::path::PathBuf;
use std::sync::{mpsc, Arc, Mutex};
use std::time::{Duration, Instant};

/// How long a background read holds its connection in these tests (ruling S4.5 test 1).
const HOLD: Duration = Duration::from_millis(300);
const THIS_FILE: &str = "reader_tests.rs";

struct TempStore {
    dir: PathBuf,
    store: Arc<Store>,
}

impl TempStore {
    fn new(tag: &str) -> TempStore {
        let nanos = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        // TN1: a number per folder of this program beside the clock (two tests on two threads drew one name under load)
        static NEXT_DIR: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        let n = NEXT_DIR.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!(
            "whoosh-reader-{tag}-{}-{n}-{nanos}",
            std::process::id()
        ));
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

/// A read on `reader` from another thread that tells the test it holds its connection, then holds it for HOLD.
fn hold(store: &Arc<Store>, reader: Reader) -> std::thread::JoinHandle<()> {
    let (tx, rx) = mpsc::channel::<()>();
    let s = store.clone();
    let h = std::thread::spawn(move || {
        s.read_on(reader, move |_c: &Connection| {
            let _ = tx.send(());
            std::thread::sleep(HOLD);
            Ok(())
        })
        .unwrap();
    });
    rx.recv().expect("the holding read started");
    h
}

fn one(c: &Connection) -> Result<i64, StoreError> {
    Ok(c.query_row("SELECT 1", [], |r| r.get(0))?)
}

/// S4.5 test 1: while a background read holds its connection for 300 ms, a main read returns in under OPERATION_MS (50 ms).
#[test]
fn a_main_read_returns_under_50_ms_while_a_background_read_holds_its_connection_300_ms() {
    let t = TempStore::new("main-free");
    let held = hold(&t.store, Reader::Background);
    let start = Instant::now();
    let value = t.store.read_on(Reader::Main, one).unwrap();
    let took = start.elapsed();
    held.join().unwrap();
    assert_eq!(value, 1, "the main read answers what its closure answers");
    assert!(
        took < Duration::from_millis(OPERATION_MS),
        "the main read waited behind the background read: {took:?}"
    );
}

/// S4.1 the other way round: while a main read holds its connection for 300 ms, a background read returns in under 50 ms.
#[test]
fn a_background_read_returns_under_50_ms_while_a_main_read_holds_its_connection_300_ms() {
    let t = TempStore::new("bg-free");
    let held = hold(&t.store, Reader::Main);
    let start = Instant::now();
    let value = t.store.read_on(Reader::Background, one).unwrap();
    let took = start.elapsed();
    held.join().unwrap();
    assert_eq!(value, 1);
    assert!(
        took < Duration::from_millis(OPERATION_MS),
        "the background read waited behind the main read: {took:?}"
    );
}

/// S4.1: `Store::read` picks the reader by the calling thread; a thread the test spawns is not the app's main thread, so its read
/// uses the background connection and waits for a background read that holds it (and the main connection stays free).
#[test]
fn a_read_from_a_spawned_thread_uses_the_background_reader() {
    assert_eq!(
        std::thread::spawn(Reader::of_this_thread).join().unwrap(),
        Reader::Background
    );
    let t = TempStore::new("pick");
    let held = hold(&t.store, Reader::Background);
    let s = t.store.clone();
    let took = std::thread::spawn(move || {
        let start = Instant::now();
        s.read(one).unwrap();
        start.elapsed()
    })
    .join()
    .unwrap();
    held.join().unwrap();
    assert!(
        took >= HOLD - Duration::from_millis(60),
        "the spawned thread's read did not use the held background reader: {took:?}"
    );
}

fn account_ids(c: &Connection) -> Result<Vec<String>, StoreError> {
    let mut st = c.prepare("SELECT id FROM account ORDER BY id")?;
    let rows = st.query_map([], |r| r.get::<_, String>(0))?;
    Ok(rows.collect::<Result<Vec<_>, _>>()?)
}

fn add_made_up_account(store: &Store, id: &'static str, sort: i64) {
    store
        .write(move |ctx| {
            ctx.tx.execute(
                "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms) \
                 VALUES (?1, ?1 || '@example.test', 'imap', 'Made up', '#336699', ?2, 'manual', 'svc' || char(31) || ?1, 0)",
                rusqlite::params![id, sort],
            )?;
            Ok(())
        })
        .unwrap();
}

/// S4.5 test 2 (S4.2, WAL): a row written and committed is read by both readers, each opened before the write, and a second
/// write is seen by both after each has read once.
#[test]
fn a_committed_row_is_read_by_both_readers() {
    let t = TempStore::new("both");
    assert_eq!(
        t.store.read_on(Reader::Main, account_ids).unwrap(),
        Vec::<String>::new()
    );
    assert_eq!(
        t.store.read_on(Reader::Background, account_ids).unwrap(),
        Vec::<String>::new()
    );
    add_made_up_account(&t.store, "acc-made-up-1", 0);
    assert_eq!(
        t.store.read_on(Reader::Main, account_ids).unwrap(),
        vec!["acc-made-up-1".to_string()],
        "the main reader"
    );
    assert_eq!(
        t.store.read_on(Reader::Background, account_ids).unwrap(),
        vec!["acc-made-up-1".to_string()],
        "the background reader"
    );
    add_made_up_account(&t.store, "acc-made-up-2", 1);
    let both = vec!["acc-made-up-1".to_string(), "acc-made-up-2".to_string()];
    assert_eq!(
        t.store.read_on(Reader::Main, account_ids).unwrap(),
        both,
        "the main reader, second write"
    );
    assert_eq!(
        t.store.read_on(Reader::Background, account_ids).unwrap(),
        both,
        "the background reader, second write"
    );
}

#[derive(Clone, Debug)]
struct Seen {
    kind: SlowKind,
    file: String,
    line: u32,
    wait_ms: u64,
    run_ms: u64,
    text: String,
}

fn recording_hook(store: &Store) -> Arc<Mutex<Vec<Seen>>> {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let sink = calls.clone();
    assert!(store.set_slow_hook(Box::new(move |op: &SlowOp| {
        sink.lock().unwrap().push(Seen {
            kind: op.kind,
            file: op.file_name().to_string(),
            line: op.at.line(),
            wait_ms: op.wait_ms,
            run_ms: op.run_ms,
            text: op.text(),
        })
    })));
    calls
}

fn slow_read(_c: &Connection) -> Result<(), StoreError> {
    std::thread::sleep(Duration::from_millis(OPERATION_MS + 30));
    Ok(())
}

/// S4.5 test 4: the slow hook still names a slow read of each reader by its call site: `kind=read-main` for the main reader,
/// `kind=read` (the word unit S2 gave every read) for the background reader.
#[test]
fn the_slow_hook_names_a_slow_read_of_each_reader() {
    let t = TempStore::new("slow-kinds");
    let calls = recording_hook(&t.store);
    let (main_line, r) = (line!(), t.store.read_on(Reader::Main, slow_read));
    r.unwrap();
    let (bg_line, r) = (line!(), t.store.read_on(Reader::Background, slow_read));
    r.unwrap();
    let seen = calls.lock().unwrap().clone();
    assert_eq!(seen.len(), 2, "two slow reads, two hook calls: {seen:?}");
    let main = &seen[0];
    let bg = &seen[1];
    assert_eq!(
        (main.kind, main.file.as_str(), main.line),
        (SlowKind::ReadMain, THIS_FILE, main_line),
        "{main:?}"
    );
    assert_eq!(
        (bg.kind, bg.file.as_str(), bg.line),
        (SlowKind::Read, THIS_FILE, bg_line),
        "{bg:?}"
    );
    assert_eq!(
        main.text,
        format!(
            "slow: kind=read-main at={THIS_FILE}:{main_line} wait_ms={} run_ms={} main=0",   // S5.1: the calling thread, a test's
            main.wait_ms, main.run_ms
        )
    );
    assert_eq!(
        bg.text,
        format!(
            "slow: kind=read at={THIS_FILE}:{bg_line} wait_ms={} run_ms={} main=0",
            bg.wait_ms, bg.run_ms
        )
    );
    assert!(
        main.run_ms >= OPERATION_MS && bg.run_ms >= OPERATION_MS,
        "{seen:?}"
    );
}

/// S4.2: wait_ms is the wait for the connection the read used: a background read behind a held background reader reaches the
/// hook by its wait; a main read at the same time waits for nothing and reaches no hook.
#[test]
fn wait_ms_is_the_wait_for_the_connection_the_read_used() {
    let t = TempStore::new("slow-wait");
    let calls = recording_hook(&t.store);
    let held = hold(&t.store, Reader::Background);
    t.store.read_on(Reader::Main, one).unwrap();
    let (here, r) = (line!(), t.store.read_on(Reader::Background, one));
    r.unwrap();
    held.join().unwrap();
    let seen = calls.lock().unwrap().clone();
    let behind: Vec<&Seen> = seen
        .iter()
        .filter(|s| s.file == THIS_FILE && s.line == here)
        .collect();
    assert_eq!(
        behind.len(),
        1,
        "the read behind the held reader reaches the hook once: {seen:?}"
    );
    assert_eq!(behind[0].kind, SlowKind::Read, "{seen:?}");
    assert!(behind[0].wait_ms >= OPERATION_MS, "by its wait: {seen:?}");
    assert!(
        seen.iter().all(|s| s.kind != SlowKind::ReadMain),
        "the main read waited for nothing: {seen:?}"
    );
}

fn cache_size(c: &Connection) -> Result<i64, StoreError> {
    Ok(c.query_row("PRAGMA cache_size", [], |r| r.get(0))?)
}

/// S4.4: the main reader's page cache is a quarter of the background reader's (both in KiB, negative in SQLite's pragma).
#[test]
fn the_main_readers_page_cache_is_a_quarter_of_the_background_readers() {
    let t = TempStore::new("cache");
    let main = t.store.read_on(Reader::Main, cache_size).unwrap();
    let bg = t.store.read_on(Reader::Background, cache_size).unwrap();
    assert!(bg < 0, "a size in KiB: {bg}");
    assert_eq!(main * 4, bg, "main {main}, background {bg}");
}
