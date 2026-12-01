//! unit F3 (the owner, 29 Nov): the background KEEPS the files it already fetched
//! (the prefetch's and the crawl's `BODY.PEEK[]` carries every file), within ATTACH_PREFETCH_KEEP_MAX_BYTES each and FILES_KEPT_TOTAL_MAX_BYTES in all, the
//! oldest mail's files dropped first; the automatic fetch takes every kind for the newest ATTACH_AUTO_MAILS_PER_ACCOUNT mails of each account, reads the
//! crawl's conditions, and a tap still goes first. Over the scripted IMAP server of body-r2 (127.0.0.1 only); nothing here leaves this Mac. Counts, booleans
//! and ids only in the assertions (never a mail's or a file's text).
//!
//! Each test names its BROKEN COPY: a one-line change to the code under test that must turn it red (edit, run, undo). The lead runs them.
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/body_r2_server/mod.rs"]
mod server;

use std::sync::Arc;
use std::time::{Duration, Instant};

use base64::Engine as _;
use contracts::*;
use engine::bodies::crawl::Conditions;
use engine::RustCore;
use server::{Fixture, Server};
use store::{AttachmentIn, NewMessage};

const USER: &str = "owner@example.test";
const WAIT: Duration = Duration::from_secs(30);
const STATE: &str = "attachment/auto-fetch/transfer";
/// The ledger's values (docs/CONSTANTS.md), read from the generated constants, never typed again.
const KEEP_MAX: u64 = contracts::constants::ATTACH_PREFETCH_KEEP_MAX_BYTES;
const TOTAL: u64 = contracts::constants::FILES_KEPT_TOTAL_MAX_BYTES;
const PER_ACCOUNT: usize = contracts::constants::ATTACH_AUTO_MAILS_PER_ACCOUNT as usize;

fn wait_until(what: &str, within: Duration, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < within {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("never reached within {within:?}: {what}");
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

fn row(account: &str, uid: u32, at_ms: i64) -> NewMessage {
    let id = format!("{account}:INBOX:1:{uid}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{account}:<{uid}@thread>"), account_id: account.into(), sender_name: "Compta".into(), from_address: "compta@files.example".into(),
            to: vec![USER.into()], subject: format!("Facture {uid}"), preview: "Voir la facture".into(), received_at_ms: at_ms, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: Some(uid.to_string()), body_text: None, body_html: None, has_list_header: false, size_bytes: Some(60_000), tab_id: None,
    }
}

fn adapter(port: u16) -> sync_imap::ImapAdapter {
    sync_imap::ImapAdapter::new(sync_imap::ImapConfig {
        account_id: "acc".into(), account_name: "acc".into(), host: "127.0.0.1".into(), port, security: sync_imap::Security::PlainLoopbackOnly,
        username: USER.into(), auth: sync_imap::Auth::Password("app-password".into()), extra_roots_der: Vec::new(), limits: imap_fakes::limits(),
    })
}

fn tiny_png() -> Vec<u8> { [0x89u8, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A].iter().copied().chain((0..64u8).map(|i| i.wrapping_mul(37))).collect() }
fn tiny_text() -> Vec<u8> { b"Notes of the meeting. Next step: sign.\n".to_vec() }

type File = (&'static str, &'static str, Vec<u8>);

/// A mail with a text body (part 1) and each file as part 2, 3, ... (base64): the whole message and each part's body by its number.
fn mail(uid: u32, files: &[File]) -> Fixture {
    let mut raw = format!("From: Compta <compta@files.example>\r\nTo: owner@example.test\r\nSubject: Facture {uid}\r\nMessage-ID: <{uid}@files.example>\r\nMIME-Version: 1.0\r\n\
Content-Type: multipart/mixed; boundary=\"mix\"\r\n\r\n--mix\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nVoir le fichier ci-joint.\r\n");
    let mut sections = Vec::new();
    for (i, (mime, name, bytes)) in files.iter().enumerate() {
        let b64 = base64::engine::general_purpose::STANDARD.encode(bytes);
        let wrapped = b64.as_bytes().chunks(76).map(|c| std::str::from_utf8(c).unwrap()).collect::<Vec<_>>().join("\r\n");
        raw.push_str(&format!("--mix\r\nContent-Type: {mime}; name=\"{name}\"\r\nContent-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"{name}\"\r\n\r\n{wrapped}\r\n"));
        sections.push(((i + 2).to_string(), wrapped.into_bytes()));
    }
    raw.push_str("--mix--\r\n");
    Fixture { raw: raw.into_bytes(), sections }
}

struct Rig { _rt: tokio::runtime::Runtime, srv: Server, dir: tempfile::TempDir, core: RustCore, account: String }

impl Rig {
    fn open(mails: Vec<(u32, Fixture)>) -> Rig {
        let rt = tokio::runtime::Runtime::new().unwrap();
        let srv = rt.block_on(Server::start(&[], 1));
        for (uid, fx) in mails { srv.put(uid, fx); }
        let dir = tempfile::tempdir().unwrap();
        let core = RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens");
        let account = core.store().add_account(USER, "Owner", MailProvider::Microsoft, "svc\u{1f}acct", false, config(), 1).unwrap();
        Rig { _rt: rt, srv, dir, core, account }
    }
    fn id(&self, uid: u32) -> String { format!("{}:INBOX:1:{uid}", self.account) }
    fn source(&self) { self.core.set_body_source(&self.account, Arc::new(adapter(self.srv.port))); }
    fn store_mail(&self, uid: u32, at_ms: i64) { self.core.store().insert_messages(vec![row(&self.account, uid, at_ms)]).unwrap(); }
    fn store_sized(&self, uid: u32, at_ms: i64, size: i64) {
        let mut m = row(&self.account, uid, at_ms);
        m.size_bytes = Some(size);
        self.core.store().insert_messages(vec![m]).unwrap();
    }
    fn put_rows(&self, uid: u32, files: &[(&str, &str, u64)]) {
        let rows: Vec<AttachmentIn> = files.iter().enumerate().map(|(i, (mime, name, size))| AttachmentIn {
            part: (i + 2).to_string(), name: (*name).into(), mime_type: (*mime).into(), size_bytes: *size, content_id: None, inline: false, encoding: "base64".into(),
        }).collect();
        self.core.store().put_attachment_rows(vec![(self.id(uid), rows)], true).unwrap();
    }
    fn att(&self, uid: u32, ordinal: usize) -> String { store::attachment_row_id(&self.id(uid), ordinal) }
    fn path(&self, uid: u32, ordinal: usize) -> Option<String> {
        self.core.attachments(self.id(uid)).into_iter().find(|f| f.id == self.att(uid, ordinal)).and_then(|f| f.local_path)
    }
    fn on_disk(&self, uid: u32, ordinal: usize) -> bool { self.path(uid, ordinal).is_some_and(|p| std::path::Path::new(&p).is_file()) }
    fn state(&self) -> serde_json::Value {
        let s = self.core.state(STATE.to_string()).expect("the state path answers");
        serde_json::from_str(&s).unwrap_or_else(|e| panic!("the state is not JSON ({e})"))
    }
    fn n(&self, key: &str) -> u64 { self.state()[key].as_u64().unwrap_or_else(|| panic!("the state has no number {key}")) }
    fn log(&self) -> String { std::fs::read_to_string(self.dir.path().join("core.log")).unwrap_or_default() }
    fn parts(&self) -> Vec<String> { self.srv.part_fetches() }
    fn prefetch(&self) { self.core.prefetch_bodies(&self.account, "INBOX"); }
    fn settle(&self) { wait_until("the bodies settle", WAIT, || self.core.settle_bodies(Duration::from_millis(1))); }
    /// A file of mail `uid` already kept by the background: its row WITH ITS BODY (the earlier start fetched it, which is how its file was kept), a real file and its ledger line, as an earlier start left them. Unit F3.10: with no body the prefetch asked the scripted server for it, the server holds no such UID, and the engine removed the mail as one that left the folder (bodies.rs `left_the_folder`), its row and its place with it, in a race with the keep.
    fn kept_earlier(&self, uid: u32, at_ms: i64, ledger_bytes: u64) -> std::path::PathBuf {
        { let mut m = row(&self.account, uid, at_ms); m.body_text = Some("Voir la facture.".into()); self.core.store().insert_messages(vec![m]).unwrap(); }
        self.put_rows(uid, &[("text/plain", "kept.txt", 60)]);
        let p = self.dir.path().join(format!("kept-{uid}.txt"));
        std::fs::write(&p, tiny_text()).unwrap();
        assert!(self.core.store().set_attachment_local_path(&self.att(uid, 0), Some(&p.to_string_lossy())).unwrap());
        let mut f = std::fs::OpenOptions::new().create(true).append(true).open(self.dir.path().join("attachment-autofetch.ledger")).unwrap();
        std::io::Write::write_all(&mut f, format!("ok\t{}\t{}\n", self.att(uid, 0), ledger_bytes).as_bytes()).unwrap();
        p
    }
    fn facts(&self, uids: &[u32]) -> String { format!("state {} | (uid, mail row, place, on disk) {:?} | lines {:?}", self.core.state(STATE.to_string()).unwrap_or_default(), uids.iter().map(|u| (*u, self.core.store().message(&self.id(*u)).ok().flatten().is_some(), self.path(*u, 0), self.on_disk(*u, 0))).collect::<Vec<_>>(), self.log().lines().filter(|l| l.contains("files: ") || l.contains("left the folder") || l.contains("not fetched automatically")).map(str::to_string).collect::<Vec<_>>()) }   // unit F3.10: what a failed total or drop assertion prints: the engine's state (its kept total `bytes_on_disk`, the kept map's keys), each mail's row and place, core.log's keeping lines and removals
}

/// (F3.1) The prefetch keeps every file of the mail it fetched, every kind, within the cap: no part fetch, the files on this device, one keeping line.
/// It REVERSES engine_attachments.rs:132 ("the prefetch keeps rows only"). body-r3's reason (4240828d9, attachments.rs:4-8): "keeping them costs disk, not network" and "the prefetch, the crawl and the backfill (background: every mail of every folder) write ROWS ONLY: a mailbox's files are never all stored". Its answer is ruling F3.2: ONE total, the oldest mail's files dropped first, an older mail's file not kept at the total, so the files are still never all stored, only the newest within the total.
/// BROKEN COPY: attachments.rs `files_of`, keep the bytes only for `asked` again (the background's files are rows only: red on `on_disk`).
#[test]
fn prefetch_keeps_files_within_the_cap() {
    let r = Rig::open(vec![(7, mail(7, &[("image/png", "photo.png", tiny_png()), ("text/plain", "notes.txt", tiny_text())]))]);
    r.store_mail(7, 1_700_000_007_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("both files kept", WAIT, || r.on_disk(7, 0) && r.on_disk(7, 1));
    std::thread::sleep(Duration::from_millis(500));
    assert!(r.parts().is_empty(), "no part fetched: the prefetch's own bytes were kept: {:?}", r.parts());
    let line = r.log().lines().find(|l| l.contains("files: kept=")).map(str::to_string).unwrap_or_default();
    assert!(line.contains("files: kept=2 ") && line.contains(" dropped=0 ") && line.ends_with("by=prefetch"), "one keeping line with its numbers: {line:?}");
}

/// (F3.1) A file over ATTACH_PREFETCH_KEEP_MAX_BYTES is not kept by the prefetch (its row stays); the small one beside it is.
/// BROKEN COPY: attachments.rs `files_of`, the background's cap `ATTACH_PREFETCH_KEEP_MAX_BYTES` -> `ATTACHMENT_KEEP_MAX_BYTES` (the big file is kept).
#[test]
fn prefetch_keeps_no_file_over_the_cap() {
    let big = vec![b'x'; (KEEP_MAX + 1) as usize];
    let r = Rig::open(vec![(7, mail(7, &[("text/plain", "big.txt", big), ("text/plain", "notes.txt", tiny_text())]))]);
    r.store_mail(7, 1_700_000_007_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("the small file kept", WAIT, || r.on_disk(7, 1));
    std::thread::sleep(Duration::from_millis(500));
    assert!(!r.on_disk(7, 0), "the file over the cap is a row only");
}

/// (F3.1) A tap on a file the prefetch kept answers "on this device" with no fetch: the command plans AlreadyOnThisMac.
/// BROKEN COPY: as `prefetch_keeps_files_within_the_cap` (the tap then fetches the part: red on the part count).
#[test]
fn a_tap_after_a_prefetch_answers_on_this_device_without_a_fetch() {
    let r = Rig::open(vec![(7, mail(7, &[("text/plain", "notes.txt", tiny_text())]))]);
    r.store_mail(7, 1_700_000_007_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("the file kept", WAIT, || r.on_disk(7, 0));
    assert!(r.core.run(Command::DownloadAttachment { attachment_id: r.att(7, 0) }).is_ok());
    std::thread::sleep(Duration::from_millis(500));
    assert!(r.parts().is_empty(), "no fetch for a file already here: {:?}", r.parts());
    let t = r.core.state(format!("attachment/{}/transfer", r.att(7, 0))).unwrap_or_default();
    assert!(t.contains("on_this_mac"), "the state says it is here: {t}");
}

/// (F3.2) At the total, the OLDEST mail's files are dropped for a newer one: the old file leaves the disk and its row has no place, the new one is kept.
/// BROKEN COPY: attachment_auto.rs `make_room`, the drop loop's `pop` of the oldest key removed (nothing is dropped, the new file is refused: red).
#[test]
fn kept_files_over_the_total_drop_the_oldest_mail_first() {
    let r = Rig::open(vec![(7, mail(7, &[("text/plain", "notes.txt", tiny_text())]))]);
    let old = r.kept_earlier(3, 1_700_000_001_000, TOTAL - 10);
    r.store_mail(7, 1_700_000_007_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("the new mail's file kept", WAIT, || r.on_disk(7, 0));
    assert!(!old.exists(), "the oldest mail's file left the disk: {}", r.facts(&[3, 7]));
    assert!(r.path(3, 0).is_none(), "its row has no place: the page reads 'not on this iPhone' again: {}", r.facts(&[3, 7]));
    let line = r.log().lines().find(|l| l.contains("files: kept=")).map(str::to_string).unwrap_or_default();
    assert!(line.contains(" dropped=1 "), "the keeping line counts the drop: {line:?}: {}", r.facts(&[3, 7]));
}

/// (F3.2) The drop's order: three mails kept (oldest 1, then 2, then 3); a new file needs the room of one: mail 1's goes, 2 and 3 stay.
/// BROKEN COPY: attachment_auto.rs `make_room`, take the NEWEST key (`kept.keys().next_back()`) in place of the oldest (mail 3 goes: red).
#[test]
fn the_drop_takes_the_oldest_mail_first_and_no_more() {
    let r = Rig::open(vec![(9, mail(9, &[("text/plain", "notes.txt", tiny_text())]))]);
    let third = (TOTAL - 30) / 3;
    let p1 = r.kept_earlier(1, 1_700_000_001_000, third);
    let p2 = r.kept_earlier(2, 1_700_000_002_000, third);
    let p3 = r.kept_earlier(3, 1_700_000_003_000, third);
    r.store_mail(9, 1_700_000_009_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("the new mail's file kept", WAIT, || r.on_disk(9, 0));
    assert!(!p1.exists() && r.path(1, 0).is_none(), "the oldest mail's file is dropped: {}", r.facts(&[1, 2, 3, 9]));
    assert!(p2.exists() && r.path(2, 0).is_some() && p3.exists() && r.path(3, 0).is_some(), "the two newer mails keep their files: {}", r.facts(&[1, 2, 3, 9]));
}

/// (F3.2) A mail OLDER than every kept one is not kept at the total (no write, no churn while the crawl goes back in time); the kept newer file stays.
/// BROKEN COPY: attachment_auto.rs `make_room`, delete the `if (at, message) <= oldest` refusal (the newer file is dropped for an older one: red).
#[test]
fn an_older_mails_file_is_not_kept_at_the_cap() {
    let r = Rig::open(vec![(2, mail(2, &[("text/plain", "notes.txt", tiny_text())]))]);
    let newer = r.kept_earlier(8, 1_700_000_008_000, TOTAL - 10);
    r.store_mail(2, 1_700_000_002_000);
    r.source();
    r.prefetch();
    r.settle();
    wait_until("the automatic fetch decided on the older mail's file (or a keep wrote it)", WAIT, || r.on_disk(2, 0) || { let s = r.state(); ["skipped", "fetched", "failed"].iter().map(|k| s[*k].as_u64().unwrap_or(0)).sum::<u64>() >= 1 && s["queued"].as_u64() == Some(0) });   // F3.10: a fact, not a sleep
    assert!(!r.on_disk(2, 0), "the older mail's file is not kept: {}", r.facts(&[2, 8]));
    assert!(newer.exists() && r.path(8, 0).is_some(), "the newer kept file stays: {}", r.facts(&[2, 8]));
}

/// (F3.4) The automatic fetch waits while the crawl's conditions hold the background (on battery under the floor; then heat), and goes on when they let go.
/// BROKEN COPY: attachment_auto.rs `run_loop`, delete the `while bodies.paused()...` wait (the file is fetched on battery: red).
#[test]
fn auto_fetch_waits_on_battery_and_heat() {
    let r = Rig::open(vec![(7, mail(7, &[("image/png", "photo.png", tiny_png())]))]);
    r.store_mail(7, 1_700_000_007_000);
    r.put_rows(7, &[("image/png", "photo.png", 72)]);
    let bg = r.core.background();
    bg.set_conditions(Conditions { battery_percent: Some(5), charging: false, thermal_serious: false });
    r.source();
    std::thread::sleep(Duration::from_millis(1500));
    assert!(r.parts().is_empty(), "nothing fetched on battery: {:?}", r.parts());
    bg.set_conditions(Conditions { battery_percent: Some(90), charging: true, thermal_serious: true });
    std::thread::sleep(Duration::from_millis(1500));
    assert!(r.parts().is_empty(), "nothing fetched under heat: {:?}", r.parts());
    bg.set_conditions(Conditions { battery_percent: Some(90), charging: true, thermal_serious: false });
    wait_until("the file fetched once the background may run", WAIT, || r.on_disk(7, 0));
}

/// (F3.3) The automatic fetch queues the files of the newest ATTACH_AUTO_MAILS_PER_ACCOUNT mails of the account only: one mail more, older, is never queued.
/// The background is held on battery, so the queue is read as it stands.
/// BROKEN COPY: attachment_auto.rs `backfill_rows`, the `LIMIT ?3` of the newest mails removed (every mail is queued: red on the count).
#[test]
fn auto_fetch_stops_at_the_newest_mails_per_account() {
    let r = Rig::open(vec![]);
    for i in 0..=PER_ACCOUNT as u32 {
        r.store_mail(100 + i, 1_700_000_000_000 + i64::from(i) * 1000);
        r.put_rows(100 + i, &[("image/png", "photo.png", 72)]);
    }
    r.core.background().set_conditions(Conditions { battery_percent: Some(5), charging: false, thermal_serious: false });
    r.source();
    wait_until("the backfill queued", WAIT, || r.n("queued") > 0);
    std::thread::sleep(Duration::from_millis(500));
    assert_eq!(r.n("queued"), PER_ACCOUNT as u64, "the newest mails' files only: {}", r.state());
}

/// (F3.5) A tap jumps the queue: ten pictures wait in the automatic queue, the owner taps the last one; it lands before the queue has fetched them all.
/// BROKEN COPY: attachment_download.rs `run`, the tap's file queued in the automatic queue's back instead of its own task (it lands last: red).
#[test]
fn a_tap_jumps_the_auto_queue() {
    let files: Vec<File> = (0..10).map(|_| ("image/png", "photo.png", tiny_png())).collect();
    let r = Rig::open(vec![(7, mail(7, &files))]);
    r.store_mail(7, 1_700_000_007_000);
    r.put_rows(7, &(0..10).map(|_| ("image/png", "photo.png", 72u64)).collect::<Vec<_>>());
    r.source();
    wait_until("the queue started", WAIT, || r.n("fetched") >= 1);
    assert!(r.core.run(Command::DownloadAttachment { attachment_id: r.att(7, 9) }).is_ok());
    wait_until("the tapped file", WAIT, || r.on_disk(7, 9));
    assert!(r.n("fetched") < 10, "the tapped file came before the queue was through: {}", r.state());
}

/// (F3.9) The prefetch takes the crawl's byte bound: no whole-message fetch asks more than CRAWL_FETCH_MAX_BYTES of the messages' sizes (their
/// RFC822.SIZE, stored by the sync), a larger message alone. Three mails of 9 MiB each (as the store says; the server's copies are small) are asked one
/// by one, never together (9 + 9 > 16 MiB). On the base the prefetch cut by count alone: ONE fetch of all three.
/// BROKEN COPY: bodies.rs `prefetch_run`, `crawl::batches(&rows)` -> `rows.chunks(BODY_PREFETCH_BATCH as usize)` (one fetch of three: red).
#[test]
fn prefetch_asks_no_more_than_the_byte_bound_per_fetch() {
    let nine = 9 * 1024 * 1024;
    // UIDs 7, 9 and 11: never neighbours, so a set of two is written with a comma, never as a range
    let r = Rig::open(vec![(7, mail(7, &[])), (9, mail(9, &[])), (11, mail(11, &[]))]);
    for (uid, at) in [(7u32, 1_700_000_007_000i64), (9, 1_700_000_009_000), (11, 1_700_000_011_000)] { r.store_sized(uid, at, nine); }
    r.source();
    r.prefetch();
    r.settle();
    let whole: Vec<String> = r.srv.fetches().into_iter().filter(|l| l.contains("BODY.PEEK[]")).collect();
    let uids_per_fetch: Vec<usize> = whole.iter().map(|l| l.split_whitespace().skip_while(|w| *w != "FETCH").nth(1).map(|set| set.split(|c| c == ',' || c == ':').count()).unwrap_or(0)).collect();
    assert!(!whole.is_empty(), "the prefetch asked the bodies: {whole:?}");
    assert!(uids_per_fetch.iter().all(|n| *n == 1), "one 9 MiB mail per fetch, never two (16 MiB bound): {uids_per_fetch:?}");
    assert_eq!(uids_per_fetch.len(), 3, "three fetches: {whole:?}");
}
