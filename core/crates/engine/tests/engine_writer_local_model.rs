//! UNIT LM1 S2 (the lead's order of 29 Nov 2026): the model the shell hands the engine (`on_device_writer::set_writer_local_model`, the
//! contract's `LocalModel`) writes the reply drafts the owner asks for when the Writer has no connected provider, and nothing else.
//!   E1 a draft on demand answers through the handed model when no provider is connected (the system text joined, the answer's ceiling)
//!   E2 without a handed model the refusal is unchanged (code `ai_no_model`, in words)
//!   E3 a connected provider wins over the handed model (the scripted transport answers; the handed model is never asked)
//!   E4 a Writer set to "local" answers through the handed model
//!   E5 every call handed over fits the on-device window: ceil(chars / 2.5) + the answer's ceiling <= 4096, even for a 60,000 character body
//!   E6 the background jobs never ask the handed model (the thread summary, the voice analysis)
//!   E9 the change of a draft answers through the handed model
//! The slot is one per process (the shell hands one model), so the cases take a lock and hand None back when they end.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;

use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::on_device_writer::set_writer_local_model;
use engine::replies_work::settle;
use engine::{RustCore, TestTransport};
use secrets::{MemoryKeychain, Namespace};
use store::{NewMessage, Store};

const USER: &str = "owner@example.test";
const ANSWER: &str = "Thank you, here is my answer.";
/// The writer's system text (replies_work/usecases/write_draft.rs WRITER_SYSTEM), its first words.
const WRITER_SYSTEM_START: &str = "You write the email reply the owner will read";
const WINDOW_TOKENS: u64 = contracts::constants::ON_DEVICE_CONTEXT_TOKENS;
const CHARS_PER_TOKEN: f64 = contracts::constants::ON_DEVICE_CHARS_PER_TOKEN_FLOOR;

static SERIAL: Mutex<()> = Mutex::new(());

/// The shell's model: records each prompt and answer ceiling, answers a fixed text (a change request gets its own).
#[derive(Default)]
struct FakeLocal { calls: Mutex<Vec<(String, u32)>> }
impl LocalModel for FakeLocal {
    fn generate(&self, prompt: String, max_tokens: u32) -> Result<String, CoreError> {
        let rewrite = prompt.contains("Rewrite the draft with this change");
        self.calls.lock().unwrap().push((prompt, max_tokens));
        Ok(if rewrite { "Rewritten on this device.".into() } else { ANSWER.into() })
    }
}
impl FakeLocal {
    fn calls(&self) -> Vec<(String, u32)> { self.calls.lock().unwrap().clone() }
}

/// The handed model for the case's life: the lock held, None handed back at the end.
struct Handed { _g: MutexGuard<'static, ()> }
impl Handed {
    fn with(model: Option<Arc<FakeLocal>>) -> Handed {
        let g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
        set_writer_local_model(model.map(|m| m as Arc<dyn LocalModel>));
        Handed { _g: g }
    }
}
impl Drop for Handed { fn drop(&mut self) { set_writer_local_model(None); } }

fn detector() -> Box<dyn engine::Detect> { Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default())) }
fn kc() -> Arc<MemoryKeychain> { Arc::new(MemoryKeychain::new(Namespace::rig())) }
fn now() -> i64 { std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis() as i64 }
fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}
fn mail(account: &str, body: &str) -> NewMessage {
    NewMessage {
        message: Message {
            id: "m1".into(), thread_id: "t1".into(), account_id: account.into(), sender_name: String::new(), from_address: "claire@client.test".into(),
            to: vec![USER.into()], subject: "Contract".into(), preview: body.chars().take(200).collect(), received_at_ms: now() - 60_000, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: Some("m1".into()), body_text: Some(body.into()), body_html: None, has_list_header: false, size_bytes: Some(100), tab_id: None,
    }
}
/// A core over a fresh store, one account (nothing syncs), one thread from Claire; the Writer is the built-in one (no key: no provider connected).
fn core_with(body: &str) -> (RustCore, tempfile::TempDir) {
    let (store, dir) = store_with(body);
    (RustCore::with_parts(store, kc(), detector(), TestTransport::PlainLoopback), dir)
}
fn store_with(body: &str) -> (Store, tempfile::TempDir) {
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let account = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages(vec![mail(&account, body)]).unwrap();
    (store, dir)
}
fn claire() -> &'static str { "Hello, what is the contract price? Claire" }
fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < Duration::from_secs(20) {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(25));
    }
    panic!("never reached within 20 s: {what}");
}
fn draft_text(core: &RustCore, id: &str) -> Option<String> { core.store().reply_draft(&id.to_string()).unwrap().map(|d| d.text) }
fn refusal(core: &RustCore, c: Command) -> (String, String) {
    match core.run(c).expect_err("a refusal") {
        CoreError::Action { failure } => (failure.code.unwrap_or_default(), failure.reason_words),
        other => (format!("{other:?}"), String::new()),
    }
}
fn ask_draft(core: &RustCore) -> Result<String, CoreError> {
    core.run(Command::DraftReplyOnDemand { thread_id: "t1".into(), instruction: None }).map(|o| o.created_id.expect("the draft's id"))
}

#[test]
fn e1_a_draft_on_demand_answers_through_the_handed_model_when_no_provider_is_connected() {
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let (core, _d) = core_with(claire());
    let id = ask_draft(&core).unwrap_or_else(|e| panic!("refused although a model is handed: {e}"));
    wait_until("the draft is written", || draft_text(&core, &id).is_some());
    assert_eq!(draft_text(&core, &id).as_deref(), Some(ANSWER));
    let calls = fake.calls();
    let writer = calls.iter().find(|(p, _)| p.starts_with(WRITER_SYSTEM_START)).unwrap_or_else(|| panic!("no call carried the writer's system text first: {calls:?}"));
    assert!(writer.0.contains("what is the contract price?"), "the mail reached the handed model");
    assert_eq!(writer.1, 1_000, "the draft's answer ceiling (REPLY_DRAFT_OUTPUT_TOKENS)");
}

#[test]
fn e2_without_a_handed_model_the_refusal_is_unchanged() {
    let _h = Handed::with(None);
    let (core, _d) = core_with(claire());
    let (code, words) = refusal(&core, Command::DraftReplyOnDemand { thread_id: "t1".into(), instruction: None });
    assert_eq!(code, engine::ai_settings::AI_NO_MODEL_CODE);
    assert!(words.contains("Settings"), "the refusal says where to set it: {words}");
}

/// The providers' HTTP seam as a script (engine_reply_work.rs's form).
struct ScriptedHttp { answers: Mutex<Vec<ai_providers::transport::Response>>, seen: Mutex<usize> }
impl ai_providers::transport::Transport for ScriptedHttp {
    fn send(&self, _r: &ai_providers::transport::Request) -> Result<ai_providers::transport::Response, String> {
        *self.seen.lock().unwrap() += 1;
        let mut a = self.answers.lock().unwrap();
        if a.is_empty() { Err("no more answers".into()) } else { Ok(a.remove(0)) }
    }
}

#[test]
fn e3_a_connected_provider_wins_over_the_handed_model() {
    use secrets::{Secret, SecretKind, StoreSecret};
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let (store, _d) = store_with(claire());
    let keys = kc();
    let key = StoreSecret::execute(&*keys, SecretKind::ProviderCredential, "openrouter", &Secret::new("test-key")).unwrap();
    let key_ref = format!("{}\u{1f}{}", key.service, key.account);
    store.write(move |w| {
        w.tx.execute("INSERT INTO ai_provider (id, name, connected, keychain_ref, updated_at_ms) VALUES ('openrouter', 'OpenRouter', 1, ?1, 1)", [key_ref])?;
        Ok(w.tx.execute("INSERT INTO agent_config (id, name, provider_id, model, updated_at_ms) VALUES ('writer', 'Writer', 'openrouter', 'some/model', 1)", [])?)
    }).unwrap();
    let core = RustCore::with_parts(store, keys, detector(), TestTransport::PlainLoopback);
    let http = Arc::new(ScriptedHttp { answers: Mutex::new((0..4).map(|_| ai_providers::transport::Response { status: 200, body: r#"{"choices":[{"message":{"content":"Hello Claire"}}]}"#.into() }).collect()), seen: Mutex::new(0) });
    engine::ai_settings::set_scripted_transport(core.store().path(), Some(http.clone()));
    let id = ask_draft(&core).unwrap_or_else(|e| panic!("refused: {e}"));
    wait_until("the draft is written", || draft_text(&core, &id).is_some());
    assert_eq!(draft_text(&core, &id).as_deref(), Some("Hello Claire"), "the connected provider wrote it");
    assert!(fake.calls().is_empty(), "the handed model was asked while a provider is connected");
    engine::ai_settings::set_scripted_transport(core.store().path(), None);
}

#[test]
fn e4_a_writer_set_to_local_answers_through_the_handed_model() {
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let (core, _d) = core_with(claire());
    core.store().write(|w| Ok(w.tx.execute("INSERT INTO agent_config (id, name, provider_id, model, updated_at_ms) VALUES ('writer', 'Writer', 'local', 'on-device', 1)", [])?)).unwrap();
    let id = ask_draft(&core).unwrap_or_else(|e| panic!("refused although the Writer is on this device and a model is handed: {e}"));
    wait_until("the draft is written", || draft_text(&core, &id).is_some());
    assert_eq!(draft_text(&core, &id).as_deref(), Some(ANSWER));
}

#[test]
fn e5_every_call_handed_over_fits_the_on_device_window() {
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let long: String = std::iter::repeat("The contract price is in the annex, see the clause on payment terms. ").take(900).collect();
    assert!(long.chars().count() >= 60_000);
    let (core, _d) = core_with(&long);
    if let Ok(id) = ask_draft(&core) { wait_until("the draft is written", || draft_text(&core, &id).is_some()); }
    let calls = fake.calls();
    assert!(!calls.is_empty(), "no call reached the handed model");
    for (prompt, max) in &calls {
        let need = (prompt.chars().count() as f64 / CHARS_PER_TOKEN).ceil() as u64 + *max as u64;
        assert!(need <= WINDOW_TOKENS, "a call of {} characters and a {max} token answer needs {need} tokens, over {WINDOW_TOKENS}", prompt.chars().count());
    }
}

#[test]
fn e6_the_background_jobs_never_ask_the_handed_model() {
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let (core, _d) = core_with(claire());
    let _ = core.state("thread/t1/summary".into());   // the reader's open hands the thread to the summary worker
    let (code, _) = refusal(&core, Command::RunVoiceAnalysis { sample_size: 10 });
    assert_eq!(code, engine::ai_settings::AI_NO_MODEL_CODE, "the voice analysis keeps today's refusal");
    assert!(settle(core.store().path(), Duration::from_secs(20)), "the reply threads did not settle");
    std::thread::sleep(Duration::from_millis(500));   // the summary worker's one pass (thread_summary.rs, its own thread)
    let _ = core.state("thread/t1/summary".into());
    assert!(fake.calls().is_empty(), "a background job asked the handed model: {:?}", fake.calls());
}

#[test]
fn e9_the_change_of_a_draft_answers_through_the_handed_model() {
    let fake = Arc::new(FakeLocal::default());
    let _h = Handed::with(Some(fake.clone()));
    let (core, _d) = core_with(claire());
    let id = ask_draft(&core).unwrap_or_else(|e| panic!("refused although a model is handed: {e}"));
    wait_until("the draft is written", || draft_text(&core, &id).is_some());
    core.run(Command::RequestReplyChange { draft_id: id.clone(), text: "shorter".into() }).unwrap_or_else(|e| panic!("the change was refused: {e}"));
    wait_until("the draft is rewritten", || draft_text(&core, &id).as_deref() == Some("Rewritten on this device."));
}
