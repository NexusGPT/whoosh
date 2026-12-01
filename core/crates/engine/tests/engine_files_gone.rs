//! unit F3.11 (the lead, 29 Nov: "A MAIL THAT LEAVES THE STORE TAKES ITS KEPT FILES WITH IT"): at every path of the engine that removes a mail from the
//! store, the mail's files leave the disk and the background's total in the same act, whoever kept them (the owner's tap, the reader's body, the
//! background), with ONE core.log line `files: removed=N bytes=B by=gone`. Before F3.11 they stayed until the next start's sweep (attachments.rs
//! `sweep_orphan_files`). Paths 1 and 2 only (the lead's F3.11 as reduced); an account's removal and the way back of Unarchive, Not spam and Undo
//! are not built: swept at the next start, the total wrong until then. Every file of a mail is under `<data dir>/attachments/<folder key of its mail id>/` (attachments.rs `write_file`, :65-73).
//! Counts, booleans, ids and paths only in the assertions (never a mail's or a file's text). Everything over 127.0.0.1 fakes; nothing leaves this Mac.
//!
//! Each test names its BROKEN COPY (one edit, run, undo; the lead runs them).
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/body_r2_server/mod.rs"]
mod server;
#[allow(dead_code)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;

use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, Instant};

use base64::Engine as _;
use contracts::*;
use async_trait::async_trait;
use engine::bodies::BodySource;
use engine::{RustCore, TestTransport};
use secrets::{MemoryKeychain, Namespace};
use server::{Fixture, Server};
use store::{AttachmentIn, NewMessage, Store};

const USER: &str = "owner@example.test";
const PW: &str = "app-password";
const WAIT: Duration = Duration::from_secs(30);
const STATE: &str = "attachment/auto-fetch/transfer";

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

/// The engine's folder of a mail's files (attachments.rs `folder_key`: FNV-1a of the mail id, 16 hex digits), copied here; `the_tests_key_is_the_engines`
/// below proves the copy against a file the engine itself wrote.
fn folder_key(message_id: &str) -> String {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for b in message_id.bytes() { h ^= u64::from(b); h = h.wrapping_mul(0x0100_0000_01b3); }
    format!("{h:016x}")
}

fn tiny_text() -> Vec<u8> { b"Notes of the meeting. Next step: sign.\n".to_vec() }

/// A file this mail holds on this device, as the engine leaves one: its row, the file under the mail's folder, and (`background`) the ledger line
/// of a file the background kept; a tapped file has no ledger line. Answers the file's path.
fn hold_file(store: &Store, dir: &Path, message_id: &str, ordinal: usize, background: bool) -> PathBuf {
    let folder = dir.join("attachments").join(folder_key(message_id));
    std::fs::create_dir_all(&folder).unwrap();
    let p = folder.join(format!("{ordinal:03}-file{ordinal}.txt"));
    std::fs::write(&p, tiny_text()).unwrap();
    let id = store::attachment_row_id(message_id, ordinal);
    assert!(store.set_attachment_local_path(&id, Some(&p.to_string_lossy())).unwrap(), "the row {id} takes its place");
    if background {
        let mut f = std::fs::OpenOptions::new().create(true).append(true).open(dir.join("attachment-autofetch.ledger")).unwrap();
        std::io::Write::write_all(&mut f, format!("ok\t{id}\t{}\n", tiny_text().len()).as_bytes()).unwrap();
    }
    p
}

fn rows(store: &Store, message_id: &str, n: usize) {
    let r: Vec<AttachmentIn> = (0..n).map(|i| AttachmentIn {
        part: (i + 2).to_string(), name: format!("file{i}.txt"), mime_type: "text/plain".into(), size_bytes: tiny_text().len() as u64, content_id: None, inline: false, encoding: "base64".into(),
    }).collect();
    store.put_attachment_rows(vec![(message_id.to_string(), r)], true).unwrap();
}

fn gone_lines(dir: &Path) -> Vec<String> {
    std::fs::read_to_string(dir.join("core.log")).unwrap_or_default().lines().filter(|l| l.contains("by=gone")).map(str::to_string).collect()
}

fn state(core: &RustCore) -> serde_json::Value { serde_json::from_str(&core.state(STATE.to_string()).unwrap_or_default()).unwrap_or(serde_json::Value::Null) }

// ---- the body rig (the scripted server of body-r2): the prefetch, the reader's body, `left_the_folder` ----

fn mail(uid: u32) -> Fixture {
    let b64 = base64::engine::general_purpose::STANDARD.encode(tiny_text());
    let raw = format!("From: Compta <compta@files.example>\r\nTo: owner@example.test\r\nSubject: Facture {uid}\r\nMessage-ID: <{uid}@files.example>\r\nMIME-Version: 1.0\r\n\
Content-Type: multipart/mixed; boundary=\"mix\"\r\n\r\n--mix\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nVoir le fichier.\r\n--mix\r\nContent-Type: text/plain; name=\"notes.txt\"\r\n\
Content-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"notes.txt\"\r\n\r\n{b64}\r\n--mix--\r\n");
    Fixture { raw: raw.into_bytes(), sections: vec![("2".to_string(), b64.into_bytes())] }
}

struct BodyRig { _rt: tokio::runtime::Runtime, srv: Server, dir: tempfile::TempDir, core: RustCore, account: String }

impl BodyRig {
    fn open(on_server: &[u32]) -> BodyRig {
        let rt = tokio::runtime::Runtime::new().unwrap();
        let srv = rt.block_on(Server::start(&[], 1));
        for uid in on_server { srv.put(*uid, mail(*uid)); }
        let dir = tempfile::tempdir().unwrap();
        let core = RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens");
        let cfg = AccountConfig {
            imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
            smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
        };
        let account = core.store().add_account(USER, "Owner", MailProvider::Microsoft, "svc\u{1f}acct", false, cfg, 1).unwrap();
        BodyRig { _rt: rt, srv, dir, core, account }
    }
    fn id(&self, uid: u32) -> String { format!("{}:INBOX:1:{uid}", self.account) }
    /// A stored mail of INBOX with its UID and NO body (the prefetch's to fetch).
    fn store_mail(&self, uid: u32, at_ms: i64) {
        let id = self.id(uid);
        self.core.store().insert_messages(vec![NewMessage {
            message: Message {
                id: id.clone(), thread_id: format!("{}:<{uid}@thread>", self.account), account_id: self.account.clone(), sender_name: "Compta".into(), from_address: "compta@files.example".into(),
                to: vec![USER.into()], subject: format!("Facture {uid}"), preview: "Voir le fichier".into(), received_at_ms: at_ms, read: false, archived: false,
                folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
                reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
            },
            remote_id: Some(uid.to_string()), body_text: None, body_html: None, has_list_header: false, size_bytes: Some(2_000), tab_id: None,
        }]).unwrap();
    }
    fn source(&self) {
        let a = sync_imap::ImapAdapter::new(sync_imap::ImapConfig {
            account_id: "acc".into(), account_name: "acc".into(), host: "127.0.0.1".into(), port: self.srv.port, security: sync_imap::Security::PlainLoopbackOnly,
            username: USER.into(), auth: sync_imap::Auth::Password(PW.into()), extra_roots_der: Vec::new(), limits: imap_fakes::limits(),
        });
        self.core.set_body_source(&self.account, Arc::new(a));
    }
    fn place(&self, uid: u32, ordinal: usize) -> Option<String> {
        let att = store::attachment_row_id(&self.id(uid), ordinal);
        self.core.attachments(self.id(uid)).into_iter().find(|f| f.id == att).and_then(|f| f.local_path)
    }
}

/// The copy of the folder key above is the engine's: the prefetch keeps mail 6's file, and its place is under `attachments/<folder_key(mail 6)>/`.
/// No broken copy: it guards the other tests' rig (a wrong key would put their files where the engine never looks).
#[test]
fn the_tests_key_is_the_engines() {
    let r = BodyRig::open(&[6]);
    r.store_mail(6, 1_700_000_006_000);
    r.source();
    r.core.prefetch_bodies(&r.account, "INBOX");
    wait_until("mail 6's file kept", || r.place(6, 0).is_some_and(|p| Path::new(&p).is_file()));
    let p = PathBuf::from(r.place(6, 0).unwrap());
    assert_eq!(p.parent().unwrap(), r.dir.path().join("attachments").join(folder_key(&r.id(6))), "the engine's folder of a mail's files is the test's key");
}

/// F3.13 (1): a server that no longer lists mail 5 (`gone`, as the adapter says after its three asks and its `UID SEARCH`) and sends mail 6 whole. The
/// scripted server cannot say it: a UID it holds no fixture for gets a generated body (body_r2_server `Shape::Whole` by default, so mail 5 was KEPT with
/// no file rows, its rows deleted, never removed), and a UID with a shape is listed by its search.
struct LeftTheFolder { six: Vec<u8> }
#[async_trait]
impl BodySource for LeftTheFolder {
    async fn fetch_bodies(&self, _folder: &str, uids: &[u32]) -> Result<Vec<(u32, Vec<u8>)>, CoreError> { Ok(uids.iter().filter(|u| **u == 6).map(|u| (*u, self.six.clone())).collect()) }
    fn gone(&self, _folder: &str, uid: u32) -> bool { uid == 5 }
}

/// (F3.11, path 1, bodies.rs `left_the_folder`) A body fetch finds the mail gone from the server: its row goes, and now its files go with it, the
/// background's (counted in the total) and the tapped one (no ledger line), in the same act; the total keeps only the other mail's file; one line.
/// BROKEN COPY: bodies.rs `left_the_folder`, delete the `mails_left` call on the `gone` line (the folder stays until the next start: red).
#[test]
fn a_mail_that_left_the_folder_leaves_no_file_on_disk() {
    let r = BodyRig::open(&[]);   // the body source is `LeftTheFolder`: mail 5 gone, mail 6 sent whole
    r.store_mail(5, 1_700_000_005_000);
    rows(&r.core.store(), &r.id(5), 2);
    let kept = hold_file(&r.core.store(), r.dir.path(), &r.id(5), 0, true);
    let tapped = hold_file(&r.core.store(), r.dir.path(), &r.id(5), 1, false);
    r.store_mail(6, 1_700_000_006_000);
    r.core.set_body_source(&r.account, Arc::new(LeftTheFolder { six: mail(6).raw }));
    r.core.prefetch_bodies(&r.account, "INBOX");
    wait_until("mail 5 left the store", || r.core.store().message(&r.id(5)).ok().flatten().is_none());
    wait_until("mail 6's file kept", || r.place(6, 0).is_some_and(|p| Path::new(&p).is_file()));
    wait_until("the bodies settle", || r.core.settle_bodies(Duration::from_millis(1)));
    let folder = r.dir.path().join("attachments").join(folder_key(&r.id(5)));
    let s = state(&r.core);
    assert!(!kept.exists() && !tapped.exists() && !folder.exists(), "mail 5's files left the disk with it (kept {}, tapped {}, folder {}): {s} {:?}", kept.exists(), tapped.exists(), folder.exists(), gone_lines(r.dir.path()));
    assert_eq!(s["bytes_on_disk"].as_u64(), Some(tiny_text().len() as u64), "the background's total holds mail 6's file only: {s}");
    let lines = gone_lines(r.dir.path());
    assert_eq!(lines.len(), 1, "one line for the removal: {lines:?}");
    assert!(lines[0].contains(&format!("files: removed=2 bytes={} by=gone", 2 * tiny_text().len())), "the line counts both files and their bytes: {lines:?}");
}

// ---- the sync rig (the in-process IMAP fake with no change lists, woken by IDLE): the resync, an account's removal ----

fn detector() -> Box<dyn engine::Detect> { Box::new(autoconfig::Detector::new(detect_fakes::FakeHttp::default(), detect_fakes::FakeDns::default(), detect_fakes::FakeProbe::default())) }

struct SyncRig { core: RustCore, account: String, imap: imap_fakes::FakeImap, _smtp: imap_fakes::smtp::FakeSmtp, _rt: tokio::runtime::Runtime, dir: tempfile::TempDir }

/// An account with 3 INBOX mails synced over a fake with NO change lists, listening by IDLE (engine_plain_resync.rs's rig).
fn synced() -> SyncRig {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(imap_fakes::FakeImap::start());
    imap.with(|s| { s.qresync = false; s.cap_condstore = false; });
    imap.seed("INBOX", 3);
    let smtp = rt.block_on(imap_fakes::smtp::FakeSmtp::start(USER, PW));
    let dir = tempfile::tempdir().unwrap();
    let core = RustCore::with_parts(Store::open(&dir.path().join("whoosh.sqlite")).unwrap(), Arc::new(MemoryKeychain::new(Namespace::rig())), detector(), TestTransport::PlainLoopback);
    let config = AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: imap.port, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: smtp.port,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    };
    let account = core.run(Command::AddAccountConfigured { address: USER.into(), display_name: Some("Owner".into()), config, password: SecretText { value: PW.into() } }).expect("added").created_id.unwrap();
    wait_until("listening", || core.sync_phase(&account) == Some(engine::SyncPhase::Listening));
    wait_until("the IDLE connection", || imap.with(|s| s.idle_starts >= 1));
    wait_until("the three mails stored", || core.store().uids_in_folder(&account, "INBOX").unwrap().len() == 3);
    std::thread::sleep(Duration::from_millis(300));   // the fake drops a change announced between its IDLE count and its wait (engine_plain_resync.rs)
    SyncRig { core, account, imap, _smtp: smtp, _rt: rt, dir }
}

impl SyncRig {
    fn inbox(&self) -> Vec<(u32, String)> { let mut v = self.core.store().uids_in_folder(&self.account, "INBOX").unwrap(); v.sort(); v }
    /// One INBOX mail with a tapped file on this device (its row, the file, no ledger line).
    fn with_file(&self, id: &str) -> PathBuf { rows(&self.core.store(), id, 1); hold_file(&self.core.store(), self.dir.path(), id, 0, false) }
    /// The server expunges one INBOX mail (another client deleted it), then wakes the IDLE.
    fn expunge(&self, uid: u32) {
        self.imap.with(|s| {
            let b = s.boxes.iter_mut().find(|b| b.name == "INBOX").unwrap();
            let at = b.msgs.iter().position(|m| m.uid == uid).expect("the mail is in INBOX on the server");
            b.msgs.remove(at);
            b.highest_modseq += 1;
            b.expunged.push((uid, b.highest_modseq));
            b.version += 1;
        });
        self.imap.change_flags("INBOX", &[], "\\Seen");
    }
}

/// (F3.11, path 2, sync.rs `apply_changes`: the resync's vanished mails) The server no longer lists an INBOX mail: the resync deletes its row, and now its
/// files with it; one line.
/// BROKEN COPY: sync.rs:618, delete the `mails_left` call after `delete_messages(gone…)` (the folder stays until the next start: red).
#[test]
fn a_mail_the_resync_removed_leaves_no_file_on_disk() {
    let s = synced();
    let (uid, id) = s.inbox()[1].clone();
    let file = s.with_file(&id);
    s.expunge(uid);
    wait_until("the resync removed the mail", || s.core.store().message(&id).ok().flatten().is_none());
    let folder = s.dir.path().join("attachments").join(folder_key(&id));
    wait_until("its folder left the disk", || !folder.exists());
    assert!(!file.exists(), "the tapped file left the disk with its mail");
    let lines = gone_lines(s.dir.path());
    assert!(lines.iter().any(|l| l.contains(&format!("files: removed=1 bytes={} by=gone", tiny_text().len()))), "one line for the removal: {lines:?}");
}
