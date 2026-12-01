//! UNIT IX1 (the lead's order of 30 Nov 2026; the owner): the indexer says its state and its pace in ONE line of numbers
//! and code names (`Indexer::pace_line`, served at the state path `index/pace`): state, queued, steps, mails, errors, step_ms, step_mails, rest_ms,
//! commit_s, backfill. Never a mail id, a subject, an address or an error's text. The indexer runs on its own over a store in a temporary
//! folder (no sync, no socket); the embedder is a fake. Red on the tests' commit: the line is a stub that says nothing.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;

use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::bodies::crawl::BackgroundPause;
use engine::bodies::indexer::Indexer;
use engine::{RustCore, TestTransport};
use secrets::{MemoryKeychain, Namespace};
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
const SETTLE: Duration = Duration::from_secs(60);
const EMBED_MS: u64 = 20;
const FIELDS: [&str; 10] = ["state", "queued", "steps", "mails", "errors", "step_ms", "step_mails", "rest_ms", "commit_s", "backfill"];
const STATES: [&str; 10] = ["running", "waiting", "held-heat", "held-battery", "held-low-power", "held", "held-app", "held-answer", "no-model", "idle"];

/// A fake model: a fixed time per call, counts its texts; `fail` makes every call refuse.
struct Fake { texts: AtomicUsize, fail: AtomicBool }
fn vector(text: &str) -> Vec<f32> {
    let dim = search_vector::constants::EMBED_DIM;
    let mut v = vec![0.001f32; dim];
    for w in text.split_whitespace() { v[w.bytes().fold(7usize, |h, b| h.wrapping_mul(31).wrapping_add(b as usize)) % dim] += 1.0; }
    v
}
impl Embedder for Fake {
    fn dimension(&self) -> u32 { search_vector::constants::EMBED_DIM as u32 }
    fn embed(&self, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> {
        std::thread::sleep(Duration::from_millis(EMBED_MS));
        if self.fail.load(Ordering::SeqCst) { return Err(CoreError::Unexpected { reason_words: "secret-error-words subject@example.test".into() }); }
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
    let id = format!("m-pace-{i}");
    NewMessage {
        message: Message {
            id: id.clone(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: format!("Pace note {i}"), preview: String::new(), received_at_ms: 1_700_000_000_000 + i as i64, read: false, archived: false,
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

/// The line's fields, in order, each `name=value`; panics with the line when the shape is wrong.
fn fields(line: &str) -> HashMap<String, String> {
    let parts: Vec<&str> = line.split(' ').collect();
    assert_eq!(parts.len(), FIELDS.len(), "ten fields in the line: {line:?}");
    let mut out = HashMap::new();
    for (p, want) in parts.iter().zip(FIELDS) {
        let (k, v) = p.split_once('=').unwrap_or_else(|| panic!("{p:?} is not name=value in {line:?}"));
        assert_eq!(k, want, "the fields in their order: {line:?}");
        out.insert(k.to_string(), v.to_string());
    }
    assert!(STATES.contains(&out["state"].as_str()), "a known state: {line:?}");
    for k in &FIELDS[1..] {
        if *k == "commit_s" { assert!(out[*k].parse::<i64>().is_ok(), "{k} a number: {line:?}"); } else { assert!(out[*k].parse::<u64>().is_ok(), "{k} a number: {line:?}"); }
    }
    assert!(matches!(out["backfill"].as_str(), "0" | "1"), "backfill 0 or 1: {line:?}");
    out
}
fn n(f: &HashMap<String, String>, k: &str) -> i64 { f[k].parse().unwrap() }

fn indexer(mails: usize) -> (tempfile::TempDir, Arc<Store>, Indexer, String) {
    let dir = tempfile::tempdir().unwrap();
    let store = Arc::new(Store::open(&dir.path().join("whoosh.sqlite")).expect("the store opens"));
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    if mails > 0 { store.insert_messages((0..mails).map(|i| mail(&account, i)).collect()).unwrap(); }
    let ix = Indexer::start(store.clone(), dir.path().join("core.log"));
    (dir, store, ix, account)
}

/// Broken copy (red): `pace_line` drops a field, or writes them in another order.
#[test]
fn the_line_holds_its_ten_fields_in_order_and_says_no_model_before_a_model() {
    let (_d, _s, ix, _a) = indexer(0);
    let f = fields(&ix.pace_line(None));
    assert_eq!(f["state"], "no-model");
    assert_eq!((n(&f, "steps"), n(&f, "mails"), n(&f, "errors"), n(&f, "commit_s")), (0, 0, 0, -1), "nothing done yet, never committed");
}

/// Broken copy (red): `mails` counts chunks or files, or a step's mails are not kept.
#[test]
fn a_run_counts_its_steps_its_mails_its_last_step_its_rest_and_its_commit() {
    let (_d, _s, ix, _a) = indexer(10);
    let fake = Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(false) });
    ix.set_embedder(Some(fake.clone()));
    assert!(ix.settle(SETTLE), "the indexer settled: {}", ix.settle_state());
    std::thread::sleep(Duration::from_millis(50));
    let line = ix.pace_line(None);
    let f = fields(&line);
    assert_eq!(f["state"], "idle", "{line}");
    assert_eq!((n(&f, "queued"), n(&f, "backfill")), (0, 0), "{line}");
    assert!(n(&f, "steps") >= 1, "a step was taken: {line}");
    assert_eq!(n(&f, "mails"), 10, "each mail with its vectors once: {line}");
    assert!(fake.texts.load(Ordering::SeqCst) >= 10, "the model made the vectors the line counts: {line}");
    assert_eq!(n(&f, "errors"), 0, "{line}");
    assert!(n(&f, "step_mails") >= 1 && n(&f, "step_ms") >= EMBED_MS as i64, "the last step's mails and time: {line}");
    assert!(n(&f, "rest_ms") > 0, "the Mac's rule rests after a step: {line}");
    assert!((0..=5).contains(&n(&f, "commit_s")), "the commit at the work's end, seconds ago: {line}");
}

/// Broken copy (red): an embed failure is not counted, or its words reach the line.
#[test]
fn a_failure_is_a_count_and_its_words_never_reach_the_line() {
    let (_d, _s, ix, _a) = indexer(3);
    let fake = Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(true) });
    ix.set_embedder(Some(fake));
    assert!(ix.settle(SETTLE), "the indexer settled: {}", ix.settle_state());
    let line = ix.pace_line(None);
    let f = fields(&line);
    assert!(n(&f, "errors") >= 3, "each refused mail counted: {line}");
    assert_eq!(n(&f, "mails"), 0, "{line}");
    assert!(line.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || " =_-".contains(c)), "numbers and code names only: {line}");
    assert!(!line.contains("secret") && !line.contains('@') && !line.contains("m-pace"), "no error's words, no address, no id: {line}");
}

/// Broken copy (red): every hold reads "held-heat", or a hold reads "running".
#[test]
fn each_hold_has_its_own_name() {
    let (_d, _s, ix, _a) = indexer(0);
    ix.set_embedder(Some(Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(false) })));
    assert!(ix.settle(SETTLE));
    ix.set_held(true);
    assert_eq!(fields(&ix.pace_line(Some(BackgroundPause::Heat)))["state"], "held-heat");
    assert_eq!(fields(&ix.pace_line(Some(BackgroundPause::Battery)))["state"], "held-battery");
    assert_eq!(fields(&ix.pace_line(Some(BackgroundPause::LowPower)))["state"], "held-low-power");
    assert_eq!(fields(&ix.pace_line(None))["state"], "held", "a hold of a test or the shell (`hold_index`) has no condition behind it");
    ix.set_held(false);
    ix.hold_for_app(true);
    assert_eq!(fields(&ix.pace_line(None))["state"], "held-app");
    ix.hold_for_app(false);
    assert_eq!(fields(&ix.pace_line(None))["state"], "idle");
}

/// Broken copy (red): mail waiting for the arrival rule reads "idle" or "running".
#[test]
fn mail_that_waits_for_the_arrival_rule_reads_waiting_with_its_count() {
    let (_d, store, ix, account) = indexer(0);
    ix.set_embedder(Some(Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(false) })));
    assert!(ix.settle(SETTLE));
    ix.batch_arrivals(32, 1800);
    store.insert_messages(vec![mail(&account, 1)]).unwrap();
    ix.enqueue(&["m-pace-1".to_string()]);
    wait_until("the line reads waiting", || fields(&ix.pace_line(None))["state"] == "waiting");
    std::thread::sleep(Duration::from_millis(300));   // the word step of the arrival (at once) has ended; the meaning step waits 1800 s
    let f = fields(&ix.pace_line(None));
    assert_eq!((f["state"].as_str(), n(&f, "queued")), ("waiting", 1));
}

/// Broken copy (red): the state path is not routed, or answers the line unquoted (not a JSON string).
#[test]
fn the_state_path_answers_the_line_as_a_json_string() {
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let core = RustCore::with_parts(store, Arc::new(MemoryKeychain::new(Namespace::rig())), Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default())), TestTransport::PlainLoopback);
    let raw = core.state("index/pace".into()).expect("the path answers");
    let line: String = serde_json::from_str(&raw).unwrap_or_else(|e| panic!("a JSON string: {raw:?} ({e})"));
    fields(&line);
}

// UNIT IX1b (the lead's order after his runs on 233438caa): the waiting state while a word job is in hand, and the two retries of a mail
// whose vector failed (once in the same run; once more at the app's return). Red on 4f85173bd, each by its assertion.

/// A model that refuses its first `fail_left` calls, then answers.
struct Flaky { fail_left: AtomicUsize }
impl Embedder for Flaky {
    fn dimension(&self) -> u32 { search_vector::constants::EMBED_DIM as u32 }
    fn embed(&self, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> {
        if self.fail_left.fetch_update(Ordering::SeqCst, Ordering::SeqCst, |n| n.checked_sub(1)).is_ok() {
            return Err(CoreError::Unexpected { reason_words: "refused".into() });
        }
        Ok(texts.iter().map(|t| vector(t)).collect())
    }
    fn embed_query(&self, text: String) -> Result<Vec<f32>, CoreError> { Ok(vector(&text)) }
    fn embed_titled(&self, _title: Option<String>, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> { self.embed(texts) }
    fn embed_media(&self, _kind: MediaKind, path: String) -> Result<Vec<f32>, CoreError> { Ok(vector(&path)) }
}

/// Broken copy (red): `pace_line` asks `busy` before the arrival rule (a word job in hand reads running).
#[test]
fn a_word_job_of_mail_waiting_by_the_rule_reads_waiting() {
    let (_d, store, ix, account) = indexer(0);
    ix.set_embedder(Some(Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(false) })));
    assert!(ix.settle(SETTLE));
    ix.batch_arrivals(32, 1800);
    ix.pause_after_take(Some(Duration::from_millis(1500)));   // the word job stays in hand while the line is read
    store.insert_messages(vec![mail(&account, 1)]).unwrap();
    ix.enqueue(&["m-pace-1".to_string()]);
    wait_until("the word job is in hand", || ix.settle_state().contains("thread in a job"));
    let line = ix.pace_line(None);
    ix.pause_after_take(None);
    let f = fields(&line);
    assert_eq!((f["state"].as_str(), n(&f, "queued")), ("waiting", 1), "{line}");
}

/// Broken copy (red): `run` does not queue the rows of `failed_now` again (the mail stays without its vector this run).
#[test]
fn a_mail_whose_vector_failed_is_tried_again_once_in_the_same_run() {
    let (_d, _s, ix, _a) = indexer(3);
    ix.set_embedder(Some(Arc::new(Flaky { fail_left: AtomicUsize::new(3) })));
    assert!(ix.settle(SETTLE), "the indexer settled: {}", ix.settle_state());
    let line = ix.pace_line(None);
    let f = fields(&line);
    assert_eq!((n(&f, "mails"), n(&f, "errors"), n(&f, "queued")), (3, 3, 0), "each mail failed once, then got its vector: {line}");
}

/// Broken copy (red): a retried row that fails again is queued again (a loop), or never retried (errors 3).
#[test]
fn a_mail_that_fails_its_retry_waits_and_the_run_ends() {
    let (_d, _s, ix, _a) = indexer(3);
    ix.set_embedder(Some(Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(true) })));
    assert!(ix.settle(SETTLE), "the run ends: {}", ix.settle_state());
    std::thread::sleep(Duration::from_millis(300));
    let line = ix.pace_line(None);
    let f = fields(&line);
    assert_eq!((n(&f, "mails"), n(&f, "errors"), n(&f, "queued")), (0, 6, 0), "two tries per mail, then nothing queued: {line}");
}

/// Broken copy (red): `hold_for_app(false)` does not queue `failed_left` again, or queues it at every call.
#[test]
fn at_the_app_s_return_the_mails_that_failed_are_queued_again_once() {
    let (_d, _s, ix, _a) = indexer(2);
    let fake = Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(true) });
    ix.set_embedder(Some(fake.clone()));
    assert!(ix.settle(SETTLE), "the off-screen run ends: {}", ix.settle_state());
    ix.hold_for_app(true);                       // the app left the screen
    fake.fail.store(false, Ordering::SeqCst);    // on screen again, the GPU answers
    ix.hold_for_app(false);                      // the app's return (PhoneIndexWatch.back)
    assert!(ix.settle(SETTLE), "the return's run ends: {}", ix.settle_state());
    let f = fields(&ix.pace_line(None));
    assert_eq!(n(&f, "mails"), 2, "both mails got their vector after the return");
    let texts = fake.texts.load(Ordering::SeqCst);
    ix.hold_for_app(false);                      // a second release: nothing is left to queue
    assert!(ix.settle(SETTLE));
    std::thread::sleep(Duration::from_millis(300));
    let line = ix.pace_line(None);
    let f = fields(&line);
    assert_eq!((n(&f, "queued"), fake.texts.load(Ordering::SeqCst)), (0, texts), "queued once, not at every release: {line}");
}

/// join-ak (lane/answer-hold beside lane/index-pace-ix1): an answer's hold (LM1 S3b, `hold_for_answer`) reads held-answer, after the app's hold.
/// Broken copy (red): the `answer_holds` arm out of `pace_line` (the line then reads idle under an answer's hold).
#[test]
fn an_answer_s_hold_reads_held_answer_after_the_app_s_hold() {
    let (_d, _s, ix, _a) = indexer(0);
    ix.set_embedder(Some(Arc::new(Fake { texts: AtomicUsize::new(0), fail: AtomicBool::new(false) })));
    assert!(ix.settle(SETTLE));
    ix.hold_for_answer(true);
    assert_eq!(fields(&ix.pace_line(None))["state"], "held-answer");
    ix.hold_for_app(true);
    assert_eq!(fields(&ix.pace_line(None))["state"], "held-app", "the app's hold is named first");
    ix.hold_for_app(false);
    ix.hold_for_answer(false);
    assert_eq!(fields(&ix.pace_line(None))["state"], "idle");
}
