//! Unit IX1a (the lead's order of 29 Nov 12:17): `Indexer::commit_now`, the clean stop at the app's move to the background. It holds the
//! indexer for the app, waits for the mail in hand to end, writes the meaning index to disk and marks every chunk whose vector it holds, so a
//! process the system suspends or ends redoes nothing; the hold stands until the app releases it, then the rest is embedded once.
//! Red before IX1a: `commit_now` and `hold_for_app` do not exist (this file does not build).
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use engine::bodies::indexer::Indexer;
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
/// A ceiling on the indexer's settling, never a budget.
const SETTLE: Duration = Duration::from_secs(60);
const MAILS: usize = 100;
const EMBED_MS: u64 = 20;

struct Slow { texts: AtomicUsize }
fn vector(text: &str) -> Vec<f32> {
    let dim = search_vector::constants::EMBED_DIM;
    let mut v = vec![0.001f32; dim];
    for w in text.split_whitespace() { v[w.bytes().fold(7usize, |h, b| h.wrapping_mul(31).wrapping_add(b as usize)) % dim] += 1.0; }
    v
}
impl Embedder for Slow {
    fn dimension(&self) -> u32 { search_vector::constants::EMBED_DIM as u32 }
    fn embed(&self, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> {
        std::thread::sleep(Duration::from_millis(EMBED_MS));
        self.texts.fetch_add(texts.len(), Ordering::SeqCst);
        Ok(texts.iter().map(|t| vector(t)).collect())
    }
    fn embed_query(&self, text: String) -> Result<Vec<f32>, CoreError> { Ok(vector(&text)) }
    fn embed_titled(&self, _title: Option<String>, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> { self.embed(texts) }
    fn embed_media(&self, _kind: MediaKind, path: String) -> Result<Vec<f32>, CoreError> { Ok(vector(&path)) }
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

fn mail(account: &str, i: usize) -> NewMessage {
    let id = format!("m-commit-{i}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: format!("Commit note {i}"), preview: String::new(), received_at_ms: 1_700_000_000_000 + i as i64, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: None, body_text: Some(format!("alpha beta gamma number {i}")), body_html: None, has_list_header: false, size_bytes: None, tab_id: None,
    }
}

fn wait_until(what: &str, f: impl Fn() -> bool) {
    let t0 = Instant::now();
    while !f() { assert!(t0.elapsed() < SETTLE, "{what} within {SETTLE:?}"); std::thread::sleep(Duration::from_millis(5)); }
}

/// Broken copy (red): in indexer.rs `commit_now`, the `commit_and_mark` call removed (the vectors stay in memory, unmarked).
#[test]
fn commit_now_holds_the_index_and_marks_every_vector_it_made_then_the_release_embeds_the_rest_once() {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages((0..MAILS).map(|i| mail(&account, i)).collect()).unwrap();
    let slow = Arc::new(Slow { texts: AtomicUsize::new(0) });
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    ix.set_embedder(Some(slow.clone()));
    wait_until("the first mails embedded", || slow.texts.load(Ordering::SeqCst) >= 10);
    assert!(ix.commit_now(Duration::from_secs(10)), "the mail in hand ended and the index was written: {}", ix.settle_state());
    let made = slow.texts.load(Ordering::SeqCst);
    let marked = store.background_reads().unwrap().embedded_chunks_after(0, 10_000).unwrap().len();
    assert_eq!(marked, made, "every vector made before the stop is on disk and its chunk marked (one chunk per mail here)");
    assert!(made < MAILS, "the stop came before the work's end ({made} of {MAILS})");
    std::thread::sleep(Duration::from_millis(300));
    assert_eq!(slow.texts.load(Ordering::SeqCst), made, "the index stays held after commit_now: no new mail is embedded");
    ix.hold_for_app(false);
    assert!(ix.settle(SETTLE), "the indexer settled after the release: {}", ix.settle_state());
    assert_eq!(slow.texts.load(Ordering::SeqCst), MAILS, "each mail embedded once: nothing done before the stop is done again");
    let left = store.background_reads().unwrap().bodies_to_index_after(0, 1_000).unwrap();
    assert!(left.is_empty(), "every stored body is in the meaning index ({} left)", left.len());
}
