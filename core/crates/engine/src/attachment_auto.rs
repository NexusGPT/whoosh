//! attach-fetch (SPEC A152, owner 2026-11-11): the TEXT attachments of stored mail are
//! fetched in the background, so their text is read and searchable without a click. Child of `attachment_download.rs` (declared there).
//!
//! WHAT IS QUEUED (unit F3.3, the lead, 29 Nov: it was "PDF or plain text" only): an attachment of EVERY kind of the newest ATTACH_AUTO_MAILS_PER_ACCOUNT
//! mails of its account, at most ATTACH_AUTO_FETCH_MAX_BYTES, with no file on this device yet; the text round stays for PDF and plain text
//! (`AttachmentKind::detect`: declared type AND file extension). It waits while the crawl's conditions hold the background (F3.4: battery, heat, the
//! owner's activity, `Bodies::paused`). TWO TRIGGERS, both one line in
//! bodies.rs: (1) `after_bodies`, called when a batch of bodies has been kept (prefetch, crawl, the reader's own: they all end in `Bodies::download_with`),
//! queues the files of those mails at the FRONT; (2) `on_source`, called when an account's mail source is registered (`Bodies::set_source`), is the
//! BACKFILL: one scan per account per core start of the rows stored before this change (newest mail first), queued at the BACK.
//!
//! THE FETCH IS THE CLICK'S: `super::fetch` (= `Bodies::attachment_bytes`: one `BODY.PEEK[<part>]`, decoded, kept at `local_path`), then the second
//! round `super::index_text` reads the text from the disk copy and files it and its `chunk` rows. No second way to fetch, and this file never cuts text.
//!
//! BOUNDS. One file at a time. At most ATTACH_AUTO_FETCH_PER_STEP files per step, then the loop sleeps ATTACH_AUTO_STEP_PAUSE_MS, so a body fetch
//! or an action of the owner is never behind more than one file; before each file it also waits while the owner's own `DownloadAttachment` is running.
//! A file already on this Mac is skipped (no fetch). The queue holds at most ATTACH_AUTO_QUEUE_MAX ids (the oldest fall off the back; the backfill at
//! the next start brings them again). The bytes of ONE part are in memory only while `Bodies::attachment_bytes` decodes it (the limit named in
//! attachment_download.rs); this file holds ids, never bytes.
//!
//! FAILURE AND RETRY. A failed fetch leaves ONE core.log line (`attachment <id>: not fetched automatically: <reason in words>`), nothing for the owner, and
//! the queue goes on. The id is never queued again in this process (`attempted`), and its failure is kept in the ledger with its time: a later start (the
//! backfill) or a later body keep skips it until ATTACH_AUTO_RETRY_AFTER_MS has passed, so a file the server no longer holds is asked about once a week
//! at most, never in a loop.
//!
//! THE TOTAL (unit F3.2, the lead, 29 Nov: ONE total with a DROP, FILES_KEPT_TOTAL_MAX_BYTES, which replaces ATTACH_AUTO_KEEP_TOTAL_MAX_BYTES and its stop):
//! every file the BACKGROUND kept, this fetch's and the body keep's (attachments.rs `keep_files`), is in the ledger and in ONE order by its mail's date;
//! a new file that would pass the total drops the files of the OLDEST mail first (the file, then its row's place: the phone reads "not on this
//! iPhone" again at its next read), and a file of a mail older than every kept one is not kept at all (`make_room`). A file the owner tapped is not
//! in the ledger, never counted and never dropped. THE LEDGER `<data dir>/attachment-autofetch.ledger` (`ok<TAB>id<TAB>bytes`, `fail<TAB>ms<TAB>id`) is read
//! once per start against the rows (an `ok` whose row has no file frees its bytes) and compacted. UNIT F3.11: a mail that LEAVES THE STORE takes every
//! file of it, whoever kept it, off the disk and off this total in the same act (`mails_left`); before, they stayed until the next start's sweep.
//!
//! STATE: `attachment/auto-fetch/transfer` (served through `attachment_download::state`, which reads every `attachment/<x>/transfer`):
//! `{"queued":n,"fetched":n,"failed":n,"skipped":n,"bytes_on_disk":n,"capped":bool}`. fetched/failed/skipped count this start only; `queued` is the
//! queue now; `bytes_on_disk` is the ledger's total (0 until the ledger was read, at the first use).
//!
//! SWITCH: the environment variable WHOOSH_ATTACH_AUTO_FETCH=off turns the whole lane off for the process (for a run that must see the old behaviour).
//!
//! The numbers below are PROPOSED, ledger row owed (docs/CONSTANTS.md is the lead's).
use std::collections::{BTreeMap, HashMap, HashSet, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, OnceLock, Weak};
use std::time::Duration;

use attachment_index::AttachmentKind;
use store::Store;

use crate::bodies::Bodies;

/// The biggest file fetched by itself. Depends on: the disk a file takes (the cap below), the time one fetch holds the connection and the memory of one decode
/// (the whole part, about 1.4 x this in base64 plus the decoded copy). ledger row owed
pub const ATTACH_AUTO_FETCH_MAX_BYTES: u64 = contracts::constants::ATTACH_AUTO_FETCH_MAX_BYTES;
/// Files per step before the queue yields. Depends on: how long the owner's own action may wait behind the step (4 small files, a second or two). ledger row owed
pub const ATTACH_AUTO_FETCH_PER_STEP: usize = contracts::constants::ATTACH_AUTO_FETCH_PER_STEP as usize;
/// The pause between two steps. Depends on: the per-step number (the connection is free to the body fetches and the owner's actions in between). ledger row owed
pub const ATTACH_AUTO_STEP_PAUSE_MS: u64 = contracts::constants::ATTACH_AUTO_STEP_PAUSE_MS;
/// Unit F3.2: the one total of every file the background kept, on this device (ledger rows FILES_KEPT_TOTAL_MAX_BYTES and its _IOS twin).
#[cfg(target_os = "ios")]
pub const FILES_KEPT_TOTAL: u64 = contracts::constants::FILES_KEPT_TOTAL_MAX_BYTES_IOS;
#[cfg(not(target_os = "ios"))]
pub const FILES_KEPT_TOTAL: u64 = contracts::constants::FILES_KEPT_TOTAL_MAX_BYTES;
/// Unit F3.3: the newest mails of each account whose files this fetch takes.
pub const ATTACH_AUTO_MAILS_PER_ACCOUNT: usize = contracts::constants::ATTACH_AUTO_MAILS_PER_ACCOUNT as usize;
/// Ids the queue holds at most (memory: a few hundred KB). ledger row owed
pub const ATTACH_AUTO_QUEUE_MAX: usize = contracts::constants::ATTACH_AUTO_QUEUE_MAX as usize;
/// A failed file is asked again after this long at the earliest (7 days). ledger row owed
pub const ATTACH_AUTO_RETRY_AFTER_MS: i64 = contracts::constants::ATTACH_AUTO_RETRY_AFTER_MS as i64;
/// The owner's own download is waited for in polls of this length, at most OWNER_FIRST_POLLS_MAX of them (30 s).
const OWNER_FIRST_POLL_MS: u64 = 200;
const OWNER_FIRST_POLLS_MAX: u32 = 150;
pub const LEDGER_FILE: &str = "attachment-autofetch.ledger";   // the ledger's name, in the data folder
/// The state path (served by `attachment_download::state`).
pub const STATE_PATH: &str = "attachment/auto-fetch/transfer";

#[derive(Default)]
struct S {
    queue: VecDeque<String>,
    queued: HashSet<String>,
    /// Popped in this process (fetched, failed or skipped): never queued again before the next start.
    attempted: HashSet<String>,
    fetched: u64,
    failed: u64,
    skipped: u64,
    bytes: u64,
    capped: bool,
    running: bool,
    loaded: bool,
    failed_at: HashMap<String, i64>,
    backfilled: HashSet<String>,
    /// Unit F3.2: the background's kept files in the drop's order, (mail date, mail id) -> [(file id, bytes)], and each file's place in it.
    kept: BTreeMap<(i64, String), Vec<(String, u64)>>,
    kept_of: HashMap<String, (i64, String)>,
}

#[derive(Default)] pub struct Auto { s: Mutex<S> }

fn lock<T>(m: &Mutex<T>) -> std::sync::MutexGuard<'_, T> { m.lock().unwrap_or_else(|e| e.into_inner()) }

fn registry() -> &'static Mutex<HashMap<usize, (Weak<Store>, Arc<Auto>)>> {
    static R: OnceLock<Mutex<HashMap<usize, (Weak<Store>, Arc<Auto>)>>> = OnceLock::new();
    R.get_or_init(Default::default)
}

fn auto_of(store: &Arc<Store>) -> Arc<Auto> {
    let mut reg = lock(registry());
    reg.retain(|_, (w, _)| w.strong_count() > 0);
    reg.entry(Arc::as_ptr(store) as usize).or_insert_with(|| (Arc::downgrade(store), Arc::new(Auto::default()))).1.clone()
}

fn existing_auto(store: &Store) -> Option<Arc<Auto>> {
    let reg = lock(registry());
    reg.get(&(store as *const Store as usize)).filter(|(w, _)| w.strong_count() > 0).map(|(_, a)| a.clone())
}

#[cfg(feature = "test-hooks")]   // root round 15e (A204): the switch that turns the automatic attachment fetch off exists only with the test hooks
fn off() -> bool { matches!(std::env::var("WHOOSH_ATTACH_AUTO_FETCH").as_deref(), Ok("off") | Ok("0")) }
#[cfg(not(feature = "test-hooks"))]
fn off() -> bool { false }

fn ledger_path(store: &Store) -> PathBuf { store.path().parent().unwrap_or_else(|| Path::new(".")).join(LEDGER_FILE) }

/// The state path's JSON (numbers and one bool only; a store read-free answer).
pub fn state_json(store: &Store) -> String {
    let (q, f, x, k, b, c, keys) = existing_auto(store).map(|a| { let s = lock(&a.s); (s.queue.len(), s.fetched, s.failed, s.skipped, s.bytes, s.capped, kept_keys(&s)) }).unwrap_or((0, 0, 0, 0, 0, false, String::new()));
    format!("{{\"queued\":{q},\"fetched\":{f},\"failed\":{x},\"skipped\":{k},\"bytes_on_disk\":{b},\"capped\":{c}{keys}}}")
}
/// Unit F3.10: a test copy's state also names the kept map's first 16 keys ([mail date, mail id], oldest first, the drop's order); a build without the test hooks adds nothing.
#[cfg(feature = "test-hooks")] fn kept_keys(s: &S) -> String { format!(",\"kept_keys\":[{}]", s.kept.keys().take(16).map(|(at, m)| format!("[{at},\"{}\"]", m.replace(&['"', '\\'][..], "'"))).collect::<Vec<_>>().join(",")) }
#[cfg(not(feature = "test-hooks"))] fn kept_keys(_: &S) -> String { String::new() }

/// A text kind this lane fetches: PDF or plain text, by declared type and by extension (`AttachmentKind::detect`).
fn text_kind(mime: &str, name: &str) -> bool { matches!(AttachmentKind::detect(mime, name), AttachmentKind::Pdf | AttachmentKind::PlainText) }

fn within_size(size: u64) -> bool { size > 0 && size <= ATTACH_AUTO_FETCH_MAX_BYTES }

fn id_ok_for_ledger(id: &str) -> bool { !id.contains('\t') && !id.contains('\n') && !id.contains('\r') }

fn append_ledger(store: &Store, line: &str) {
    use std::io::Write;
    let r = std::fs::OpenOptions::new().create(true).append(true).open(ledger_path(store)).and_then(|mut f| f.write_all(format!("{line}\n").as_bytes()));
    if let Err(e) = r { crate::log::log_line(&crate::log::path_beside(store.path()), &format!("attachment auto fetch: the ledger was not written: {e}")); }
}

/// The rows that hold a file path now, each with its mail and the mail's date (one read-only query; unit F3.2 reads the date for the drop's order).
fn files_on_disk(store: &Store) -> Option<HashMap<String, (String, i64)>> {
    let c = smart_inbox::load::open_reader(store.path()).ok()?;
    let mut st = c.prepare("SELECT a.id, a.message_id, m.received_at_ms FROM attachment a JOIN message m ON m.id = a.message_id WHERE a.local_path IS NOT NULL").ok()?;
    let rows = st.query_map([], |r| Ok((r.get::<_, String>(0)?, (r.get::<_, String>(1)?, r.get::<_, i64>(2)?)))).ok()?;
    Some(rows.flatten().collect())
}

/// The date of the account's ATTACH_AUTO_MAILS_PER_ACCOUNT-th newest mail (None: it holds fewer): a mail older than it is not this fetch's (F3.3).
fn newest_floor(store: &Store, account: &str) -> Option<i64> {
    let c = smart_inbox::load::open_reader(store.path()).ok()?;
    c.query_row("SELECT received_at_ms FROM message WHERE account_id = ?1 ORDER BY received_at_ms DESC LIMIT 1 OFFSET ?2",
        rusqlite::params![account, ATTACH_AUTO_MAILS_PER_ACCOUNT.saturating_sub(1) as i64], |r| r.get::<_, i64>(0)).ok()
}

/// Unit F3.1: the background keeps the files of the bodies it fetched. A test copy's WHOOSH_FILES_KEEP=off keeps rows only (the tests that prove the click
/// and this fetch); a Release iPhone build reads no test input.
#[cfg(feature = "test-hooks")]
pub(crate) fn background_keep_on() -> bool { !matches!(std::env::var("WHOOSH_FILES_KEEP").as_deref(), Ok("off") | Ok("0")) }
#[cfg(not(feature = "test-hooks"))]
pub(crate) fn background_keep_on() -> bool { true }

/// A mail's date, its place in the drop's order (None: a mail the store does not hold).
pub(crate) fn mail_at(store: &Store, message_id: &str) -> Option<i64> { store.message(message_id).ok().flatten().map(|m| m.received_at_ms) }

/// Unit F3.2: room for a file of `size` bytes of mail (`message_id`, `at`) the BACKGROUND keeps: Some(files dropped) when it may be kept; None when it is
/// bigger than the total, or the total is reached and its mail is not newer than the oldest kept one (no write, no churn while the crawl goes back in time).
/// A drop takes the files of the OLDEST mail: each file off the disk, then its row's place (`local_path` NULL), then its bytes off the total.
pub(crate) fn make_room(store: &Arc<Store>, message_id: &str, at: i64, size: u64) -> Option<u64> {
    let a = auto_of(store);
    ensure_loaded(store, &a);
    if size > FILES_KEPT_TOTAL { return None; }
    let mut dropped = 0u64;
    loop {
        let oldest = {
            let s = lock(&a.s);
            if s.bytes + size <= FILES_KEPT_TOTAL { return Some(dropped); }
            s.kept.keys().next().cloned()?
        };
        if (oldest.0, oldest.1.as_str()) >= (at, message_id) { return None; }
        let files = {
            let mut s = lock(&a.s);
            let files = s.kept.remove(&oldest).unwrap_or_default();
            for (id, b) in &files { s.kept_of.remove(id); s.bytes = s.bytes.saturating_sub(*b); }
            files
        };
        for (id, _) in files {
            if let Some(p) = store.attachment_source(&id).ok().flatten().and_then(|src| src.local_path) { let _ = std::fs::remove_file(p); }
            let _ = store.set_attachment_local_path(&id, None);
            dropped += 1;
        }
    }
}

/// Unit F3.2: a file the background kept (the body keep's or this fetch's): counted, put at its mail's place in the order, written in the ledger.
pub(crate) fn record_kept(store: &Arc<Store>, id: &str, message_id: &str, at: i64, len: u64) {
    let a = auto_of(store);
    {
        let mut s = lock(&a.s);
        if s.kept_of.contains_key(id) { return; }
        s.bytes += len;
        s.kept.entry((at, message_id.to_string())).or_default().push((id.to_string(), len));
        s.kept_of.insert(id.to_string(), (at, message_id.to_string()));
        // unit F2b correction: every ledger write holds this lock, so `owner_took`'s rewrite never meets an append between its read and its rename
        if id_ok_for_ledger(id) { append_ledger(store, &format!("ok\t{id}\t{len}")); }
    }
}

/// Unit F2b (the lead, 29 Nov 13:38: "a file the owner opened is the owner's"): the owner opened file `id`, already on this device. If the background
/// kept it, it leaves the count (its bytes, its place in the drop's order) and its `ok` line leaves the ledger, so no later start counts it again and
/// the total's drop never takes it. A file the background never counted changes nothing.
/// CORRECTION (the lead, 13:50): the count changes in memory AT ONCE when it is loaded (no file is read on the caller's thread, which may be a
/// thread that draws); the ledger's rewrite (read, then a temporary file and a rename) runs on the runtime's blocking work, as bodies.rs:275 runs its
/// repairs (`runtime.spawn_blocking`), and it holds `a.s`, the lock every ledger append now holds (`record_kept`, the failure's line in `one`), so no
/// append falls between its read and its rename. With the count not loaded yet, the load and the take go with the rewrite. No runtime (a core
/// with nothing to run on): the rewrite runs here.
pub(crate) fn owner_took(store: &Arc<Store>, id: &str, runtime: Option<tokio::runtime::Handle>) {
    fn take(a: &Auto, id: &str) -> bool {
        let mut s = lock(&a.s);
        let Some(key) = s.kept_of.remove(id) else { return false };
        let mut freed = 0u64;
        let empty = s.kept.get_mut(&key).map(|files| { files.retain(|(f, b)| if f == id { freed += *b; false } else { true }); files.is_empty() }).unwrap_or(false);
        if empty { s.kept.remove(&key); }
        s.bytes = s.bytes.saturating_sub(freed);
        true
    }
    let a = auto_of(store);
    let loaded = lock(&a.s).loaded;
    if loaded && !take(&a, id) { return; }
    let (st, id) = (store.clone(), id.to_string());
    let rewrite = move || {
        let a = auto_of(&st);
        if !loaded { ensure_loaded(&st, &a); if !take(&a, &id) { return; } }
        let _ledger = lock(&a.s);
        let path = ledger_path(&st);
        let body: String = std::fs::read_to_string(&path).unwrap_or_default().lines()
            .filter(|l| !(l.starts_with("ok\t") && l.split('\t').nth(1) == Some(id.as_str()))).map(|l| format!("{l}\n")).collect();
        ledger_door(&st);
        let tmp = path.with_extension("ledger.tmp");
        if std::fs::write(&tmp, body).and_then(|_| std::fs::rename(&tmp, &path)).is_err() { let _ = std::fs::remove_file(&tmp); }
    };
    match runtime { Some(rt) => { let _ = rt.spawn_blocking(rewrite); } None => rewrite() }
}

/// Unit F2b's test door (a test copy only): while `<data dir>/ledger-rewrite.door` exists, the ledger's rewrite waits between its read and its write,
/// after ONE core.log line, so a test can put the background's append exactly there (engine_files_ledger.rs). A build without the test hooks has none.
#[cfg(feature = "test-hooks")]
fn ledger_door(store: &Store) {
    let door = store.path().parent().unwrap_or_else(|| Path::new(".")).join("ledger-rewrite.door");
    if !door.exists() { return; }
    crate::log::log_line(&crate::log::path_beside(store.path()), "files: the ledger's rewrite waits at its door");
    while door.exists() { std::thread::sleep(Duration::from_millis(10)); }
}
#[cfg(not(feature = "test-hooks"))]
fn ledger_door(_: &Store) {}

/// Unit F3.11: these mails LEFT THE STORE (gone from the server's folder, the resync, an account's removal): every file of each, whoever kept it (all are under `attachments/<folder key of the mail>/`, attachments.rs `write_file`), leaves the disk, the background's entries of them leave the total, and ONE line says it.
pub(crate) fn mails_left(store: &Arc<Store>, message_ids: &[String], log: &Path) {
    let (root, mut n, mut b) = (store.path().parent().unwrap_or_else(|| Path::new(".")).join("attachments"), 0u64, 0u64); for id in message_ids { let dir = root.join(crate::bodies::attachments::folder_key(id)); for m in std::fs::read_dir(&dir).into_iter().flatten().flatten().filter_map(|e| e.metadata().ok()).filter(|m| m.is_file()) { n += 1; b += m.len(); } let _ = std::fs::remove_dir_all(&dir); }
    if let Some(a) = existing_auto(store) { let mut s = lock(&a.s); let left: Vec<(i64, String)> = s.kept.keys().filter(|k| message_ids.contains(&k.1)).cloned().collect(); for k in left { for (f, fb) in s.kept.remove(&k).unwrap_or_default() { s.kept_of.remove(&f); s.bytes = s.bytes.saturating_sub(fb); } } }
    if n > 0 { crate::log::log_line(log, &format!("files: removed={n} bytes={b} by=gone")); } }
/// Unit F3.6: the bytes of every file the background keeps now (the keeping line's `total=`).
pub(crate) fn kept_total(store: &Arc<Store>) -> u64 { lock(&auto_of(store).s).bytes }

/// Reads the ledger once per start (blocking): the failures still inside the retry window and the bytes the automatic files still take.
fn ensure_loaded(store: &Store, a: &Auto) {
    if lock(&a.s).loaded { return; }
    let text = std::fs::read_to_string(ledger_path(store)).unwrap_or_default();
    let now = crate::rust_core::now_ms();
    let (mut ok, mut failed): (HashMap<String, u64>, HashMap<String, i64>) = (HashMap::new(), HashMap::new());
    let total_lines = text.lines().count();
    for line in text.lines() {
        match line.split('\t').collect::<Vec<_>>().as_slice() {
            ["ok", id, b] => { if let Ok(b) = b.parse::<u64>() { ok.insert((*id).to_string(), b); } }
            ["fail", ms, id] => { if let Ok(ms) = ms.parse::<i64>() { failed.insert((*id).to_string(), ms); } }
            _ => {}
        }
    }
    let on_disk = files_on_disk(store);
    if let Some(on_disk) = &on_disk { ok.retain(|id, _| on_disk.contains_key(id)); }
    failed.retain(|_, ms| now - *ms < ATTACH_AUTO_RETRY_AFTER_MS);
    let kept = ok.len() + failed.len();
    if kept != total_lines {
        let body: String = ok.iter().map(|(id, b)| format!("ok\t{id}\t{b}\n")).chain(failed.iter().map(|(id, ms)| format!("fail\t{ms}\t{id}\n"))).collect();
        let tmp = ledger_path(store).with_extension("ledger.tmp");
        if std::fs::write(&tmp, body).and_then(|_| std::fs::rename(&tmp, ledger_path(store))).is_err() { let _ = std::fs::remove_file(&tmp); }
    }
    let mut s = lock(&a.s);
    if s.loaded { return; }
    s.bytes = ok.values().sum();
    // unit F3.2: each counted file at its mail's place in the drop's order (a file whose mail is unknown stands first: it goes first)
    for (id, b) in &ok {
        let (msg, at) = on_disk.as_ref().and_then(|d| d.get(id).cloned()).unwrap_or_else(|| (id.clone(), i64::MIN));
        s.kept.entry((at, msg.clone())).or_default().push((id.clone(), *b));
        s.kept_of.insert(id.clone(), (at, msg));
    }
    s.failed_at = failed;
    s.loaded = true;
}

/// One candidate as the store lists it: (id, file name, MIME type, size, a file is on this Mac).
type Cand = (String, String, String, u64, bool);

/// Puts the eligible candidates in the queue (front: the new mail, in the order given; back: the backfill), the oldest falling off the back at the bound.
fn enqueue(a: &Auto, cands: Vec<Cand>, front: bool) -> usize {
    let now = crate::rust_core::now_ms();
    let mut s = lock(&a.s);
    if s.capped { return 0; }
    let (mut fresh, mut seen): (Vec<String>, HashSet<String>) = (Vec::new(), HashSet::new());
    for (id, _name, _mime, size, on_disk) in cands {
        let again = s.failed_at.get(&id).is_some_and(|at| now - at < ATTACH_AUTO_RETRY_AFTER_MS);
        if on_disk || !within_size(size) || s.attempted.contains(&id) || s.queued.contains(&id) || again || !seen.insert(id.clone()) { continue; }
        fresh.push(id);
    }
    let n = fresh.len();
    if front {
        for id in fresh.into_iter().rev() { s.queued.insert(id.clone()); s.queue.push_front(id); }
        while s.queue.len() > ATTACH_AUTO_QUEUE_MAX { if let Some(old) = s.queue.pop_back() { s.queued.remove(&old); } }
    } else {
        for id in fresh { if s.queue.len() >= ATTACH_AUTO_QUEUE_MAX { break; } s.queued.insert(id.clone()); s.queue.push_back(id); }
    }
    n
}

/// The next id (marked attempted), or None with `running` cleared in the same step (so a push after it starts a new loop).
fn next(a: &Auto) -> Option<String> {
    let mut s = lock(&a.s);
    match s.queue.pop_front() {
        Some(id) => { s.queued.remove(&id); s.attempted.insert(id.clone()); Some(id) }
        None => { s.running = false; None }
    }
}

/// Trigger 1 (bodies.rs, `download_with`): a batch of bodies was kept. Returns at once; the reads and the fetches run on the core's runtime.
pub fn after_bodies(bodies: &Arc<Bodies>, store: &Arc<Store>, rt: &tokio::runtime::Handle, message_ids: &[String]) {
    if off() || message_ids.is_empty() { return; }
    let a = auto_of(store);
    if lock(&a.s).capped { return; }
    let (b, st, a2, ids) = (bodies.clone(), store.clone(), a, message_ids.to_vec());
    rt.spawn(async move {
        let (st2, a3) = (st.clone(), a2.clone());
        let found = tokio::task::spawn_blocking(move || {
            ensure_loaded(&st2, &a3);
            let mut out: Vec<Cand> = Vec::new();
            // unit F3.3: only the files of the account's newest ATTACH_AUTO_MAILS_PER_ACCOUNT mails (the crawl's older mail keeps what its body brought)
            let mut floors: HashMap<String, Option<i64>> = HashMap::new();
            for id in &ids {
                let Some(m) = st2.message(id).ok().flatten() else { continue };
                let floor = *floors.entry(m.account_id.clone()).or_insert_with(|| newest_floor(&st2, &m.account_id));
                if floor.is_some_and(|f| m.received_at_ms < f) { continue; }
                if let Ok(files) = st2.attachments(id) { out.extend(files.into_iter().map(|f| (f.id, f.file_name, f.mime_type, f.size_bytes, f.local_path.is_some()))); }
            }
            out
        }).await.unwrap_or_default();
        enqueue(&a2, found, true);
        start(b, st, a2);
    });
}

/// Trigger 2 (bodies.rs, `set_source`): the backfill of the rows stored before this change, once per account per start, newest mail first.
pub fn on_source(bodies: &Arc<Bodies>, store: &Arc<Store>, rt: &tokio::runtime::Handle, account: &str) {
    if off() { return; }
    let a = auto_of(store);
    if !lock(&a.s).backfilled.insert(account.to_string()) { return; }
    let (b, st, a2, account) = (bodies.clone(), store.clone(), a, account.to_string());
    rt.spawn(async move {
        let (st2, a3) = (st.clone(), a2.clone());
        let found = tokio::task::spawn_blocking(move || { ensure_loaded(&st2, &a3); backfill_rows(&st2, &account) }).await.unwrap_or_default();
        enqueue(&a2, found, false);
        start(b, st, a2);
    });
}

/// The text-kind rows of one account with no file, newest mail first (at most ATTACH_AUTO_QUEUE_MAX).
fn backfill_rows(store: &Store, account: &str) -> Vec<Cand> {
    let Ok(c) = smart_inbox::load::open_reader(store.path()) else { return Vec::new() };
    let Ok(mut st) = c.prepare(
        "SELECT a.id, a.file_name, a.mime_type, a.size_bytes FROM attachment a JOIN message m ON m.id = a.message_id \
         WHERE m.account_id = ?1 AND a.local_path IS NULL AND a.size_bytes > 0 AND a.size_bytes <= ?2 \
         AND m.id IN (SELECT id FROM message WHERE account_id = ?1 ORDER BY received_at_ms DESC LIMIT ?3) ORDER BY m.received_at_ms DESC, a.id") else { return Vec::new() };
    let Ok(rows) = st.query_map(rusqlite::params![account, ATTACH_AUTO_FETCH_MAX_BYTES as i64, ATTACH_AUTO_MAILS_PER_ACCOUNT as i64], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?, r.get::<_, String>(2)?, r.get::<_, i64>(3)?.max(0) as u64, false))) else { return Vec::new() };
    let mut out: Vec<Cand> = Vec::new();
    for row in rows.flatten() {
        out.push(row);   // unit F3.3: every kind
        if out.len() >= ATTACH_AUTO_QUEUE_MAX { break; }
    }
    out
}

/// Starts the loop when there is work and none is running.
fn start(bodies: Arc<Bodies>, store: Arc<Store>, a: Arc<Auto>) {
    { let mut s = lock(&a.s); if s.running || s.queue.is_empty() { return; } s.running = true; }
    tokio::spawn(run_loop(bodies, store, a));
}

async fn owner_first(store: &Arc<Store>) {
    for _ in 0..OWNER_FIRST_POLLS_MAX {
        let busy = super::existing(store).is_some_and(|t| !super::lock(&t.running).is_empty());
        if !busy { return; }
        tokio::time::sleep(Duration::from_millis(OWNER_FIRST_POLL_MS)).await;
    }
}

async fn run_loop(bodies: Arc<Bodies>, store: Arc<Store>, a: Arc<Auto>) {
    let log = crate::log::path_beside(store.path());
    loop {
        for _ in 0..ATTACH_AUTO_FETCH_PER_STEP {
            owner_first(&store).await;
            // unit F3.4: the crawl's conditions hold this fetch too (battery under the floor, heat, a hold, the owner acting: `Bodies::paused`)
            while bodies.paused().is_some() { tokio::time::sleep(Duration::from_millis(crate::bodies::crawl::CRAWL_RECHECK_MS)).await; }
            let Some(id) = next(&a) else { return };
            one(&bodies, &store, &a, &id, &log).await;
        }
        // the step is over: the queue yields, body fetches and the owner's own actions go first
        tokio::time::sleep(Duration::from_millis(ATTACH_AUTO_STEP_PAUSE_MS)).await;
    }
}

/// Go: the file's mail, its date, whether it has a text round (PDF, plain text) and the files dropped to make its room.
enum Pre { Skip, Held, Go(String, i64, bool, u64) }   // F3.12: Held, the file's mail is claimed by a keep pass (Bodies::in_flight)

/// One file: the checks, the click's own fetch, the text round, the books. A failure is one log line and the loop goes on.
async fn one(bodies: &Arc<Bodies>, store: &Arc<Store>, a: &Arc<Auto>, id: &str, log: &Path) {
    let (st, id2, b) = (store.clone(), id.to_string(), bodies.clone());
    let pre = tokio::task::spawn_blocking(move || -> Pre {
        let Ok(Some(f)) = super::file_of(&st, &id2) else { return Pre::Skip };
        if f.local_path.is_some() || !within_size(f.size_bytes) { return Pre::Skip; } if lock(&b.in_flight).contains(&f.message_id) { return Pre::Held; }   // unit F3.3: every kind; F3.12 (A): a keep pass holds its mail (the keep keeps the file, or after_bodies queues it again)
        let Some(at) = mail_at(&st, &f.message_id) else { return Pre::Skip };
        // unit F3.2: room in the one total (the oldest mail's files dropped), or not kept when its mail is older than every kept one
        match make_room(&st, &f.message_id, at, f.size_bytes) { Some(d) => Pre::Go(f.message_id.clone(), at, text_kind(&f.mime_type, &f.file_name), d), None => Pre::Skip }
    }).await.unwrap_or(Pre::Skip);
    let (message_id, at, text, dropped) = match pre {
        Pre::Skip => { lock(&a.s).skipped += 1; return; } Pre::Held => { let mut s = lock(&a.s); s.skipped += 1; s.attempted.remove(id); return; }   // Held: not attempted, after_bodies may queue it again
        Pre::Go(m, at, text, d) => (m, at, text, d),
    };
    // the click's own fetch, then (in the blocking task) the size check and the second round that reads and files the text
    if lock(&bodies.in_flight).contains(&message_id) { let mut s = lock(&a.s); s.skipped += 1; s.attempted.remove(id); return; } let outcome: Result<u64, String> = match super::fetch(store, bodies, id).await {   // F3.12: claimed since the check above: skipped as Held
        Err(why) => Err(why),
        Ok(()) => {
            let (st, id2, lg) = (store.clone(), id.to_string(), log.to_path_buf());
            tokio::task::spawn_blocking(move || -> Result<u64, String> {
                let path = super::file_of(&st, &id2).ok().flatten().and_then(|f| f.local_path).ok_or_else(|| "the file came but its place was not recorded".to_string())?;
                let len = std::fs::metadata(&path).map(|m| m.len()).map_err(|e| format!("the file could not be measured: {e}"))?;
                if len > ATTACH_AUTO_FETCH_MAX_BYTES {
                    let _ = std::fs::remove_file(&path);
                    let _ = st.set_attachment_local_path(&id2, None);
                    return Err(format!("the file is bigger than the {} MB fetched by itself: open it to fetch it", ATTACH_AUTO_FETCH_MAX_BYTES / (1024 * 1024)));
                }
                if text { super::index_text(&st, &id2, &lg); }   // unit F3.3: the text round for PDF and plain text only
                Ok(len)
            }).await.unwrap_or_else(|e| Err(format!("the text round did not finish: {e}")))
        }
    };
    match outcome {
        Ok(len) => {
            lock(&a.s).fetched += 1;
            record_kept(store, id, &message_id, at, len);   // unit F3.2: counted in the one total and the ledger
            crate::log::log_line(log, &format!("files: kept=1 bytes={len} dropped={dropped} total={} by=auto", kept_total(store)));   // unit F3.6
        }
        Err(why) => {
            let now = crate::rust_core::now_ms();
            crate::log::log_line(log, &format!("attachment {id}: not fetched automatically: {why}"));
            { let mut s = lock(&a.s); s.failed += 1; s.failed_at.insert(id.to_string(), now); if id_ok_for_ledger(id) { append_ledger(store, &format!("fail\t{now}\t{id}")); } }   // F2b correction: under the ledger's lock
        }
    }
}
