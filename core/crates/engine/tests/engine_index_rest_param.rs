//! Unit IX1a (the lead's ruling of 29 Nov 12:17, form e): with the phone's rule (`set_rest_after_acts_only(true)`) the indexer takes its next
//! step at once while nobody acts, and rests after a step (three times the step, at most INDEX_REST_MAX_MS) only inside the quiet time after an
//! owner's act (`owner_acted`, the crawl's CRAWL_QUIET_MS in the app). The Mac keeps the rest after every step (the rule off, the default).
//! The embedder is a fake that takes a fixed time per mail and notes when each call ends.
//! Red before IX1a: `set_rest_after_acts_only` and `owner_acted` do not exist (this file does not build).
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::*;
use engine::bodies::indexer::Indexer;
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
/// A ceiling on the indexer's settling, never a budget.
const SETTLE: Duration = Duration::from_secs(60);
const MAILS: usize = 96;
const EMBED_MS: u64 = 40;

struct Slow { texts: AtomicUsize, ends: Mutex<Vec<Instant>> }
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
        self.ends.lock().unwrap().push(Instant::now());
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
    let id = format!("m-rest-{i}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: format!("Rest note {i}"), preview: String::new(), received_at_ms: 1_700_000_000_000 + i as i64, read: false, archived: false,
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

/// The longest time between two embedder calls from `from` on.
fn longest_gap(slow: &Slow, from: usize) -> Duration {
    let ends = slow.ends.lock().unwrap();
    ends[from..].windows(2).map(|w| w[1] - w[0]).max().unwrap_or_default()
}

/// Broken copy (red): in indexer.rs `run`, the rule's test (`rest_after_acts_only` and no recent act gives no rest) removed.
#[test]
fn with_the_phone_rule_a_step_follows_the_last_at_once_unless_the_owner_just_acted() {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages((0..MAILS).map(|i| mail(&account, i)).collect()).unwrap();
    let slow = Arc::new(Slow { texts: AtomicUsize::new(0), ends: Mutex::new(Vec::new()) });
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    ix.set_rest_after_acts_only(true);
    ix.set_embedder(Some(slow.clone()));
    assert!(ix.settle(SETTLE), "the indexer settled: {}", ix.settle_state());
    assert_eq!(slow.texts.load(Ordering::SeqCst), MAILS, "every mail embedded once");
    // three steps of 32 mails at EMBED_MS: with a rest, each boundary would hold min(3 x 1.28 s, 2 s) = 2 s
    let quiet = longest_gap(&slow, 0);
    assert!(quiet < Duration::from_millis(1_000), "no rest between steps while nobody acts: the longest gap was {quiet:?}");

    // the owner acts: the next steps rest as on the Mac
    ix.owner_acted(Duration::from_secs(60));
    let from = slow.ends.lock().unwrap().len();
    let more: Vec<NewMessage> = (MAILS..MAILS + 64).map(|i| mail(&account, i)).collect();
    let ids: Vec<String> = more.iter().map(|m| m.message.id.clone()).collect();
    store.insert_messages(more).unwrap();
    ix.enqueue(&ids);
    assert!(ix.settle(SETTLE), "the indexer settled again: {}", ix.settle_state());
    assert_eq!(slow.texts.load(Ordering::SeqCst), MAILS + 64, "the new mails embedded once");
    let acting = longest_gap(&slow, from);
    assert!(acting >= Duration::from_millis(1_500), "inside the quiet time after an act the step rests (about 2 s): the longest gap was {acting:?}");
}
