//! Unit A2 (24 Nov 2026), the owner on his iPhone: [words not kept]. A kept file's row held the absolute
//! path of the data folder of its time; after the app is installed again that folder has another path, so the row names a file that is not
//! there. These tests prove, over the real core (`open_production`, a temporary data folder, made-up files only, no server: the body source
//! is a counter that fails if asked), that a file kept under an earlier install's folder is found under the current one by every engine path
//! that reads it (rulings A2.2, A2.4 (2) and (4)), and that the start's sweep of orphan files does not delete it.
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use async_trait::async_trait;
use contracts::*;
use engine::bodies::BodySource;
use engine::RustCore;
use store::{AttachmentIn, NewMessage};

const USER: &str = "owner@example.test";
const UID: u32 = 7;

/// A body source that counts every question and answers a part only when `serve` holds bytes (else it fails: "a source that fails if asked").
struct Counting { asked: AtomicUsize, serve: Option<Vec<u8>> }
#[async_trait]
impl BodySource for Counting {
    async fn fetch_bodies(&self, _folder: &str, _uids: &[u32]) -> Result<Vec<(u32, Vec<u8>)>, CoreError> {
        self.asked.fetch_add(1, Ordering::SeqCst);
        Err(CoreError::Unexpected { reason_words: "this test's server is never asked for a body".into() })
    }
    async fn fetch_part(&self, _folder: &str, _uid: u32, _part: &str) -> Result<Vec<u8>, CoreError> {
        self.asked.fetch_add(1, Ordering::SeqCst);
        self.serve.clone().ok_or_else(|| CoreError::Unexpected { reason_words: "this test's server must not be asked: the file is on this device".into() })
    }
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

fn mail(account: &str) -> NewMessage {
    NewMessage {
        message: Message {
            id: format!("{account}:INBOX:1:{UID}"), thread_id: format!("{account}:<{UID}@thread>"), account_id: account.into(), sender_name: "Sender".into(),
            from_address: "sender@example.test".into(), to: vec![USER.into()], subject: "Made-up files".into(), preview: String::new(), received_at_ms: 1_700_000_000_000,
            read: false, archived: false, folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![],
            list_unsubscribe_one_click: false, reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: Some(UID.to_string()), body_text: Some("See the files.".into()), body_html: None, has_list_header: false, size_bytes: Some(4_000), tab_id: None,
    }
}

/// A real core on a temporary data folder, one account, one message with two file rows (no file kept yet), and the counting source.
struct Rig { _dir: tempfile::TempDir, old: tempfile::TempDir, core: RustCore, message_id: String, source: Arc<Counting> }

impl Rig {
    fn start(serve: Option<Vec<u8>>) -> Rig {
        std::env::set_var("WHOOSH_ATTACH_AUTO_FETCH", "off"); // only the fetches these tests ask for run
        std::env::set_var("WHOOSH_FILES_KEEP", "off"); // unit F3.1: nor does the background keep the files of the bodies it fetches
        let dir = tempfile::tempdir().unwrap();
        let old = tempfile::tempdir().unwrap();
        let core = RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the core opens");
        let account = core.store().add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
        core.store().insert_messages(vec![mail(&account)]).unwrap();
        let message_id = format!("{account}:INBOX:1:{UID}");
        let part = |name: &str| AttachmentIn { part: "2".into(), name: name.into(), mime_type: "text/plain".into(), size_bytes: 13, content_id: None, inline: false, encoding: "7bit".into() };
        core.store().put_attachment_rows(vec![(message_id.clone(), vec![part("made-up-a.txt"), part("made-up-b.txt")])], true).unwrap();
        let source = Arc::new(Counting { asked: AtomicUsize::new(0), serve });
        core.set_body_source(&account, source.clone());
        Rig { _dir: dir, old, core, message_id, source }
    }
    fn data_dir(&self) -> PathBuf { self.core.store().path().parent().unwrap().to_path_buf() }
    fn id(&self, ordinal: usize) -> String { store::attachment_row_id(&self.message_id, ordinal) }
    /// The row's `local_path` as stored.
    fn raw(&self, id: &str) -> Option<String> {
        let id = id.to_string();
        self.core.store().write(move |c| Ok(c.tx.query_row("SELECT local_path FROM attachment WHERE id = ?1", rusqlite::params![id], |r| r.get::<_, Option<String>>(0))?)).unwrap()
    }
    /// Writes a row's `local_path` as it is (the row as an earlier install left it).
    fn set_raw(&self, id: &str, path: &str) {
        let (id, p) = (id.to_string(), path.to_string());
        self.core.store().write(move |c| Ok(c.tx.execute("UPDATE attachment SET local_path = ?2 WHERE id = ?1", rusqlite::params![id, p])?)).unwrap();
    }
    fn listed(&self, id: &str) -> Option<String> { self.core.attachments(self.message_id.clone()).into_iter().find(|a| a.id == id).expect("the file is listed").local_path }
    fn asked(&self) -> usize { self.source.asked.load(Ordering::SeqCst) }
    /// A file kept by an earlier install: its row names `<old folder>/attachments/<key>/<file>`, the file itself sits at the same tail under
    /// the CURRENT data folder. Answers the current path.
    fn kept_before_reinstall(&self, id: &str, key: &str, file: &str, bytes: &[u8]) -> PathBuf {
        let tail = Path::new("attachments").join(key).join(file);
        let now = self.data_dir().join(&tail);
        std::fs::create_dir_all(now.parent().unwrap()).unwrap();
        std::fs::write(&now, bytes).unwrap();
        self.set_raw(id, self.old.path().join("gone-install").join(&tail).to_str().unwrap());
        now
    }
}

/// A2.4 (4) and A2.2: `attachment_bytes` reads the file kept under an earlier install's folder from the current folder and asks no server.
/// Red on the base: the old path cannot be read, the row is cleared and the source is asked (it fails: the call answers an error).
#[test]
fn attachment_bytes_reads_the_re_rooted_file_and_asks_no_server() {
    let r = Rig::start(None);
    let id = r.id(0);
    let now = r.kept_before_reinstall(&id, "0123456789abcdef", "000-made-up-a.txt", b"made-up bytes");
    let rt = tokio::runtime::Runtime::new().unwrap();
    let got = rt.block_on(r.core.background().attachment_bytes(&id));
    assert_eq!((got.as_deref().ok(), r.asked()), (Some(&b"made-up bytes"[..]), 0), "the file comes from this device, the server is not asked");
    assert_eq!(r.listed(&id), Some(now.to_string_lossy().into_owned()), "the row still names the file, under the current data folder");
}

/// A2.4 (2) through the engine. Ruling A2.5 replaced A2.1 (a): rows stay as they are written (absolute); every READ hands out the path
/// under the current data folder. A file fetched now is listed at its current absolute path; then the core is closed, its data folder
/// renamed (what an iPhone install does) and a core opened there: the list names the file under the new folder, `attachment_bytes`
/// reads it there and the server is not asked again. Red on the base after the move: the old path is listed.
#[test]
fn a_newly_kept_file_is_listed_at_its_current_path_and_again_after_the_folder_moved() {
    let r = Rig::start(Some(b"made-up bytes".to_vec()));
    let id = r.id(1);
    let rt = tokio::runtime::Runtime::new().unwrap();
    assert_eq!(rt.block_on(r.core.background().attachment_bytes(&id)).ok(), Some(b"made-up bytes".to_vec()), "the part is fetched once and answered");
    assert_eq!(r.asked(), 1);
    let now = PathBuf::from(r.listed(&id).expect("listed once kept"));
    assert!(now.is_absolute() && now.starts_with(r.data_dir()), "listed under the current data folder: {now:?}");
    assert_eq!(std::fs::read(&now).ok(), Some(b"made-up bytes".to_vec()), "the file sits there");
    let tail = now.strip_prefix(r.data_dir()).unwrap().to_path_buf();
    // the data folder moves: the core is closed, its folder renamed, a core opened at the new place (no source: a fetch would fail)
    let Rig { _dir, old, core, message_id, .. } = r;
    let old_dir = core.store().path().parent().unwrap().to_path_buf();
    drop(core);
    std::thread::sleep(Duration::from_millis(300));
    let new_dir = old.path().join("moved-install");
    std::fs::rename(&old_dir, &new_dir).unwrap();
    let core = RustCore::open_production(new_dir.to_str().unwrap(), true).expect("the core opens at the new place");
    let listed = core.attachments(message_id.clone()).into_iter().find(|a| a.id == id).expect("the file is listed").local_path;
    assert_eq!(listed, Some(new_dir.join(&tail).to_string_lossy().into_owned()), "after the move: the file under the new data folder");
    assert_eq!(rt.block_on(core.background().attachment_bytes(&id)).ok(), Some(b"made-up bytes".to_vec()), "read from the new folder, no server asked");
}

/// A2.2, attachment_download.rs: the file's transfer state reads "on this Mac" for a re-rooted file, and `DownloadAttachment` starts no fetch.
/// Red on the base: the state reads "not on this Mac" (the old path is not a file).
#[test]
fn download_attachment_sees_the_re_rooted_file_as_here() {
    let r = Rig::start(None);
    let id = r.id(0);
    r.kept_before_reinstall(&id, "0123456789abcdef", "000-made-up-a.txt", b"made-up bytes");
    assert_eq!(r.core.state(format!("attachment/{id}/transfer")).as_deref(), Some("{\"state\":\"on_this_mac\"}"), "the transfer state finds the file");
    r.core.run(Command::DownloadAttachment { attachment_id: id.clone() }).expect("the command answers");
    let t0 = Instant::now();
    while t0.elapsed() < Duration::from_millis(500) && r.asked() == 0 { std::thread::sleep(Duration::from_millis(20)); }
    assert_eq!(r.asked(), 0, "a file already on this device is never fetched again");
}

/// The start's sweep of orphan files (`sweep_orphan_files`, run at each core start) keeps the folder of a re-rooted row and of a relative row,
/// and still removes a folder no row names. Red on the base: the sweep compares the rows' old or relative folders with the current absolute
/// ones, finds no match, and deletes the kept files at the first start after a reinstall.
#[test]
fn the_start_sweep_keeps_re_rooted_and_relative_files() {
    let r = Rig::start(None);
    let rerooted = r.kept_before_reinstall(&r.id(0), "1111111111111111", "000-made-up-a.txt", b"one");
    let relative = r.data_dir().join("attachments").join("2222222222222222").join("001-made-up-b.txt");
    std::fs::create_dir_all(relative.parent().unwrap()).unwrap();
    std::fs::write(&relative, b"two").unwrap();
    r.set_raw(&r.id(1), "attachments/2222222222222222/001-made-up-b.txt");
    let orphan = r.data_dir().join("attachments").join("3333333333333333").join("000-made-up-c.txt");
    std::fs::create_dir_all(orphan.parent().unwrap()).unwrap();
    std::fs::write(&orphan, b"three").unwrap();
    let removed = engine::bodies::attachments::sweep_orphan_files(&r.core.store());
    assert_eq!((rerooted.is_file(), relative.is_file(), orphan.exists(), removed), (true, true, false, 1), "kept files stay, the orphan folder goes");
}
