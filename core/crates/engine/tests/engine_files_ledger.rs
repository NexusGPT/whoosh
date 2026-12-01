//! unit F2b correction (the lead, 29 Nov 13:50): the ledger's rewrite when the owner opens a counted file (attachment_auto.rs `owner_took`) and the
//! background's append of a newly kept file (`record_kept`) never interleave: after both, a fresh load of the ledger counts the new file and not the
//! opened one. The order the fault needs is made by the engine's test door (`ledger_door`: the rewrite waits between its read and its write while
//! `<data dir>/ledger-rewrite.door` exists). Its own file: one process, so no other test meets the door. Over the scripted IMAP server of body-r2
//! (127.0.0.1 only); counts, booleans and ids only in the assertions.
//!
//! RED on 005f91ca1 plus the door: the rewrite reads the ledger, waits, the background appends mail 7's `ok` line, the rewrite writes its old copy:
//! mail 7's line is lost (a kept file never counted). BROKEN COPY of the correction: attachment_auto.rs `owner_took`, the rewrite outside the ledger's
//! lock again (red the same way).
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
/// How long the test lets the background try to append while the rewrite waits at its door (with the correction the append waits for the lock).
const WINDOW: Duration = Duration::from_secs(10);

fn wait_until(what: &str, within: Duration, mut ok: impl FnMut() -> bool) -> bool {
    let t0 = Instant::now();
    while t0.elapsed() < within {
        if ok() { return true; }
        std::thread::sleep(Duration::from_millis(20));
    }
    eprintln!("not reached within {within:?}: {what}");
    false
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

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

fn mail(uid: u32) -> Fixture {
    let b64 = base64::engine::general_purpose::STANDARD.encode(tiny_text());
    let raw = format!("From: Compta <compta@files.example>\r\nTo: owner@example.test\r\nSubject: Facture {uid}\r\nMessage-ID: <{uid}@files.example>\r\nMIME-Version: 1.0\r\n\
Content-Type: multipart/mixed; boundary=\"mix\"\r\n\r\n--mix\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nVoir le fichier ci-joint.\r\n\
--mix\r\nContent-Type: text/plain; name=\"notes.txt\"\r\nContent-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"notes.txt\"\r\n\r\n{b64}\r\n--mix--\r\n");
    Fixture { raw: raw.into_bytes(), sections: vec![("2".to_string(), b64.into_bytes())] }
}

/// (F2b correction, (1)) The owner opens mail 3's counted file while the background keeps mail 7's: the rewrite waits at its door after its read, the
/// prefetch keeps mail 7's file in that window, then the door opens. A fresh read of the ledger (the lines a new start loads) holds mail 7's `ok` line
/// and no line of mail 3's.
#[test]
fn an_open_and_a_background_keep_at_once_lose_no_ledger_line() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let srv = rt.block_on(Server::start(&[], 1));
    srv.put(7, mail(7));
    let dir = tempfile::tempdir().unwrap();
    let core = Arc::new(RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens"));
    let account = core.store().add_account(USER, "Owner", MailProvider::Microsoft, "svc\u{1f}acct", false, config(), 1).unwrap();
    let id = |uid: u32| format!("{account}:INBOX:1:{uid}");
    let att = |uid: u32| store::attachment_row_id(&id(uid), 0);
    let ledger_path = dir.path().join("attachment-autofetch.ledger");
    let ledger = || std::fs::read_to_string(&ledger_path).unwrap_or_default();
    let on_disk = |uid: u32| core.attachments(id(uid)).into_iter().find(|f| f.id == att(uid)).and_then(|f| f.local_path).is_some_and(|p| std::path::Path::new(&p).is_file());
    // mail 3: a file the background kept at an earlier start (row, body, file, its ledger line)
    core.store().insert_messages(vec![row(&account, 3, 1_700_000_003_000, true)]).unwrap();
    core.store().put_attachment_rows(vec![(id(3), vec![AttachmentIn { part: "2".into(), name: "notes.txt".into(), mime_type: "text/plain".into(),
        size_bytes: tiny_text().len() as u64, content_id: None, inline: false, encoding: "base64".into() }])], true).unwrap();
    let kept = dir.path().join("kept-3.txt");
    std::fs::write(&kept, tiny_text()).unwrap();
    assert!(core.store().set_attachment_local_path(&att(3), Some(&kept.to_string_lossy())).unwrap());
    std::fs::write(&ledger_path, format!("ok\t{}\t{}\n", att(3), tiny_text().len())).unwrap();
    core.set_body_source(&account, Arc::new(adapter(srv.port)));
    // the door: the rewrite will wait between its read and its write
    let door = dir.path().join("ledger-rewrite.door");
    std::fs::write(&door, b"").unwrap();
    let opener = { let (c, a3) = (core.clone(), att(3)); std::thread::spawn(move || c.run(Command::DownloadAttachment { attachment_id: a3 }).is_ok()) };
    let log = || std::fs::read_to_string(dir.path().join("core.log")).unwrap_or_default();
    assert!(wait_until("the rewrite at its door", WAIT, || log().contains("files: the ledger's rewrite waits at its door")), "the open reached the ledger's rewrite: {}", ledger());
    // in that window, the background keeps mail 7's file (with the correction its append waits for the lock: the window then ends unreached)
    core.store().insert_messages(vec![row(&account, 7, 1_700_000_007_000, false)]).unwrap();
    core.prefetch_bodies(&account, "INBOX");
    let in_window = wait_until("mail 7's line in the ledger while the door holds", WINDOW, || ledger().contains(&att(7)));
    std::fs::remove_file(&door).unwrap();
    assert!(opener.join().unwrap(), "the open answers as before");
    assert!(wait_until("the bodies settle", WAIT, || core.settle_bodies(Duration::from_millis(1))));
    assert!(wait_until("mail 7's file kept", WAIT, || on_disk(7)), "the background kept mail 7's file");
    assert!(wait_until("the rewrite done (mail 3's line gone)", WAIT, || !ledger().contains(&att(3))), "the opened file left the ledger: {}", ledger());
    std::thread::sleep(Duration::from_millis(300));
    let fresh = ledger();
    assert!(fresh.lines().any(|l| l.starts_with(&format!("ok\t{}\t", att(7)))), "a fresh load counts mail 7's file (appended in the window: {in_window}): {fresh:?}");
    assert!(!fresh.contains(&att(3)), "a fresh load does not count the opened file: {fresh:?}");
}
