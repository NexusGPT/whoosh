//! Unit IX1a (the lead's order of 29 Nov 12:17; the owner's phone: the index gains nothing off screen, and a step that goes on after the
//! app leaves the screen sends GPU work iOS refuses): a hold stops the indexer at the NEXT mail, not at the end of its step of EMBED_BATCH
//! mails; the mails of the step not yet embedded wait for their turn and are embedded once, after the release. The indexer runs on its own
//! over a store in a temporary folder (no core, no sync, no socket); the embedder is a fake that takes a fixed time per mail and counts.
//! Red before IX1a: `set_held(true)` was read only between two steps, so the step in hand went on embedding (about 1.6 s here).
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use engine::bodies::indexer::Indexer;
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
/// A ceiling on the indexer's settling, never a budget.
const SETTLE: Duration = Duration::from_secs(60);
const MAILS: usize = 60;
const EMBED_MS: u64 = 50;
/// A ceiling on the wait for the count to stay still for the whole quiet time, never a budget.
const IN_HAND_MAX: Duration = Duration::from_secs(20);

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
    let id = format!("m-hold-{i}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: format!("Hold note {i}"), preview: String::new(), received_at_ms: 1_700_000_000_000 + i as i64, read: false, archived: false,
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

/// The count once it has not moved for `ms` (the whole quiet time), bounded by IN_HAND_MAX: no first read, the last count alone.
fn quiet_count(slow: &Slow, ms: u64) -> usize {
    let t0 = Instant::now();
    let (mut last, mut since) = (slow.texts.load(Ordering::SeqCst), Instant::now());
    while since.elapsed() < Duration::from_millis(ms) {
        assert!(t0.elapsed() < IN_HAND_MAX, "the count never stayed still for {ms} ms within {IN_HAND_MAX:?} (last {last})");
        std::thread::sleep(Duration::from_millis(5));
        let now = slow.texts.load(Ordering::SeqCst);
        if now != last { (last, since) = (now, Instant::now()); }
    }
    last
}

/// Broken copy (red): in indexer.rs `step`, the hold's check before each mail (`if self.stopped() || self.holding()`) back to `if self.stopped()`.
#[test]
fn a_hold_stops_the_step_at_the_next_mail_and_its_other_mails_are_embedded_once_after_the_release() {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages((0..MAILS).map(|i| mail(&account, i)).collect()).unwrap();
    let slow = Arc::new(Slow { texts: AtomicUsize::new(0) });
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    ix.set_embedder(Some(slow.clone()));
    wait_until("the first mails embedded", || slow.texts.load(Ordering::SeqCst) >= 3);
    ix.set_held(true);
    let at_hold = slow.texts.load(Ordering::SeqCst);
    let held_at = quiet_count(&slow, 800);   // the last count, once still for 800 ms: the mail in hand ends however late
    assert!(held_at <= at_hold + 1, "no mail is embedded while the indexer is held but the mail in hand (held at {at_hold}, still at {held_at}; a step of 32 mails at {EMBED_MS} ms goes on for 1.6 s when the hold waits for its end)");
    assert!(held_at < MAILS, "the hold came before the work's end ({held_at} of {MAILS})");
    ix.set_held(false);
    assert!(ix.settle(SETTLE), "the indexer settled after the release: {}", ix.settle_state());
    assert_eq!(slow.texts.load(Ordering::SeqCst), MAILS, "each mail embedded once, the step's other mails included");
    let left = store.background_reads().unwrap().bodies_to_index_after(0, 1_000).unwrap();
    assert!(left.is_empty(), "every stored body is in the meaning index ({} left)", left.len());
}
