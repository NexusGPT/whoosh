//! unit F2a (the lead, 29 Nov 13:29: "a file the owner tapped himself is never dropped by this rule"): the one total of the files the BACKGROUND kept
//! (FILES_KEPT_TOTAL_MAX_BYTES, attachment_auto.rs `make_room`, the oldest mail's files dropped first) never takes a file the owner's tap fetched, even
//! when that file's mail is the OLDEST on this device. The rest of F2a's list is already built and proven by unit F3 (engine_files_kept.rs:
//! prefetch_keeps_files_within_the_cap, prefetch_keeps_no_file_over_the_cap, a_tap_after_a_prefetch_answers_on_this_device_without_a_fetch,
//! kept_files_over_the_total_drop_the_oldest_mail_first). Over the scripted IMAP server of body-r2 (127.0.0.1 only); nothing here leaves this Mac.
//! Counts, booleans, ids and paths only in the assertions (never a mail's or a file's text).
//!
//! Unit F2b adds the open: a file the background kept and the owner then OPENS leaves the background's count (a_background_file_the_owner_opened_survives_the_drop,
//! with its control an_unopened_background_file_is_still_dropped_first).
//!
//! The test names its BROKEN COPY: a one-line change to the code under test that must turn it red (edit, run, undo). The lead runs it.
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
use engine::RustCore;
use server::{Fixture, Server};
use store::{AttachmentIn, NewMessage};

const USER: &str = "owner@example.test";
const WAIT: Duration = Duration::from_secs(30);
/// The ledger's value (docs/CONSTANTS.md), read from the generated constants, never typed again. The test runs on the Mac (the iPhone's twin is
/// FILES_KEPT_TOTAL_MAX_BYTES_IOS, attachment_auto.rs `FILES_KEPT_TOTAL`).
const TOTAL: u64 = contracts::constants::FILES_KEPT_TOTAL_MAX_BYTES;

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

/// A stored INBOX mail; `body` true stores its text, as an earlier start that fetched it left it (the prefetch then does not ask for it again).
fn row(account: &str, uid: u32, at_ms: i64, body: bool) -> NewMessage {
    let id = format!("{account}:INBOX:1:{uid}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{account}:<{uid}@thread>"), account_id: account.into(), sender_name: "Compta".into(), from_address: "compta@files.example".into(),
            to: vec![USER.into()], subject: format!("Facture {uid}"), preview: "Voir la facture".into(), received_at_ms: at_ms, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: Some(uid.to_string()), body_text: if body { Some("Voir la facture.".into()) } else { None }, body_html: None, has_list_header: false,
        size_bytes: Some(60_000), tab_id: None,
    }
}

fn adapter(port: u16) -> sync_imap::ImapAdapter {
    sync_imap::ImapAdapter::new(sync_imap::ImapConfig {
        account_id: "acc".into(), account_name: "acc".into(), host: "127.0.0.1".into(), port, security: sync_imap::Security::PlainLoopbackOnly,
        username: USER.into(), auth: sync_imap::Auth::Password("app-password".into()), extra_roots_der: Vec::new(), limits: imap_fakes::limits(),
    })
}

fn tiny_text() -> Vec<u8> { b"Notes of the meeting. Next step: sign.\n".to_vec() }

/// A mail with a text body (part 1) and one text file as part 2 (base64): the whole message and the part's body by its number.
fn mail(uid: u32) -> Fixture {
    let b64 = base64::engine::general_purpose::STANDARD.encode(tiny_text());
    let raw = format!("From: Compta <compta@files.example>\r\nTo: owner@example.test\r\nSubject: Facture {uid}\r\nMessage-ID: <{uid}@files.example>\r\nMIME-Version: 1.0\r\n\
Content-Type: multipart/mixed; boundary=\"mix\"\r\n\r\n--mix\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nVoir le fichier ci-joint.\r\n\
--mix\r\nContent-Type: text/plain; name=\"notes.txt\"\r\nContent-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"notes.txt\"\r\n\r\n{b64}\r\n--mix--\r\n");
    Fixture { raw: raw.into_bytes(), sections: vec![("2".to_string(), b64.into_bytes())] }
}

struct Rig { _rt: tokio::runtime::Runtime, srv: Server, dir: tempfile::TempDir, core: RustCore, account: String }

impl Rig {
    fn open(uids: &[u32]) -> Rig {
        let rt = tokio::runtime::Runtime::new().unwrap();
        let srv = rt.block_on(Server::start(&[], 1));
        for uid in uids { srv.put(*uid, mail(*uid)); }
        let dir = tempfile::tempdir().unwrap();
        let core = RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens");
        let account = core.store().add_account(USER, "Owner", MailProvider::Microsoft, "svc\u{1f}acct", false, config(), 1).unwrap();
        Rig { _rt: rt, srv, dir, core, account }
    }
    fn id(&self, uid: u32) -> String { format!("{}:INBOX:1:{uid}", self.account) }
    fn att(&self, uid: u32) -> String { store::attachment_row_id(&self.id(uid), 0) }
    fn put_row(&self, uid: u32) {
        let rows = vec![AttachmentIn { part: "2".into(), name: "notes.txt".into(), mime_type: "text/plain".into(), size_bytes: tiny_text().len() as u64,
            content_id: None, inline: false, encoding: "base64".into() }];
        self.core.store().put_attachment_rows(vec![(self.id(uid), rows)], true).unwrap();
    }
    fn path(&self, uid: u32) -> Option<String> {
        self.core.attachments(self.id(uid)).into_iter().find(|f| f.id == self.att(uid)).and_then(|f| f.local_path)
    }
    fn on_disk(&self, uid: u32) -> bool { self.path(uid).is_some_and(|p| std::path::Path::new(&p).is_file()) }
    /// Unit F2b: a file of mail `uid` the BACKGROUND kept at an earlier start: its row with its body, a real file, its place and its ledger line.
    fn kept_earlier(&self, uid: u32, at_ms: i64, ledger_bytes: u64) -> std::path::PathBuf {
        self.core.store().insert_messages(vec![row(&self.account, uid, at_ms, true)]).unwrap();
        self.put_row(uid);
        let p = self.dir.path().join(format!("kept-{uid}.txt"));
        std::fs::write(&p, tiny_text()).unwrap();
        assert!(self.core.store().set_attachment_local_path(&self.att(uid), Some(&p.to_string_lossy())).unwrap());
        let mut f = std::fs::OpenOptions::new().create(true).append(true).open(self.dir.path().join("attachment-autofetch.ledger")).unwrap();
        std::io::Write::write_all(&mut f, format!("ok\t{}\t{}\n", self.att(uid), ledger_bytes).as_bytes()).unwrap();
        p
    }
    /// The prefetch of the newest mail 7, whose file needs room in the total; waits until it is kept.
    fn keep_newest(&self) {
        self.core.store().insert_messages(vec![row(&self.account, 7, 1_700_000_007_000, false)]).unwrap();
        self.core.prefetch_bodies(&self.account, "INBOX");
        wait_until("the bodies settle", || self.core.settle_bodies(Duration::from_millis(1)));
        wait_until("the newest mail's file kept", || self.on_disk(7));
    }
    fn ledger(&self) -> String { std::fs::read_to_string(self.dir.path().join("attachment-autofetch.ledger")).unwrap_or_default() }
    fn facts(&self, uids: &[u32]) -> String {
        format!("(uid, place, on disk) {:?} | ledger lines {} | parts asked {}", uids.iter().map(|u| (*u, self.path(*u), self.on_disk(*u))).collect::<Vec<_>>(),
            self.ledger().lines().count(), self.srv.part_fetches().len())
    }
}

/// (F2a) The owner taps a file of the OLDEST mail on this device: the tap fetches it (one part) and keeps it, uncounted. A file the background kept
/// earlier (a newer mail) fills the total; then the prefetch keeps a newer mail's file and the total needs room. The drop takes the background's file
/// of the newer mail 4, and the tapped file of mail 3, older than both, stays on the disk with its place.
/// BROKEN COPY: attachments.rs `fetch_and_keep`, after `set_attachment_local_path` add
/// `crate::draft_files::download::auto::record_kept(&store, &id, &message_id, crate::draft_files::download::auto::mail_at(&store, &message_id).unwrap_or(0), data.len() as u64);`
/// (the tap is counted as the background's: mail 3 is the oldest key, its tapped file is dropped first: red on `tapped.exists()`).
#[test]
fn a_tapped_file_survives_the_drop() {
    let r = Rig::open(&[3, 7]);
    // mail 3, the oldest: stored with its body and its file's row, as the reader left it, no file yet
    r.core.store().insert_messages(vec![row(&r.account, 3, 1_700_000_003_000, true)]).unwrap();
    r.put_row(3);
    // mail 4: a file the background kept at an earlier start (row, body, file, its ledger line), nearly the whole total
    r.core.store().insert_messages(vec![row(&r.account, 4, 1_700_000_004_000, true)]).unwrap();
    r.put_row(4);
    let kept = r.dir.path().join("kept-4.txt");
    std::fs::write(&kept, tiny_text()).unwrap();
    assert!(r.core.store().set_attachment_local_path(&r.att(4), Some(&kept.to_string_lossy())).unwrap());
    {
        let mut f = std::fs::OpenOptions::new().create(true).append(true).open(r.dir.path().join("attachment-autofetch.ledger")).unwrap();
        std::io::Write::write_all(&mut f, format!("ok\t{}\t{}\n", r.att(4), TOTAL - 10).as_bytes()).unwrap();
    }
    r.core.set_body_source(&r.account, Arc::new(adapter(r.srv.port)));
    // the owner's tap on mail 3's file: one part from the server, kept on this device
    assert!(r.core.run(Command::DownloadAttachment { attachment_id: r.att(3) }).is_ok());
    wait_until("the tapped file on this device", || r.on_disk(3));
    let tapped = std::path::PathBuf::from(r.path(3).unwrap());
    assert_eq!(r.srv.part_fetches().len(), 1, "the tap fetched its one part: {}", r.facts(&[3, 4, 7]));
    // mail 7, the newest: the prefetch keeps its file, which needs room in the total
    r.core.store().insert_messages(vec![row(&r.account, 7, 1_700_000_007_000, false)]).unwrap();
    r.core.prefetch_bodies(&r.account, "INBOX");
    wait_until("the bodies settle", || r.core.settle_bodies(Duration::from_millis(1)));
    wait_until("the newest mail's file kept", || r.on_disk(7));
    assert!(!kept.exists() && r.path(4).is_none(), "the drop happened: the background's file of mail 4 is gone: {}", r.facts(&[3, 4, 7]));
    assert!(tapped.exists() && r.path(3).is_some(), "the tapped file of the oldest mail stays, with its place: {}", r.facts(&[3, 4, 7]));
    assert!(!r.ledger().contains(&r.att(3)), "the tapped file is never in the background's ledger: {}", r.facts(&[3, 4, 7]));
}

/// (F2b, the lead, 29 Nov 13:38: "a file the owner opened is the owner's") The background kept mail 3's file (the OLDEST) and mail 4's; the owner opens
/// mail 3's file (its page asks `DownloadAttachment`, which answers at once: the file is here, no part fetched). From then the file is out of the
/// background's count and out of its ledger, so when the prefetch's newest file needs room the drop takes mail 4's file, never the opened one.
/// RED ON 378c98c8e: the "already on this device" arm changes nothing, mail 3's file is the oldest key and is dropped first.
/// BROKEN COPY: attachment_download.rs `run`, the `owner_took` call in the already-on-this-device arm removed (the opened file is dropped: red).
#[test]
fn a_background_file_the_owner_opened_survives_the_drop() {
    let r = Rig::open(&[7]);
    let opened = r.kept_earlier(3, 1_700_000_003_000, 20);
    let other = r.kept_earlier(4, 1_700_000_004_000, TOTAL - 30);
    r.core.set_body_source(&r.account, Arc::new(adapter(r.srv.port)));
    assert!(r.core.run(Command::DownloadAttachment { attachment_id: r.att(3) }).is_ok(), "the open answers as before");
    std::thread::sleep(Duration::from_millis(300));
    assert!(r.srv.part_fetches().is_empty(), "the open of a file already here fetches nothing: {}", r.facts(&[3, 4]));
    let t = r.core.state(format!("attachment/{}/transfer", r.att(3))).unwrap_or_default();
    assert!(t.contains("on_this_mac"), "the page's answer is unchanged, the file is here: {t}");
    wait_until("the opened file out of the background's ledger (the rewrite runs on the core's blocking work: F2b correction)", || !r.ledger().contains(&r.att(3)));
    r.keep_newest();
    assert!(opened.exists() && r.path(3).is_some(), "the opened file of the oldest mail stays, with its place: {}", r.facts(&[3, 4, 7]));
    assert!(!other.exists() && r.path(4).is_none(), "the drop took the background's file of mail 4 instead: {}", r.facts(&[3, 4, 7]));
}

/// (F2b, the control) The same two background files and NO open: the oldest mail's file (mail 3) is dropped first, and its room is enough, so mail 4's
/// stays. Proves the opened test's survival comes from the open, not from the sizes.
/// BROKEN COPY: attachment_download.rs, call `owner_took` for every file a DownloadAttachment names, or attachment_auto.rs `make_room` taking the
/// NEWEST key: mail 3's file stays (red).
#[test]
fn an_unopened_background_file_is_still_dropped_first() {
    let r = Rig::open(&[7]);
    let oldest = r.kept_earlier(3, 1_700_000_003_000, 100);
    let newer = r.kept_earlier(4, 1_700_000_004_000, TOTAL - 110);
    r.core.set_body_source(&r.account, Arc::new(adapter(r.srv.port)));
    r.keep_newest();
    assert!(!oldest.exists() && r.path(3).is_none(), "the unopened oldest mail's file is dropped first: {}", r.facts(&[3, 4, 7]));
    assert!(newer.exists() && r.path(4).is_some(), "its room was enough: mail 4's file stays: {}", r.facts(&[3, 4, 7]));
}
