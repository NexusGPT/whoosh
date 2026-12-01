//! Unit S2 (the lead's ruling, 24 Nov 2026): the store names each slow operation to ONE hook, by its call site, with the wait
//! and the run in milliseconds. Made-up data only. Tests 1, 2, 3 and 5 of ruling S2.8 (test 4 is the engine's:
//! core/crates/engine/tests/engine_slow_ops.rs). Inside the crate because a read goes through the private `Store::read`.
use crate::{SlowKind, SlowOp, Store, StoreError, WriteCtx};
use contracts::constants::{OPERATION_MS, SLOW_LINES_PER_MINUTE};
use rusqlite::Connection;
use std::path::PathBuf;
use std::sync::{mpsc, Arc, Mutex};
use std::time::Duration;

/// One hook call, copied out of the `SlowOp` the hook received.
#[derive(Clone, Debug, PartialEq)]
struct Seen {
    kind: SlowKind,
    file: String,
    line: u32,
    wait_ms: u64,
    run_ms: u64,
    suppressed: u64,
    text: String,
    suppressed_text: Option<String>,
}

type Calls = Arc<Mutex<Vec<Seen>>>;

/// A store in a fresh folder of the system's temporary space; the folder goes when the test ends.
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
        let dir =
            std::env::temp_dir().join(format!("whoosh-slow-{tag}-{}-{n}-{nanos}", std::process::id()));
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

fn recording_hook(store: &Store) -> Calls {
    let calls: Calls = Arc::new(Mutex::new(Vec::new()));
    let sink = calls.clone();
    let set = store.set_slow_hook(Box::new(move |op: &SlowOp| {
        sink.lock().unwrap().push(Seen {
            kind: op.kind,
            file: op.file_name().to_string(),
            line: op.at.line(),
            wait_ms: op.wait_ms,
            run_ms: op.run_ms,
            suppressed: op.suppressed,
            text: op.text(),
            suppressed_text: op.suppressed_text(),
        })
    }));
    assert!(set, "the hook is set once, on a store that had none");
    calls
}

fn slow() -> Duration {
    Duration::from_millis(OPERATION_MS + 30)
}

fn slow_read(_c: &Connection) -> Result<(), StoreError> {
    std::thread::sleep(slow());
    Ok(())
}

fn fast_read(_c: &Connection) -> Result<u8, StoreError> {
    Ok(7)
}

/// A write job that tells the test it started, then runs OPERATION_MS + 30 ms; with the line of its call site.
fn long_write(store: &Store, started: mpsc::Sender<()>) -> (u32, Result<u8, StoreError>) {
    let job = move |_ctx: &mut WriteCtx<'_>| {
        let _ = started.send(());
        std::thread::sleep(slow());
        Ok(11u8)
    };
    (line!(), store.write(job))
}

const THIS_FILE: &str = "slow_tests.rs";

/// S2.8 test 1: a read that runs OPERATION_MS + 30 ms reaches the hook as kind=read, by its run, naming this call site; a fast
/// read reaches no hook.
#[test]
fn a_slow_read_reaches_the_hook_by_its_call_site_and_a_fast_read_does_not() {
    let t = TempStore::new("read");
    let calls = recording_hook(&t.store);
    let (here, r) = (line!(), t.store.read(slow_read));
    r.unwrap();
    let seen = calls.lock().unwrap().clone();
    assert_eq!(seen.len(), 1, "one slow read, one hook call: {seen:?}");
    let op = &seen[0];
    assert_eq!(op.kind, SlowKind::Read, "{op:?}");
    assert!(
        op.run_ms >= OPERATION_MS,
        "the run is at least OPERATION_MS: {op:?}"
    );
    assert_eq!(
        (op.file.as_str(), op.line),
        (THIS_FILE, here),
        "at= names this test's own call site: {op:?}"
    );
    assert_eq!(
        op.text,
        format!(
            "slow: kind=read at={THIS_FILE}:{here} wait_ms={} run_ms={} main=0",
            op.wait_ms, op.run_ms
        )
    );
    assert_eq!(op.suppressed, 0, "{op:?}");
    assert_eq!(
        t.store.read(fast_read).unwrap(),
        7,
        "a timed read returns what its closure returns"
    );
    assert_eq!(
        calls.lock().unwrap().len(),
        1,
        "a fast read reaches no hook"
    );
}

/// S2.8 test 2: a write handed in behind a job that runs OPERATION_MS + 30 ms reaches the hook as kind=write by its wait; the
/// first job reaches it by its run.
#[test]
fn a_write_behind_a_long_job_reaches_the_hook_by_its_wait_and_the_long_job_by_its_run() {
    let t = TempStore::new("write");
    let calls = recording_hook(&t.store);
    let (started_tx, started_rx) = mpsc::channel::<()>();
    let first_store = t.store.clone();
    let first = std::thread::spawn(move || long_write(&first_store, started_tx));
    started_rx
        .recv()
        .expect("the first job starts on the writer");
    let (here, second) = (line!(), t.store.write(|_ctx| Ok(22u8)));
    assert_eq!(
        second.unwrap(),
        22,
        "a timed write returns what its closure returns"
    );
    let (first_line, first_value) = first.join().unwrap();
    assert_eq!(first_value.unwrap(), 11);
    // the writer runs one job at a time: once this fast write returned, the two jobs before it have reported
    t.store.write(|_ctx| Ok(())).unwrap();
    let seen = calls.lock().unwrap().clone();
    assert_eq!(
        seen.len(),
        2,
        "the long job and the job behind it, nothing else: {seen:?}"
    );
    let long = seen
        .iter()
        .find(|s| s.line == first_line)
        .unwrap_or_else(|| panic!("no call at line {first_line}: {seen:?}"));
    let behind = seen
        .iter()
        .find(|s| s.line == here)
        .unwrap_or_else(|| panic!("no call at line {here}: {seen:?}"));
    for op in [long, behind] {
        assert_eq!(op.kind, SlowKind::Write, "{op:?}");
        assert_eq!(op.file, THIS_FILE, "{op:?}");
        assert_eq!(
            op.text,
            format!(
                "slow: kind=write at={THIS_FILE}:{} wait_ms={} run_ms={} main=0",
                op.line, op.wait_ms, op.run_ms
            )
        );
    }
    assert!(
        long.run_ms >= OPERATION_MS,
        "the long job reaches the hook by its run: {long:?}"
    );
    assert!(
        behind.wait_ms >= OPERATION_MS - 10,
        "the job behind it reaches the hook by its wait: {behind:?}"
    );
}

/// S2.8 test 3: SLOW_LINES_PER_MINUTE + 5 slow operations inside one minute give SLOW_LINES_PER_MINUTE hook calls; the next
/// minute's first slow operation carries suppressed=5. The limiter's minute is the test's input (no sleep).
#[test]
fn past_the_limit_in_a_minute_slow_operations_are_counted_and_named_by_the_next_minutes_first() {
    let t = TempStore::new("limit");
    let calls = recording_hook(&t.store);
    let at = std::panic::Location::caller();
    let limit = SLOW_LINES_PER_MINUTE;
    for i in 0..limit + 5 {
        t.store
            .slow
            .report(SlowKind::Read, at, 0, OPERATION_MS + i, false, 7);
    }
    let seen = calls.lock().unwrap().clone();
    assert_eq!(
        seen.len() as u64,
        limit,
        "SLOW_LINES_PER_MINUTE calls in one minute: {}",
        seen.len()
    );
    assert!(
        seen.iter()
            .all(|s| s.suppressed == 0 && s.suppressed_text.is_none()),
        "nothing suppressed yet"
    );
    t.store.slow.report(SlowKind::Write, at, OPERATION_MS, 1, false, 8);
    let seen = calls.lock().unwrap().clone();
    assert_eq!(
        seen.len() as u64,
        limit + 1,
        "the next minute's first slow operation reaches the hook"
    );
    let next = seen.last().unwrap();
    assert_eq!(next.suppressed, 5, "{next:?}");
    assert_eq!(
        next.suppressed_text.as_deref(),
        Some("slow: suppressed=5"),
        "{next:?}"
    );
    assert_eq!(
        (next.kind, next.wait_ms, next.run_ms),
        (SlowKind::Write, OPERATION_MS, 1),
        "{next:?}"
    );
    t.store.slow.report(SlowKind::Read, at, 0, OPERATION_MS, false, 8);
    let after = calls.lock().unwrap().last().unwrap().clone();
    assert_eq!(
        (after.suppressed, after.suppressed_text),
        (0, None),
        "the count is named once"
    );
}

/// S2.8 test 5: with no hook set, the same slow operations write nothing, keep nothing for a later hook, and do not panic.
#[test]
fn with_no_hook_slow_operations_write_nothing_keep_nothing_and_do_not_panic() {
    let t = TempStore::new("nohook");
    t.store.read(slow_read).unwrap();
    t.store
        .write(|_ctx| {
            std::thread::sleep(slow());
            Ok(())
        })
        .unwrap();
    let at = std::panic::Location::caller();
    for _ in 0..SLOW_LINES_PER_MINUTE + 5 {
        t.store
            .slow
            .report(SlowKind::Write, at, OPERATION_MS, OPERATION_MS, false, 0);
    }
    let mut files: Vec<String> = std::fs::read_dir(&t.dir)
        .unwrap()
        .map(|e| e.unwrap().file_name().to_string_lossy().into_owned())
        .collect();
    files.sort();
    assert!(
        files.iter().all(|f| f.starts_with("whoosh.sqlite")),
        "the store writes no file of its own: {files:?}"
    );
    // a hook set afterwards receives nothing that happened before it: no buffer
    let calls = recording_hook(&t.store);
    assert_eq!(t.store.read(fast_read).unwrap(), 7);
    t.store.write(|_ctx| Ok(())).unwrap();
    let seen = calls.lock().unwrap().clone();
    assert!(
        seen.is_empty(),
        "nothing was kept for a later hook: {seen:?}"
    );
}
