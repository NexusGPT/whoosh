//! UNIT LM1 S3b (the lead's ruling of 29 Nov 22:1x): the index held for the time of an answer of the phone's DOWNLOADED language model, so the
//! search model does not load beside it. The phone's shell takes the hold (`hold_index_for_answer`, at PhoneMlxBackend's answer's start and end);
//! the engine counts it beside the app's hold (`hold_for_app`) and the crawl's conditions, reads it where every hold is read (`holding`), says
//! "held" for it in `background/pause` (the existing note), and never pauses the crawl for it (mail download goes on).
//! The indexer runs on its own over a store in a temporary folder (no sync, no socket); the embedder is a fake that takes a fixed time per mail
//! and counts. Red on the tests' commit: the hold is a stub that holds nothing.
use std::collections::HashMap;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::*;
use engine::bodies::indexer::Indexer;
use engine::bodies::Bodies;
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
    let id = format!("m-answer-{i}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: format!("Answer note {i}"), preview: String::new(), received_at_ms: 1_700_000_000_000 + i as i64, read: false, archived: false,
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

/// A store of MAILS bodies and an indexer embedding them with the slow fake; returns once the first mails are embedded.
fn running() -> (tempfile::TempDir, Arc<Store>, Indexer, Arc<Slow>) {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages((0..MAILS).map(|i| mail(&account, i)).collect()).unwrap();
    let slow = Arc::new(Slow { texts: AtomicUsize::new(0) });
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    ix.set_embedder(Some(slow.clone()));
    wait_until("the first mails embedded", || slow.texts.load(Ordering::SeqCst) >= 3);
    (dir, store, ix, slow)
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

/// True when the count, once still for `ms`, is at most `held_at + 1` (the mail in hand, however late it ends). A hold that is ignored
/// embeds on and stops far above it (at its step's end, in the rest after it). Returns (held, held_at, the last count).
fn still(slow: &Slow, held_at: usize, ms: u64) -> (bool, usize, usize) {
    let last = quiet_count(slow, ms);
    (last <= held_at + 1, held_at, last)
}

fn all_embedded_once(store: &Store, ix: &Indexer, slow: &Slow) {
    assert!(ix.settle(SETTLE), "the indexer settled after the releases: {}", ix.settle_state());
    assert_eq!(slow.texts.load(Ordering::SeqCst), MAILS, "each mail embedded once");
    let left = store.background_reads().unwrap().bodies_to_index_after(0, 1_000).unwrap();
    assert!(left.is_empty(), "every stored body is in the meaning index ({} left)", left.len());
}

/// Broken copy (red): in indexer.rs `holding`, the answer's count left out (`held || app_held`).
#[test]
fn a_step_in_flight_stops_at_its_next_mail_under_an_answers_hold_and_its_other_mails_wait() {
    let (_d, store, ix, slow) = running();
    ix.hold_for_answer(true);
    let held_at = slow.texts.load(Ordering::SeqCst);
    let (quiet, at, later) = still(&slow, held_at, 800);
    assert!(quiet, "no mail is embedded while an answer holds the index (held at {at}, still at {later}; at most one more, the mail in hand)");
    assert!(at < MAILS, "the hold came before the work's end ({at} of {MAILS})");
    ix.hold_for_answer(false);
    all_embedded_once(&store, &ix, &slow);
}

/// Broken copy (red): `hold_for_answer` stores a bool in `app_held` (the app's one flag) in place of its own count.
#[test]
fn the_apps_hold_and_an_answers_hold_overlap_and_neither_release_lifts_the_other() {
    let (_d, store, ix, slow) = running();
    ix.hold_for_app(true);
    let held_at = slow.texts.load(Ordering::SeqCst);
    ix.hold_for_answer(true);
    ix.hold_for_app(false);   // the app came back to the screen during the answer
    let (quiet, at, later) = still(&slow, held_at, 800);
    assert!(quiet, "the app's release did not lift the answer's hold (held at {at}, still at {later}; at most one more, the mail in hand)");
    ix.hold_for_app(true);    // the app left the screen again, then the answer ended
    ix.hold_for_answer(false);
    let (quiet, at, later) = still(&slow, later, 800);
    assert!(quiet, "the answer's release did not lift the app's hold (held at {at}, still at {later}; at most one more, the mail in hand)");
    ix.hold_for_app(false);
    all_embedded_once(&store, &ix, &slow);
}

/// Broken copy (red): `hold_for_answer` sets a bool (true or false) in place of a count.
#[test]
fn two_answers_holds_the_first_release_does_not_lift_the_second() {
    let (_d, store, ix, slow) = running();
    ix.hold_for_answer(true);
    let held_at = slow.texts.load(Ordering::SeqCst);
    ix.hold_for_answer(true);
    ix.hold_for_answer(false);
    let (quiet, at, later) = still(&slow, held_at, 800);
    assert!(quiet, "one answer still holds the index (held at {at}, still at {later}; at most one more, the mail in hand)");
    ix.hold_for_answer(false);
    all_embedded_once(&store, &ix, &slow);
}

fn bodies() -> (tempfile::TempDir, tokio::runtime::Runtime, Arc<Bodies>) {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let rt = tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
    let sinks: engine::sync::Sinks = Arc::new(Mutex::new((0, HashMap::new())));
    let b = Arc::new(Bodies::new(store, sinks, rt.handle().clone()));
    (dir, rt, b)
}

/// Broken copy (red): `pause_state` reads only `paused()` (the answer's hold not said).
#[test]
fn background_pause_says_held_during_an_answers_hold_and_nothing_after() {
    let (_d, _rt, b) = bodies();
    assert_eq!(b.pause_state(), "null", "nothing holds at first");
    b.hold_for_answer(true);
    assert_eq!(b.pause_state(), "\"held\"", "the existing word for a hold, said for an answer's");
    b.hold_for_answer(false);
    assert_eq!(b.pause_state(), "null", "nothing after the answer");
}

/// Broken copy (red): `paused()` returns Held while an answer holds the index (the crawl's mail download would stop for the answer).
#[test]
fn the_crawl_is_not_paused_by_an_answers_hold() {
    let (_d, _rt, b) = bodies();
    b.hold_for_answer(true);
    assert!(b.paused().is_none(), "the crawl goes on during an answer: paused() is {:?}", b.paused());
    b.hold_for_answer(false);
}

/// Broken copy (red): `pause_state` says "held" for an answer only when `paused()` is None (an owner typing during the answer, the quiet time,
/// would make the note say "working" while the index waits).
#[test]
fn background_pause_says_held_for_an_answer_while_the_owner_acts() {
    let (_d, _rt, b) = bodies();
    b.note_owner_activity();
    assert_eq!(b.pause_state(), "\"owner_active\"", "the owner's quiet time alone keeps its word");
    b.hold_for_answer(true);
    assert_eq!(b.pause_state(), "\"held\"", "an answer's hold is said over the quiet time");
    b.hold_for_answer(false);
    assert_eq!(b.pause_state(), "\"owner_active\"", "the quiet time's word again after the answer");
}
