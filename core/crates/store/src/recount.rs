//! Unit S5.2 and S5.3 (the lead's order of 27 Nov 2026; the owner's phone: the tally recomputed on the writer thread for 1,747 ms
//! while `counts()` on the main thread waited for it): the tally's recompute is a READ, run on a reader's connection of its own
//! thread; only SETTING the tally touches the writer, as one short job.
//!
//! - `ask`: one recompute at a time, on a thread of its own, with a read-only connection opened for it (a reader's connection).
//! - The writer's `generation` moves at each commit that touched a table; the recompute reads it before its read starts, and its set
//!   job (on the writer, so no write runs between the check and the set) keeps the result only if no commit came since. Otherwise the
//!   read is made again after a pause as long as the read itself took (so a sync that writes without rest costs at most about half a
//!   reader), until the writes rest: then `counts()` equals `recount()`.
//! - When the tally is set, the store announces it on the Counts stream, the way a write announces its counts (writer.rs `publish`).
//! - `last`: the last tally the store held (kept when a write drops it, or read back at open): what `counts()` answers on the main
//!   thread while the tally is unknown.
//! - Round 1 (S5r1.2): KEPT ACROSS LAUNCHES. The tally is written to a small file beside the database (`<database>-counts`, one line per
//!   tab: id, unread, waiting, tab-separated) when a tally is set after a recompute (`run`'s set job, `offer`'s job) and when the store
//!   closes, never per message; it is read back at open as `last`. A file, not a table: no schema step (S5r1.3, the migrations' rule: "A
//!   database from a newer build is refused, never downgraded", so a migration would lock an older build out; and "the table list stays
//!   exactly the data map's"). Nothing kept, or a file that does not read: `last` is None and the main thread's counts are zeros.
//! - The lead's three conditions on the file (answer of 27 Nov 2026 on S5):
//!   1. written by a rename of a finished temporary file (`write_kept`): a crash never leaves half a file under the read name;
//!   2. a file that does not parse, or whose tabs differ from the store's, counts as nothing kept (`read_kept`): its first line names
//!      the store's tabs (the `split_tab` ids, sorted) as they were when it was written, and they must equal the store's at open;
//!   3. removed wherever the store's own file is removed or reset: no code of the app removes or resets the database file (the
//!      search is in the unit's notes); a database file that is NOT there when the store opens is a new one, so `Store::open` removes
//!      the file kept beside it (`forget_kept`) and nothing is kept; the rig's folders go whole, the kept file with them.
use crate::counts::{self, Tally};
use crate::read;
use crate::writer::{Job, SharedTally, WriterState};
use contracts::{CoreEvent, StreamKind};
use rusqlite::Connection;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::Sender;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// The writer's channel, shared: the store drops its sender at close by setting None (writer.rs's loop then ends).
pub type Jobs = Arc<Mutex<Option<Sender<Job>>>>;

/// The longest pause between two recomputes that a commit made stale.
const RETRY_PAUSE_MAX: Duration = Duration::from_secs(2);

pub struct Recounter {
    path: PathBuf,
    jobs: Jobs,
    tally: SharedTally,
    /// The last tally the store held (S5.2).
    pub last: Mutex<Option<Tally>>,
    /// Moved by the writer after each commit that touched a table (writer.rs `run`, `run_held`).
    pub generation: AtomicU64,
    busy: AtomicBool,
    /// Tests only: no recompute starts while set (store_waits_tests.rs, the main thread's answer from the last tally).
    #[cfg(test)]
    pub off: AtomicBool,
}

impl Recounter {
    /// `tabs`: the store's tabs at open (`store_tabs`); `new_database`: the database file was not there before this open (condition 3).
    pub fn new(path: PathBuf, jobs: Jobs, tally: SharedTally, tabs: &[String], new_database: bool) -> Recounter {
        let kept = if new_database {
            forget_kept(&path);
            None
        } else {
            read_kept(&kept_path(&path), tabs)   // S5r1.2: the tally of the run before
        };
        Recounter {
            path, jobs, tally, last: Mutex::new(kept), generation: AtomicU64::new(0), busy: AtomicBool::new(false),
            #[cfg(test)]
            off: AtomicBool::new(false),
        }
    }

    #[cfg(test)]
    fn is_off(&self) -> bool {
        self.off.load(Ordering::SeqCst)
    }

    #[cfg(not(test))]
    fn is_off(&self) -> bool {
        false
    }

    /// The last tally the store held, if any.
    pub fn last(&self) -> Option<Tally> {
        self.last.lock().unwrap_or_else(|e| e.into_inner()).clone()
    }

    pub fn keep_last(&self, tally: Tally) {
        *self.last.lock().unwrap_or_else(|e| e.into_inner()) = Some(tally);
    }

    /// Asks a recompute without waiting for it; nothing when one is under way.
    pub fn ask(self: &Arc<Self>) {
        if self.is_off() {
            return;
        }
        if self.busy.swap(true, Ordering::SeqCst) {
            return;
        }
        let me = self.clone();
        let started = std::thread::Builder::new().name("whoosh-store-recount".into()).spawn(move || me.run());
        if started.is_err() {
            self.busy.store(false, Ordering::SeqCst);
        }
    }

    /// A tally the caller computed on its own reader (`Store::counts`, no tally yet): kept as the last one, and set as the tally by one
    /// short job on the writer if no commit came since `generation` was read. The caller does not wait.
    pub fn offer(self: &Arc<Self>, fresh: Tally, generation: u64) {
        self.keep_last(fresh.clone());
        let me = self.clone();
        let job: Job = Box::new(move |st: &mut WriterState| {
            if me.generation.load(Ordering::SeqCst) == generation {
                let mut t = me.tally.lock().unwrap_or_else(|e| e.into_inner());
                if t.is_none() {
                    *t = Some(fresh.clone());
                    drop(t);
                    me.write_kept(&st.conn, &fresh);   // S5r1.2: a tally set is kept
                }
            }
        });
        self.post(job);
    }

    /// S5r1.2: the tally written beside the database (on the writer's connection, so the tabs named are the store's at this point).
    /// Condition 1: the whole text goes to a `.new` file, which is then renamed over the kept one: a crash leaves the old file or the
    /// new one, never half a file under the read name. The text ends with the line `end` (no sync is asked of the disk: a file the
    /// system cut short at a power loss lacks it and reads as nothing kept). A failed write keeps nothing new; the counts are announced
    /// as before.
    pub fn write_kept(&self, conn: &Connection, tally: &Tally) {
        let Ok(tabs) = store_tabs(conn) else { return };
        let Some(text) = kept_text(&tabs, tally) else { return };
        let path = kept_path(&self.path);
        let mut temp = path.clone().into_os_string();
        temp.push(".new");
        let temp = PathBuf::from(temp);
        if std::fs::write(&temp, text).is_ok() {
            let _ = std::fs::rename(&temp, &path);
        }
    }

    fn post(&self, job: Job) -> bool {
        let guard = self.jobs.lock().unwrap_or_else(|e| e.into_inner());
        match guard.as_ref() {
            Some(tx) => tx.send(job).is_ok(),
            None => false,
        }
    }

    /// The recompute, on this thread's own read-only connection; then the set job on the writer.
    fn run(self: Arc<Self>) {
        let generation = self.generation.load(Ordering::SeqCst);
        let began = Instant::now();
        let fresh = crate::open::open_reader(&self.path).and_then(|c| {
            let primary = read::primary_tab(&c)?;
            counts::recount(&c, &primary)
        });
        let took = began.elapsed();
        let Ok(fresh) = fresh else {
            self.busy.store(false, Ordering::SeqCst);
            return;
        };
        let me = self.clone();
        let job: Job = Box::new(move |st: &mut WriterState| {
            if me.generation.load(Ordering::SeqCst) != generation {
                // a commit came while the read ran: the read is made again, after a pause as long as it took
                let again = me.clone();
                let pause = took.min(RETRY_PAUSE_MAX);
                let respawned = std::thread::Builder::new().name("whoosh-store-recount".into()).spawn(move || {
                    std::thread::sleep(pause);
                    again.run();
                });
                if respawned.is_err() {
                    me.busy.store(false, Ordering::SeqCst);
                }
                return;
            }
            {
                let mut t = me.tally.lock().unwrap_or_else(|e| e.into_inner());
                *t = Some(fresh.clone());
            }
            me.keep_last(fresh.clone());
            me.write_kept(&st.conn, &fresh);   // S5r1.2: a tally set after a recompute is kept
            if let Ok(counts) = counts::build(&st.conn, &fresh) {
                st.bus.emit(StreamKind::Counts, CoreEvent::CountsChanged { counts });
            }
            me.busy.store(false, Ordering::SeqCst);
        });
        if !self.post(job) {
            self.busy.store(false, Ordering::SeqCst);
        }
    }
}

/// S5r1.2: `<database>-counts`, beside the database file.
fn kept_path(database: &Path) -> PathBuf {
    let mut p = database.as_os_str().to_owned();
    p.push("-counts");
    PathBuf::from(p)
}

/// Condition 3: the kept file of a database that is gone, removed (and its unfinished `.new`, if a crash left one).
fn forget_kept(database: &Path) {
    let path = kept_path(database);
    let mut temp = path.clone().into_os_string();
    temp.push(".new");
    let _ = std::fs::remove_file(&path);
    let _ = std::fs::remove_file(PathBuf::from(temp));
}

/// The store's tabs as the kept file names them: the `split_tab` ids, sorted.
pub(crate) fn store_tabs(conn: &Connection) -> Result<Vec<String>, crate::StoreError> {
    let mut st = conn.prepare_cached("SELECT id FROM split_tab ORDER BY id")?;
    let ids = st.query_map([], |r| r.get::<_, String>(0))?;
    Ok(ids.collect::<Result<Vec<_>, _>>()?)
}

/// The kept file's text: the first line `tabs` and the store's tab ids, tab-separated; then one line per tally entry (id, unread,
/// waiting); then the line `end`. None when a name holds a tab or a line break (such a file could not be read back as it was
/// written: nothing is kept).
fn kept_text(tabs: &[String], tally: &Tally) -> Option<String> {
    let plain = |s: &str| !s.contains('\t') && !s.contains('\n');
    if !tabs.iter().all(|t| plain(t.as_str())) || !tally.keys().all(|t| plain(t.as_str())) {
        return None;
    }
    let mut text = String::from("tabs");
    for tab in tabs {
        text.push('\t');
        text.push_str(tab);
    }
    text.push('\n');
    for (tab, (unread, waiting)) in tally {
        text.push_str(&format!("{tab}\t{unread}\t{waiting}\n"));
    }
    text.push_str("end\n");
    Some(text)
}

/// S5r1.2 and condition 2: the kept tally, or None (nothing kept) when no file is there, when its first line is not the `tabs` line,
/// when the tabs it names differ from the store's (`tabs`, at open), when it does not end with the line `end`, or when any other line
/// does not read (a tally is all or nothing).
fn read_kept(path: &Path, tabs: &[String]) -> Option<Tally> {
    let text = std::fs::read_to_string(path).ok()?;
    let mut lines = text.split('\n');
    let mut head = lines.next()?.split('\t');
    if head.next()? != "tabs" {
        return None;
    }
    let named: Vec<&str> = head.collect();
    if named.len() != tabs.len() || named.iter().zip(tabs).any(|(a, b)| *a != b.as_str()) {
        return None;
    }
    let body: Vec<&str> = lines.filter(|l| !l.is_empty()).collect();
    let (last, entries) = body.split_last()?;
    if *last != "end" {
        return None;
    }
    let mut tally = Tally::new();
    for line in entries {
        let mut parts = line.split('\t');
        let (tab, unread, waiting) = (parts.next()?, parts.next()?.parse::<i64>().ok()?, parts.next()?.parse::<i64>().ok()?);
        if parts.next().is_some() {
            return None;
        }
        tally.insert(tab.to_string(), (unread, waiting));
    }
    Some(tally)
}
