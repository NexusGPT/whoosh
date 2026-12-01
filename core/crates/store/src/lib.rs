//! The Whoosh store: SQLite behind one writer thread.
//!
//! - Single writer: every write is a job on one thread that owns the only write connection (`writer.rs`).
//! - WAL: readers (`Store::inbox`, `counts`, `thread`, ...) use their own read-only connection and never wait for a write.
//! - Change feed: one `TableChange` per touched table per commit, and the contract's Inbox, Counts and Thread
//!   streams fed from the same commit, one event per stream (`changes.rs`, `writer.rs`).
//! - Schema: the migrations crate's runner, included by path. See docs/lanes/core-store.md "## Contract deltas"
//!   for the Cargo dependency line that replaces the include.
//!
//! Third-party code: rusqlite (MIT) with the bundled SQLite (public domain). Nothing is copied.

#[path = "../migrations/src/lib.rs"]
pub mod migrations;

// ai-settings-core: providers, agents and the speech engine over migration 0001 (docs/lanes/ai-settings-core.md)
pub mod ai_settings;
pub mod app_settings;
mod changes;
mod contacts;
// lane real-notes: private notes, MCP grants/server/approvals (docs/lanes/real-notes.md)
mod notes_mcp;
mod delta10;
mod delta12;
mod realcore;
mod delta15;
mod import_rows;
mod junk;
mod reminders;
pub mod counts;
mod error;
mod label_meta;
mod labels;
mod moves;
mod ops;
mod open;
mod page;
mod place;
mod pending;
pub mod read;
// unit S5.2: the tally's recompute on a reader (recount.rs)
mod recount;
// delta 20: AI replies settings over migration 0013 (docs/lanes/replies-settings.md)
mod replies;
mod reply_to;
mod seed;
mod setup;
// unit S2: the slow-operation hook (slow.rs)
mod slow;
mod thread_headers;
// fix-aicore: the reader's thread summary over migration 0030 (thread_summary.rs)
pub mod thread_summary;
mod voice;
mod writer;
// unit S2: the slow-operation hook's tests (S2.8 tests 1, 2, 3 and 5); inside the crate for the private `Store::read`
#[cfg(test)]
mod slow_tests;
// unit S4: the two readers' tests (S4.5 tests 1, 2 and 4, S4.1, S4.2, S4.4); inside the crate for the private `Store::read_on`
#[cfg(test)]
mod reader_tests;
// unit S5: the store never makes the main thread wait (S5.1 to S5.4); inside the crate as the two above
#[cfg(test)]
mod store_waits_tests;

pub use changes::{streams_for_table, TableChange, TableSink};
pub use error::StoreError;
pub use pending::{NewPending, PendingRow};
pub use junk::{JunkLesson, JunkState, JunkText, StoredJunkModel};
pub use contacts::{ContactRecord, MergeResult};
pub use notes_mcp::{McpApprovalRow, NoteFull, Refusal};
pub use label_meta::{decided_by_columns, decided_by_from, decode_conditions, encode_conditions, SET_ASIDE_MODEL, WAITING_MODEL};
pub use labels::{all_labels, find_label, get_label, new_id, EnsuredLabel, LabelRecord, NewLabel};
pub use moves::AccountMove;
pub use place::ServerPlace;
pub use ops::NewMessage;
pub use page::FolderProgress;
pub use read::{SnoozedRow, INBOX_FOLDER, INBOX_PAGE_ROWS};
pub use realcore::{attachment_row_id, AttachmentIn, AttachmentSource, BodyParts, StoredView, SyncAccount, SyncStateRow};
pub use reminders::ReminderFacts;
pub use seed::{default_tab_names, tab_id};
pub use setup::{CachedDetection, MessageLocation};
pub use slow::{SlowHook, SlowKind, SlowOp};
pub use reply_to::ReplyTo;
pub use thread_headers::{bracketed, ThreadHeaders};
pub use voice::{voice_refresh_days, VoiceProfile};
pub use writer::WriteCtx;

use changes::Bus;
use contracts::{Counts, EventSink, InboxQuery, InboxRow, MailThread, StreamKind};
use rusqlite::Connection;
use std::path::{Path, PathBuf};
use slow::Slow;
use std::panic::Location;
use std::sync::mpsc;
use std::sync::{Arc, Mutex, TryLockError};
use std::thread::JoinHandle;
use std::time::Instant;
use writer::{Job, SharedTally, Touched, WriterState};

/// Unit S4.1 (the lead's ruling, 24 Nov 2026): which of the store's two read connections a read uses. The main thread has one of its
/// own, so a read the screen makes never waits behind a background read (the owner's iPhone: up to 747 ms), and the other way round.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Reader {
    /// The app's main thread (AppKit, UIKit, SwiftUI and the main queue run on it).
    Main,
    /// Every other thread: the engine's workers, the sync, the crawl, the app's own background queues.
    Background,
}

impl Reader {
    /// The reader of the calling thread. On Apple platforms `pthread_main_np()` (libSystem, macOS and iOS alike) answers 1 on the
    /// thread the process started on, which is the thread the system runs the app's main run loop and main dispatch queue on; a
    /// Swift call into the core runs on the caller's own thread, so a read the screen asks for from the main thread lands here as
    /// `Main`. It reads a field of the thread's own pthread record: no lock, no system call. Rust's thread name cannot tell it: a
    /// Swift app's main thread was not started by Rust's `main` and has no name. Elsewhere (the tests' own platform when it is not
    /// Apple's) every thread is `Background`.
    pub fn of_this_thread() -> Reader {
        if is_main_thread() {
            Reader::Main
        } else {
            Reader::Background
        }
    }
}

#[cfg(target_vendor = "apple")]
pub(crate) fn is_main_thread() -> bool {
    extern "C" {
        fn pthread_main_np() -> std::os::raw::c_int;
    }
    // SAFETY: pthread_main_np takes no argument, touches no memory of ours and only reads the calling thread's own record.
    unsafe { pthread_main_np() == 1 }
}

#[cfg(not(target_vendor = "apple"))]
pub(crate) fn is_main_thread() -> bool {
    false
}

pub struct Store {
    path: PathBuf,
    /// The writer's channel; shared with the tally's recompute (S5.2), which hands its set job in on it. None once closed.
    jobs: recount::Jobs,
    handle: Mutex<Option<JoinHandle<()>>>,
    /// Unit S4.1: the read connection only the main thread uses (`Reader::Main`).
    main_reader: Mutex<Connection>,
    /// The read connection of every other thread (`Reader::Background`).
    reader: Mutex<Connection>,
    bus: Arc<Bus>,
    tally: SharedTally,
    slow: Arc<Slow>,
    /// Unit S5.2: the tally's recompute on a reader, the last tally held, the commits' generation.
    recount: Arc<recount::Recounter>,
}

impl Store {
    /// Open (and migrate, and seed the default tabs of) the database at `path`, and start the writer.
    pub fn open(path: &Path) -> Result<Store, StoreError> {
        // S5, condition 3 on the kept tally: a database file not there before this open is a new one; the file kept beside the old
        // one is removed (recount.rs `forget_kept`)
        let new_database = !path.exists();
        let mut conn = open::open_writer(path)?;
        seed::seed_split_tabs(&conn)?;
        let tabs = recount::store_tabs(&conn)?;
        let touched: Touched = Arc::new(Mutex::new(Default::default()));
        let hook_touched = touched.clone();
        conn.update_hook(Some(move |action: rusqlite::hooks::Action, _db: &str, table: &str, _row: i64| {
            let mut map = hook_touched.lock().unwrap_or_else(|e| e.into_inner());
            let entry = map.entry(table.to_string()).or_insert_with(|| TableChange { table: table.to_string(), ..Default::default() });
            match action {
                rusqlite::hooks::Action::SQLITE_INSERT => entry.inserts += 1,
                rusqlite::hooks::Action::SQLITE_DELETE => entry.deletes += 1,
                _ => entry.updates += 1,
            }
        }))?;
        let reader = open::open_reader(path)?;
        let main_reader = open::open_main_reader(path)?;
        let bus = Arc::new(Bus::default());
        let tally: SharedTally = Arc::new(Mutex::new(None));
        let (tx, rx) = mpsc::channel::<Job>();
        let jobs: recount::Jobs = Arc::new(Mutex::new(Some(tx)));
        let recount = Arc::new(recount::Recounter::new(path.to_path_buf(), jobs.clone(), tally.clone(), &tabs, new_database));
        let slow = Arc::new(Slow::new());
        let mut state = WriterState { conn, touched, bus: bus.clone(), tally: tally.clone(), slow: slow.clone(), recount: recount.clone(), held: Default::default() };
        let handle = std::thread::Builder::new()
            .name("whoosh-store-writer".into())
            .spawn(move || {
                while let Ok(job) = rx.recv() {
                    job(&mut state);
                }
            })
            .map_err(|e| StoreError::Invalid(format!("could not start the writer thread: {e}")))?;
        Ok(Store { path: path.to_path_buf(), jobs, handle: Mutex::new(Some(handle)), main_reader: Mutex::new(main_reader), reader: Mutex::new(reader), bus, tally, slow, recount })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// unit S2: the hook that hears of each read or write job past OPERATION_MS (slow.rs); set once, `false` when one was set.
    pub fn set_slow_hook(&self, hook: SlowHook) -> bool {
        self.slow.set(hook)
    }

    // unit S2: a job is timed from hand-in to its start (wait) and its run, and named by the caller of `write` or `submit`;
    // the reply goes first, so the caller never waits for the hook
    #[track_caller]
    fn submit<R: Send + 'static>(&self, f: impl FnOnce(&mut WriterState) -> R + Send + 'static) -> Result<R, StoreError> {
        let at = Location::caller();
        let main = is_main_thread();   // S5.1: the thread that hands the job in, read before the hand-over
        let (reply_tx, reply_rx) = mpsc::channel();
        let handed = Instant::now();
        let job: Job = Box::new(move |state| {
            let start = Instant::now();
            let value = f(state);
            let end = Instant::now();
            let _ = reply_tx.send(value);
            state.slow.check(SlowKind::Write, at, start.saturating_duration_since(handed), end.saturating_duration_since(start), main);
        });
        {
            let guard = self.jobs.lock().unwrap_or_else(|e| e.into_inner());
            guard.as_ref().ok_or(StoreError::WriterGone)?.send(job).map_err(|_| StoreError::WriterGone)?;
        }
        reply_rx.recv().map_err(|_| StoreError::WriterGone)
    }

    /// Run `f` as one transaction on the writer thread and wait for the commit. An `Err` (or a panic) undoes
    /// everything `f` did and publishes nothing.
    #[track_caller]
    pub fn write<R: Send + 'static>(&self, f: impl FnOnce(&mut WriteCtx<'_>) -> Result<R, StoreError> + Send + 'static) -> Result<R, StoreError> {
        self.submit(move |state| state.run(f))?
    }

    /// Unit S5.3: one slice of a long write (a transaction of its own, committed), its touched tables held for `publish_held`.
    #[track_caller]
    pub(crate) fn write_held<R: Send + 'static>(&self, f: impl FnOnce(&mut WriteCtx<'_>) -> Result<R, StoreError> + Send + 'static) -> Result<R, StoreError> {
        self.submit(move |state| state.run_held(f))?
    }

    /// Unit S5.3: the one announcement of a long write's slices, at its end.
    #[track_caller]
    pub(crate) fn publish_held(&self) -> Result<(), StoreError> {
        self.submit(|state| state.publish_held())?
    }

    // unit S4.1: a read uses the reader of the calling thread (`Reader::of_this_thread`)
    #[track_caller]
    fn read<R>(&self, f: impl FnOnce(&Connection) -> Result<R, StoreError>) -> Result<R, StoreError> {
        self.read_on(Reader::of_this_thread(), f)
    }

    // unit S2: the wait for the reader lock (read from the clock only when another holds the lock) and the run of `f`, named by
    // the caller; the lock is given back before the hook hears of a slow read. Unit S4.1: on the given reader (the tests' input;
    // `read` passes the calling thread's), the wait is the wait for that reader's lock (S4.2)
    #[track_caller]
    pub(crate) fn read_on<R>(&self, reader: Reader, f: impl FnOnce(&Connection) -> Result<R, StoreError>) -> Result<R, StoreError> {
        let at = Location::caller();
        let (lock, kind) = match reader {
            Reader::Main => (&self.main_reader, SlowKind::ReadMain),
            Reader::Background => (&self.reader, SlowKind::Read),
        };
        let (guard, asked) = match lock.try_lock() {
            Ok(guard) => (guard, None),
            Err(TryLockError::Poisoned(e)) => (e.into_inner(), None),
            Err(TryLockError::WouldBlock) => {
                let asked = Instant::now();
                (lock.lock().unwrap_or_else(|e| e.into_inner()), Some(asked))
            }
        };
        let start = Instant::now();
        let value = f(&guard);
        let end = Instant::now();
        drop(guard);
        let wait = asked.map(|asked| start.saturating_duration_since(asked)).unwrap_or_default();
        self.slow.check(kind, at, wait, end.saturating_duration_since(start), is_main_thread());   // S5.1: the calling thread
        value
    }

    /// The first page of one tab (INBOX_PAGE_ROWS rows): pinned first, then newest first.
    pub fn inbox(&self, query: &InboxQuery) -> Result<Vec<InboxRow>, StoreError> {
        self.read(|c| read::inbox(c, query, INBOX_PAGE_ROWS))
    }

    /// Like `inbox` with a row limit of the caller's choosing.
    pub fn inbox_limit(&self, query: &InboxQuery, limit: usize) -> Result<Vec<InboxRow>, StoreError> {
        self.read(|c| read::inbox(c, query, limit))
    }

    /// The list row of each message id, in the order given, whatever folder holds it (SPEC A141, `read::rows_for_messages`).
    pub fn rows_for_messages(&self, ids: &[String]) -> Result<Vec<InboxRow>, StoreError> {
        self.read(|c| read::rows_for_messages(c, ids))
    }

    pub fn thread(&self, thread_id: &str) -> Result<Option<MailThread>, StoreError> {
        self.read(|c| read::thread(c, thread_id))
    }

    pub fn snoozed(&self) -> Result<Vec<SnoozedRow>, StoreError> {
        self.read(read::snoozed)
    }

    pub fn next_snooze_return_ms(&self) -> Result<Option<i64>, StoreError> {
        self.read(read::next_snooze_return_ms)
    }

    pub fn pinned(&self) -> Result<Vec<InboxRow>, StoreError> {
        self.read(read::pinned)
    }

    /// The counts the app shows, served from the writer's tally. Unit S5.2: NEVER through the writer.
    /// - The tally known: built from it, as before.
    /// - Unknown on the process's MAIN thread (round 1, S5r1.1: the first call after open included): built at once from the last tally,
    ///   the one KEPT by the run before at the first call (S5r1.2; zeros when none was ever kept); the recompute asked on a reader
    ///   (recount.rs), announced on the Counts stream when it ends. Never a tally computed on the main thread.
    /// - Unknown on any other thread (which may wait; the other crates' tests read `counts()` right after a write): computed on the
    ///   CALLER's reader, as `recount` does, kept as the last tally and offered to the writer as the tally (one short job, not waited for).
    pub fn counts(&self) -> Result<Counts, StoreError> {
        self.counts_as(is_main_thread())
    }

    /// `counts`, with the main thread's answer as the tests' input (`main`).
    pub(crate) fn counts_as(&self, main: bool) -> Result<Counts, StoreError> {
        let known = self.tally.lock().unwrap_or_else(|e| e.into_inner()).clone();
        if let Some(tally) = known {
            return self.read(|c| counts::build(c, &tally));
        }
        if main {
            // S5r1.1: on the main thread NEVER a tally computed, the first call after open included: the kept (or last) tally at once,
            // zeros when none was ever kept (S5r1.2), the recompute asked off the caller, then announced
            self.recount.ask();
            let last = self.recount.last().unwrap_or_default();
            return self.read(|c| counts::build(c, &last));
        }
        let generation = self.recount.generation.load(std::sync::atomic::Ordering::SeqCst);
        let (fresh, counts) = self.read(|c| {
            let primary = read::primary_tab(c)?;
            let fresh = counts::recount(c, &primary)?;
            let counts = counts::build(c, &fresh)?;
            Ok((fresh, counts))
        })?;
        self.recount.offer(fresh, generation);
        Ok(counts)
    }

    /// The counts computed from scratch, bypassing the tally. The tally must always equal this.
    pub fn recount(&self) -> Result<Counts, StoreError> {
        self.read(|c| {
            let primary = read::primary_tab(c)?;
            counts::build(c, &counts::recount(c, &primary)?)
        })
    }

    pub fn subscribe(&self, stream: StreamKind, sink: Arc<dyn EventSink>) -> u64 {
        self.bus.subscribe(stream, sink)
    }

    /// The raw feed: one call per touched table per commit.
    pub fn subscribe_tables(&self, sink: TableSink) -> u64 {
        self.bus.subscribe_tables(sink)
    }

    pub fn unsubscribe(&self, subscription: u64) {
        self.bus.unsubscribe(subscription)
    }
}

impl Drop for Store {
    fn drop(&mut self) {
        // S5r1.2: the tally held at the close is kept for the next launch's first counts; written by the writer's last job, after
        // every write handed in before the close, on its connection (the tabs the file names are the store's then)
        {
            let jobs = self.jobs.lock().unwrap_or_else(|e| e.into_inner());
            if let Some(tx) = jobs.as_ref() {
                let recount = self.recount.clone();
                let job: Job = Box::new(move |st: &mut WriterState| {
                    let held = st.tally.lock().unwrap_or_else(|e| e.into_inner()).clone();
                    if let Some(tally) = held {
                        recount.write_kept(&st.conn, &tally);
                    }
                });
                let _ = tx.send(job);
            }
        }
        self.jobs.lock().unwrap_or_else(|e| e.into_inner()).take();
        if let Some(h) = self.handle.lock().unwrap_or_else(|e| e.into_inner()).take() {
            let _ = h.join();
        }
    }
}
