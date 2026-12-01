//! unit F3, correction 2 (ruling F3.12; the lead's three cargo runs on 0e3501e4b: `UID FETCH 7 (UID BODY.PEEK[n])` for a file of the mail the prefetch had just
//! fetched whole, and `files: … dropped=0 … by=prefetch` then `… dropped=1 … by=auto` 6 ms apart): (A) the automatic fetch takes no file of a mail a keep
//! pass holds (claimed for its body, `Bodies::in_flight`, until its files are written); (B) the keep's `make_room` is the one that makes the room: it sees
//! the files kept before this start, and no automatic fetch drops them first for a file the keep is writing.
//!
//! THE RACE HELD OPEN, so each test fails on the old code by its own assertion every time, never by its timing: a relay on 127.0.0.1 keeps the scripted
//! server's answer back (`Gate`, engine_attachments.rs' own). The prefetch has claimed mail 7 and its whole-message fetch is out (the server logged it), the
//! keep cannot run; the automatic fetch, held by the battery until then, is let go and decides on mail 7's file while the keep holds the mail.
//! Over 127.0.0.1 fakes only; nothing leaves this Mac. Counts, booleans and ids only in the assertions (never a mail's or a file's text).
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/body_r2_server/mod.rs"]
mod server;

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use base64::Engine as _;
use contracts::*;
use engine::bodies::crawl::Conditions;
use engine::RustCore;
use server::{Fixture, Server};
use store::{AttachmentIn, NewMessage};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const USER: &str = "owner@example.test";
const WAIT: Duration = Duration::from_secs(30);
const STATE: &str = "attachment/auto-fetch/transfer";
const TOTAL: u64 = contracts::constants::FILES_KEPT_TOTAL_MAX_BYTES;

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn tiny_text() -> Vec<u8> { b"Notes of the meeting. Next step: sign.\n".to_vec() }

/// A mail with a text body (part 1) and one text file (part 2, base64).
fn mail(uid: u32) -> Fixture {
    let b64 = base64::engine::general_purpose::STANDARD.encode(tiny_text());
    let raw = format!("From: Compta <compta@files.example>\r\nTo: owner@example.test\r\nSubject: Facture {uid}\r\nMessage-ID: <{uid}@files.example>\r\nMIME-Version: 1.0\r\n\
Content-Type: multipart/mixed; boundary=\"mix\"\r\n\r\n--mix\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nVoir le fichier.\r\n--mix\r\nContent-Type: text/plain; name=\"notes.txt\"\r\n\
Content-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"notes.txt\"\r\n\r\n{b64}\r\n--mix--\r\n");
    Fixture { raw: raw.into_bytes(), sections: vec![("2".to_string(), b64.into_bytes())] }
}

/// A relay on 127.0.0.1 between the core and the scripted server. While `hold` is set it keeps the server's bytes back (engine_attachments.rs' `Gate`).
struct Gate { hold: AtomicBool }

async fn relay(target: u16, gate: Arc<Gate>) -> u16 {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let port = listener.local_addr().unwrap().port();
    tokio::spawn(async move {
        loop {
            let Ok((client, _)) = listener.accept().await else { return };
            let gate = gate.clone();
            tokio::spawn(async move {
                let Ok(upstream) = TcpStream::connect(("127.0.0.1", target)).await else { return };
                let ((mut cr, mut cw), (mut sr, mut sw)) = (client.into_split(), upstream.into_split());
                let up = tokio::spawn(async move { let _ = tokio::io::copy(&mut cr, &mut sw).await; });
                let mut buf = [0u8; 4096];
                loop {
                    let n = match sr.read(&mut buf).await { Ok(0) | Err(_) => break, Ok(n) => n };
                    while gate.hold.load(Ordering::SeqCst) { tokio::time::sleep(Duration::from_millis(10)).await; }
                    if cw.write_all(&buf[..n]).await.is_err() { break; }
                }
                up.abort();
            });
        }
    });
    port
}

struct Rig { _rt: tokio::runtime::Runtime, srv: Server, gate: Arc<Gate>, port: u16, dir: tempfile::TempDir, core: RustCore, account: String }

impl Rig {
    fn open(on_server: &[u32]) -> Rig {
        let rt = tokio::runtime::Runtime::new().unwrap();
        let srv = rt.block_on(Server::start(&[], 1));
        for uid in on_server { srv.put(*uid, mail(*uid)); }
        let gate = Arc::new(Gate { hold: AtomicBool::new(false) });
        let port = rt.block_on(relay(srv.port, gate.clone()));
        let dir = tempfile::tempdir().unwrap();
        let core = RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens");
        let cfg = AccountConfig {
            imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
            smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
        };
        let account = core.store().add_account(USER, "Owner", MailProvider::Microsoft, "svc\u{1f}acct", false, cfg, 1).unwrap();
        Rig { _rt: rt, srv, gate, port, dir, core, account }
    }
    fn id(&self, uid: u32) -> String { format!("{}:INBOX:1:{uid}", self.account) }
    fn att(&self, uid: u32) -> String { store::attachment_row_id(&self.id(uid), 0) }
    /// A stored INBOX mail with its UID; `body`: its body is stored (an earlier start fetched it), else the prefetch's to fetch.
    fn store_mail(&self, uid: u32, at_ms: i64, body: bool) {
        self.core.store().insert_messages(vec![NewMessage {
            message: Message {
                id: self.id(uid), thread_id: format!("{}:<{uid}@thread>", self.account), account_id: self.account.clone(), sender_name: "Compta".into(), from_address: "compta@files.example".into(),
                to: vec![USER.into()], subject: format!("Facture {uid}"), preview: "Voir le fichier".into(), received_at_ms: at_ms, read: false, archived: false,
                folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
                reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
            },
            remote_id: Some(uid.to_string()), body_text: body.then(|| "Voir le fichier.".to_string()), body_html: None, has_list_header: false, size_bytes: Some(2_000), tab_id: None,
        }]).unwrap();
    }
    /// The mail's file row with no place on this device (as a keep leaves it between its rows and its file, or a body fetched rows only).
    fn row(&self, uid: u32) {
        let r = AttachmentIn { part: "2".into(), name: "notes.txt".into(), mime_type: "text/plain".into(), size_bytes: tiny_text().len() as u64, content_id: None, inline: false, encoding: "base64".into() };
        self.core.store().put_attachment_rows(vec![(self.id(uid), vec![r])], true).unwrap();
    }
    /// Mail 3's file, kept by the background at an earlier start: its row, a real file and its ledger line counting `bytes`.
    fn kept_earlier(&self, uid: u32, at_ms: i64, bytes: u64) -> std::path::PathBuf {
        self.store_mail(uid, at_ms, true);
        self.row(uid);
        let p = self.dir.path().join(format!("kept-{uid}.txt"));
        std::fs::write(&p, tiny_text()).unwrap();
        assert!(self.core.store().set_attachment_local_path(&self.att(uid), Some(&p.to_string_lossy())).unwrap());
        let mut f = std::fs::OpenOptions::new().create(true).append(true).open(self.dir.path().join("attachment-autofetch.ledger")).unwrap();
        std::io::Write::write_all(&mut f, format!("ok\t{}\t{bytes}\n", self.att(uid)).as_bytes()).unwrap();
        p
    }
    fn source(&self) {
        let a = sync_imap::ImapAdapter::new(sync_imap::ImapConfig {
            account_id: "acc".into(), account_name: "acc".into(), host: "127.0.0.1".into(), port: self.port, security: sync_imap::Security::PlainLoopbackOnly,
            username: USER.into(), auth: sync_imap::Auth::Password("app-password".into()), extra_roots_der: Vec::new(), limits: imap_fakes::limits(),
        });
        self.core.set_body_source(&self.account, Arc::new(a));
    }
    fn on_disk(&self, uid: u32) -> bool {
        self.core.attachments(self.id(uid)).into_iter().find(|f| f.id == self.att(uid)).and_then(|f| f.local_path).is_some_and(|p| std::path::Path::new(&p).is_file())
    }
    fn state(&self) -> serde_json::Value { serde_json::from_str(&self.core.state(STATE.to_string()).unwrap_or_default()).unwrap_or(serde_json::Value::Null) }
    fn n(&self, key: &str) -> u64 { self.state()[key].as_u64().unwrap_or(0) }
    fn lines(&self) -> Vec<String> {
        std::fs::read_to_string(self.dir.path().join("core.log")).unwrap_or_default().lines().filter(|l| l.contains("files: ")).map(str::to_string).collect()
    }
    fn parts_of(&self, uid: u32) -> Vec<String> { self.srv.part_fetches().into_iter().filter(|l| l.contains(&format!("FETCH {uid} "))).collect() }
    fn facts(&self) -> String { format!("state {} | parts {:?} | lines {:?}", self.core.state(STATE.to_string()).unwrap_or_default(), self.srv.part_fetches(), self.lines()) }

    /// The race held open. Mail 3's file kept earlier at `TOTAL - 10` bytes; mail 6 on the server; mail 7 on the server with its row and no place, which
    /// the backfill queues (`on_source`) while the battery holds the automatic fetch. A tap of mail 6's file leaves one logged-in session in the adapter's
    /// pool; the gate holds the server; the prefetch claims 6 and 7 and its whole-message fetch is logged; the battery lets go and the automatic fetch
    /// decides on mail 7's file while the keep holds the mail: on the old code it makes room (mail 3's file leaves the disk) and goes on to fetch the
    /// part; with F3.12 it skips (skipped 1). Then the gate lets go and the keep runs. Answers mail 3's file.
    fn race() -> (Rig, std::path::PathBuf) {
        let r = Rig::open(&[6, 7]);
        let old = r.kept_earlier(3, 1_700_000_003_000, TOTAL - 10);
        r.store_mail(7, 1_700_000_007_000, false);
        r.row(7);
        let bg = r.core.background();
        bg.set_conditions(Conditions { battery_percent: Some(5), charging: false, thermal_serious: false });
        r.source();
        wait_until("the backfill queued mail 7's file", || r.n("queued") == 1);
        r.store_mail(6, 1_700_000_006_000, false);
        r.row(6);
        assert!(r.core.run(Command::DownloadAttachment { attachment_id: r.att(6) }).is_ok(), "the tap of mail 6's file is taken");
        wait_until("the tap kept mail 6's file (a session stays logged in)", || r.on_disk(6));
        r.gate.hold.store(true, Ordering::SeqCst);
        r.core.prefetch_bodies(&r.account, "INBOX");
        wait_until("the prefetch's whole-message fetch is out", || r.srv.fetches().iter().any(|l| l.contains("BODY.PEEK[]")));
        bg.set_conditions(Conditions { battery_percent: Some(90), charging: true, thermal_serious: false });
        wait_until("the automatic fetch decided on mail 7's file while the keep holds it", || !old.exists() || r.n("skipped") >= 1);
        r.gate.hold.store(false, Ordering::SeqCst);
        wait_until("mail 7's file kept", || r.on_disk(7));
        wait_until("the bodies settle", || r.core.settle_bodies(Duration::from_millis(1)));
        wait_until("the automatic fetch is done with mail 7's file", || r.n("queued") == 0 && r.n("skipped") + r.n("fetched") + r.n("failed") >= 1);
        (r, old)
    }
}

/// (F3.12 A) The automatic fetch takes no file of a mail a keep pass holds: no part fetch of mail 7, nothing fetched automatically, the held file skipped.
/// BROKEN COPY: attachment_auto.rs `one`, delete `if lock(&b.in_flight).contains(&f.message_id) { return Pre::Held; }` (the part is fetched: red).
#[test]
fn the_automatic_fetch_takes_no_file_of_a_mail_the_keep_holds() {
    let (r, _old) = Rig::race();
    assert_eq!(r.n("fetched"), 0, "nothing of the held mail fetched automatically: {}", r.facts());
    assert!(r.parts_of(7).is_empty(), "no part of mail 7 asked of the server (the prefetch's own bytes were kept): {}", r.facts());
    assert_eq!(r.n("skipped"), 1, "the held file skipped once: {}", r.facts());
}

/// (F3.12 B) The keep makes its own room on the loaded total: its keeping line drops mail 3's file (kept before this start), the total holds mail 7's
/// file alone, and no automatic line says it dropped anything.
/// BROKEN COPY: as (A): the automatic fetch drops mail 3's file first, and the keep's line says dropped=0 (red).
#[test]
fn the_keep_makes_its_room_on_the_total_kept_before_this_start() {
    let (r, old) = Rig::race();
    let lines = r.lines();
    let prefetch: Vec<&String> = lines.iter().filter(|l| l.ends_with("by=prefetch")).collect();
    assert_eq!(prefetch.len(), 1, "one keeping line of the prefetch: {}", r.facts());
    assert!(prefetch[0].contains(&format!("files: kept=1 bytes={} dropped=1 total={} by=prefetch", tiny_text().len(), tiny_text().len())), "the keep dropped mail 3's file itself: {}", r.facts());
    assert!(!lines.iter().any(|l| l.ends_with("by=auto")), "no automatic keep, no automatic drop: {}", r.facts());
    assert!(!old.exists(), "mail 3's file left the disk: {}", r.facts());
    assert_eq!(r.n("bytes_on_disk"), tiny_text().len() as u64, "the total holds mail 7's file alone: {}", r.facts());
}
