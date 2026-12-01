//! arrivals (17 Nov 2026): mail that reaches an IDLE indexer waits for its meaning step, so the shell's model is not called for each mail.
//! Measured on the owner's installed copy: the index complete, one "N chunks embedded in this pass" line per arriving mail, and a footprint
//! of 1.5 GB after 13 hours, because a mailbox that gets a mail more often than every EMBED_IDLE_UNLOAD_S never lets the model unload.
//! The rule (indexer.rs `batch_arrivals(min, wait_s)`): the step starts once `min` mails wait, or the oldest waited `wait_s`, or a meaning
//! search asks; the words of a waiting mail join the word index at once; a backfill and an indexer that is already working do not wait.
//! The indexer runs on its own over a store in a temporary folder (no core, no sync, no socket); the embedder is a fake that counts its calls.
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use engine::bodies::indexer::Indexer;
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
/// A ceiling on a wait, never a budget.
const WAIT: Duration = Duration::from_secs(30);
/// How long a case watches for a call that must NOT come.
const QUIET: Duration = Duration::from_millis(600);

struct Counting { calls: AtomicUsize }
impl Counting {
    fn new() -> Arc<Self> { Arc::new(Counting { calls: AtomicUsize::new(0) }) }
    fn calls(&self) -> usize { self.calls.load(Ordering::SeqCst) }
}
fn vector(text: &str) -> Vec<f32> {
    let dim = search_vector::constants::EMBED_DIM;
    let mut v = vec![0.001f32; dim];
    for w in text.split_whitespace() { v[w.bytes().fold(7usize, |h, b| h.wrapping_mul(31).wrapping_add(b as usize)) % dim] += 1.0; }
    v
}
impl Embedder for Counting {
    fn dimension(&self) -> u32 { search_vector::constants::EMBED_DIM as u32 }
    fn embed(&self, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> { self.calls.fetch_add(1, Ordering::SeqCst); Ok(texts.iter().map(|t| vector(t)).collect()) }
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

fn mail(account: &str, id: &str, body: &str) -> NewMessage {
    NewMessage {
        message: Message {
            id: id.into(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: "Arrival note".into(), preview: String::new(), received_at_ms: 1_700_000_000_000, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: None, body_text: Some(body.into()), body_html: None, has_list_header: false, size_bytes: None, tab_id: None,
    }
}

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while !ok() {
        assert!(t0.elapsed() < WAIT, "{what} did not happen in {WAIT:?}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// An indexer over an empty mailbox with the model handed over and nothing left to do: the state of the owner's copy once its index is complete.
fn idle(dir: &std::path::Path) -> (Arc<Store>, String, Indexer, Arc<Counting>) {
    let store = Arc::new(Store::open(&dir.join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    let ix = Indexer::start(store.clone(), dir.join("core.log"));
    let model = Counting::new();
    ix.set_embedder(Some(model.clone()));
    assert!(ix.settle(WAIT), "the indexer settled on the empty mailbox");
    assert_eq!(model.calls(), 0, "no mail, no call of the model");
    (store, account, ix, model)
}

fn arrive(store: &Store, ix: &Indexer, account: &str, id: &str, body: &str) {
    store.insert_messages(vec![mail(account, id, body)]).unwrap();
    ix.enqueue(&[id.to_string()]);
}

/// Broken copy (red): in indexer.rs `next_job`, `let due = w.backfill || w.running || ...` replaced by `let due = true;` (every mail at once:
/// the model is called for the first mail).
#[test]
fn mail_reaching_an_idle_indexer_waits_until_enough_mail_waits() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    ix.batch_arrivals(3, 3600);
    arrive(&store, &ix, &account, "m-1", "harbour invoice alpha");
    arrive(&store, &ix, &account, "m-2", "harbour invoice beta");
    std::thread::sleep(QUIET);
    assert_eq!(model.calls(), 0, "two mails wait: the model is not called");
    assert_eq!(ix.waiting_for_meaning(), 2, "both mails wait for their meaning step");
    arrive(&store, &ix, &account, "m-3", "harbour invoice gamma");
    wait_until("the step that the third mail starts", || model.calls() > 0);
    assert!(ix.settle(WAIT), "the indexer ran out of work");
    assert_eq!(ix.waiting_for_meaning(), 0, "nothing waits after the step");
    let hits = ix.search_meaning("harbour invoice", 3).unwrap();
    assert_eq!(hits.len(), 3, "the three mails are in the meaning index");
}

/// Broken copy (red): in indexer.rs `next_job`, the `Job::Words(fresh)` return removed (the waiting mail's words are indexed with its
/// meaning step only: a word search does not find it while it waits).
#[test]
fn the_words_of_a_waiting_mail_are_found_at_once() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    ix.batch_arrivals(100, 3600);
    arrive(&store, &ix, &account, "m-words", "quarterly lighthouse report");
    wait_until("the word index holding the waiting mail", || ix.search_words("lighthouse", 5).iter().any(|h| h.message_id == "m-words"));
    assert_eq!(model.calls(), 0, "the words were indexed without the model");
    assert_eq!(ix.waiting_for_meaning(), 1, "the mail still waits for its meaning step");
}

/// Broken copy (red): in indexer.rs `next_job`, `|| waited >= Duration::from_secs(wait_s)` removed (a lone mail waits for ever).
#[test]
fn the_oldest_waiting_mail_is_taken_after_the_wait() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    ix.batch_arrivals(100, 2);
    arrive(&store, &ix, &account, "m-lone", "single ferry ticket");
    std::thread::sleep(QUIET);
    assert_eq!(model.calls(), 0, "inside the wait the model is not called");
    wait_until("the step after the wait", || model.calls() > 0);
    assert!(ix.settle(WAIT), "the indexer ran out of work");
}

/// Broken copy (red): in indexer.rs `search_meaning`, the `self.ask_now();` line removed (a search does not take the waiting mail).
#[test]
fn a_meaning_search_takes_the_waiting_mail_now() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    ix.batch_arrivals(100, 3600);
    arrive(&store, &ix, &account, "m-asked", "customs form for the shipment");
    std::thread::sleep(QUIET);
    assert_eq!(model.calls(), 0, "before any search the mail waits");
    let _ = ix.search_meaning("customs form", 3).unwrap();       // this answer holds what the index had; it asks for the rest
    wait_until("the step the search asked for", || model.calls() > 0);
    assert!(ix.settle(WAIT), "the indexer ran out of work");
    let hits = ix.search_meaning("customs form", 3).unwrap();
    assert!(hits.iter().any(|h| h.chunk.message_id == "m-asked"), "the next search finds the mail by meaning");
}

/// The rule off (a new Indexer, and `batch_arrivals(0, 0)`): every mail is taken at once, as before 17 Nov 2026.
#[test]
fn with_the_rule_off_every_mail_is_taken_at_once() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    arrive(&store, &ix, &account, "m-now", "plain arrival");
    wait_until("the step for the one mail", || model.calls() > 0);
    assert!(ix.settle(WAIT), "the indexer ran out of work");
}

/// Broken copy (red): in indexer.rs `next_job`, `w.backfill || w.running ||` removed from `due` (a first crawl's mail waits like a trickle:
/// with 5 mails and a rule of 100 the model is never called).
#[test]
fn a_backfill_and_a_working_indexer_do_not_wait() {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages((1..=5).map(|n| mail(&account, &format!("m-old-{n}"), &format!("stored mail number {n}"))).collect()).unwrap();
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    let model = Counting::new();
    ix.batch_arrivals(100, 3600);
    ix.set_embedder(Some(model.clone()));                       // the hand-over walks every stored body once: a backfill
    assert!(ix.settle(WAIT), "the backfill ran to its end without waiting for 100 mails");
    assert!(model.calls() > 0, "the stored mails were embedded");
    assert_eq!(ix.search_meaning("stored mail number", 5).unwrap().len(), 5, "all five are in the meaning index");
}

/// The Sources pane: a folder whose only mails without a vector wait by the rule reads UP TO DATE; one with more missing keeps its figure.
/// Broken copy (red): in replies.rs `with_waiting_arrivals`, the `Syncing` arm removed (the tile of a busy mailbox says syncing for ever).
#[test]
fn a_folder_whose_only_missing_mails_wait_by_the_rule_is_up_to_date() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, _model) = idle(dir.path());
    assert_eq!(ix.waiting_by_rule(), 0, "the rule off: nothing waits by it");
    ix.batch_arrivals(100, 3600);
    arrive(&store, &ix, &account, "m-w1", "first waiting mail");
    arrive(&store, &ix, &account, "m-w2", "second waiting mail");
    wait_until("both mails waiting by the rule", || ix.waiting_by_rule() == 2);
    let p = |messages, indexed| FolderProgress { account_id: account.clone(), folder: "INBOX".into(), messages, bodies: messages, indexed };
    let syncing = ReplySyncProgress::Syncing { percent: 80 };
    assert_eq!(engine::replies::with_waiting_arrivals(&p(10, 8), syncing.clone(), ix.waiting_by_rule()), ReplySyncProgress::UpToDate, "2 missing, 2 wait by the rule");
    assert_eq!(engine::replies::with_waiting_arrivals(&p(10, 7), syncing.clone(), ix.waiting_by_rule()), syncing, "3 missing, 2 wait: still syncing");
    assert_eq!(engine::replies::with_waiting_arrivals(&p(10, 8), syncing.clone(), 0), syncing, "nothing waits by the rule: the figure stands");
    ix.batch_arrivals(0, 0);                                     // the rule off: the two mails are taken at once
    assert!(ix.settle(WAIT), "the indexer ran out of work");
    assert_eq!(ix.waiting_by_rule(), 0, "nothing waits after the step");
}

/// The search screen's path: it does not call `search_meaning`; it reads the vectors with `chunk_cosines` (search_cmd.rs). That read asks too.
/// Broken copy (red): in indexer.rs `chunk_cosines`, the `self.ask_now();` line removed (17 Nov 2026, the hidden real-engine copy: a search
/// left 14 of 14 stored bodies out of the meaning index).
#[test]
fn the_search_screens_read_of_the_vectors_takes_the_waiting_mail_too() {
    let dir = tempfile::tempdir().unwrap();
    let (store, account, ix, model) = idle(dir.path());
    ix.batch_arrivals(100, 3600);
    arrive(&store, &ix, &account, "m-screen", "warehouse stock count");
    std::thread::sleep(QUIET);
    assert_eq!(model.calls(), 0, "before any search the mail waits");
    let _ = ix.chunk_cosines(&vector("warehouse stock"), &[]).unwrap();
    wait_until("the step the search's read asked for", || model.calls() > 0);
    assert!(ix.settle(WAIT), "the indexer ran out of work");
    assert_eq!(ix.waiting_for_meaning(), 0, "nothing waits after the step");
}
