//! Unit E3 (helper signin-log): each return of the phone's sign-in that the engine hears writes ONE `sign-in:` line into the core's
//! log FILE through `log::log_line` (the door of the `net:` and `detect:` lines), never only to stderr:
//!   - a StartOAuthSignInInApp refused before any page: `return=refused code=<code> step=start`;
//!   - a sheet closed with no answer (an empty callback): `return=cancelled`;
//!   - an answer whose code exchange ends Refused: `return=<refused|failed> step=exchange reason=<word> ms=<n>`, after the
//!     answer's own `return=accepted` line (unit E2 round 2, kept as it is: tests/realcore_phone_signin.rs reads it);
//!   - an answer whose code exchange ends Done: `return=done step=exchange ms=<n>`, after the `accepted` line (ruling E3.1).
//! The line holds no token, code, key, password, address or name. Stand-ins only: the token endpoint is an in-process fake (no
//! socket, no network), the Keychain is `secrets::MemoryKeychain`, the log file sits in a temp folder. Every value is made up.
use std::path::Path;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::{ActionFailed, Clock, Command, CommandOutcome, CoreError, OAuthProvider, OAuthSignInState, OAUTH_APP_REDIRECT_URI};
use engine::sign_in::browser::NoBrowser;
use engine::sign_in::SignIn;
use engine::OAuthMutant;
use secrets::{MemoryKeychain, Namespace};

/// A made-up address: its local part, its domain and the whole must never reach the log.
const USER: &str = "made-up.person@example-tenant.test";
/// The made-up authorization code the sheet hands back.
const CODE: &str = "made-up-code-K7Q2";
/// The made-up tokens the fake token server issues.
const ACCESS: &str = "made-up-access-token-P9X4";
const REFRESH: &str = "made-up-refresh-token-Z3M8";
const WAIT: Duration = Duration::from_secs(20);

fn client_id() -> String {
    [8, 4, 4, 4, 12].iter().map(|n| "c".repeat(*n)).collect::<Vec<_>>().join("-")
}

struct FixedClock;
impl Clock for FixedClock {
    fn now_ms(&self) -> i64 { 1_764_000_000_000 }
    fn utc_offset_s(&self) -> i32 { 0 }
}

/// What the fake token server does with the code exchange.
enum Answer {
    /// answers this body (the provider's JSON)
    Body(String),
    /// fails as a transport failure with these words (the shape of authority.rs `unreachable`)
    Unreachable(String),
}

struct FakeTokenServer { answer: Mutex<Answer> }

impl ::oauth::TokenEndpoint for FakeTokenServer {
    fn post_form(&self, _url: &str, _form: &[(&str, &str)]) -> Result<String, CoreError> {
        match &*self.answer.lock().unwrap() {
            Answer::Body(b) => Ok(b.clone()),
            Answer::Unreachable(w) => Err(CoreError::Action {
                failure: ActionFailed { account_name: "Sign-in".into(), reason_words: w.clone(), retryable: true, code: None },
            }),
        }
    }
}

/// The engine's sign-in on stand-ins, and the fake token server's handle (its answer can change between two sign-ins).
fn sign_in(answer: Answer) -> (SignIn, Arc<FakeTokenServer>) {
    let kc = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let server = Arc::new(FakeTokenServer { answer: Mutex::new(answer) });
    let endpoint: Arc<dyn ::oauth::TokenEndpoint> = server.clone();
    let sign_ins = ::oauth::SignIns::new(kc.clone(), kc, endpoint.clone(), Arc::new(NoBrowser), Arc::new(FixedClock), Duration::from_secs(5));
    (SignIn { sign_ins, endpoint, mutant: OAuthMutant::None }, server)
}

/// The in-app start of a sign-in whose client ID is set; answers the state its page carries.
fn start(si: &SignIn, log: &Path) -> String {
    si.run_in_app(Command::StartOAuthSignInInApp { account_draft_id: USER.into() }, log).expect("in-app sign-in started");
    let OAuthSignInState::Waiting { authorize_url } = si.state(USER) else { panic!("the sign-in is not waiting") };
    let q = authorize_url.split_once('?').map(|(_, q)| q).unwrap_or("").to_string();
    q.split('&').find_map(|p| p.strip_prefix("state=")).expect("the page carries its state").to_string()
}

fn set_client(si: &SignIn) {
    si.set_client(USER, OAuthProvider::Microsoft, &client_id()).expect("client set");
}

fn finish(si: &SignIn, log: &Path, callback: String) -> Result<CommandOutcome, CoreError> {
    si.run_in_app(Command::FinishOAuthSignIn { account_draft_id: USER.into(), callback_url: callback }, log)
}

/// The sheet's answer with the made-up code and the sign-in's own state.
fn answer_with_code(state: &str) -> String {
    ::oauth::redirect_with(OAUTH_APP_REDIRECT_URI, &[("code", CODE), ("state", state)])
}

/// The `sign-in:` lines of the log file, each without its leading "<epoch ms> " (engine log.rs `write`).
fn sign_in_lines(log: &Path) -> Vec<String> {
    std::fs::read_to_string(log)
        .unwrap_or_default()
        .lines()
        .filter_map(|l| l.split_once(' ').map(|(_, t)| t.to_string()))
        .filter(|t| t.starts_with("sign-in:"))
        .collect()
}

/// The `sign-in:` lines once there are `n` of them, or after WAIT (the exchange's line is written on the exchange's thread).
fn wait_for_lines(log: &Path, n: usize) -> Vec<String> {
    let t0 = Instant::now();
    loop {
        let lines = sign_in_lines(log);
        if lines.len() >= n || t0.elapsed() > WAIT {
            return lines;
        }
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// A line cut before its ` ms=<n>`, and that duration when it is a number.
fn split_ms(line: &str) -> (String, Option<u64>) {
    match line.rsplit_once(" ms=") {
        Some((head, ms)) => (head.to_string(), ms.parse().ok()),
        None => (line.to_string(), None),
    }
}

fn wait_until_not_waiting(si: &SignIn) -> OAuthSignInState {
    let t0 = Instant::now();
    let mut last = si.state(USER);
    while t0.elapsed() < WAIT && matches!(last, OAuthSignInState::Waiting { .. }) {
        std::thread::sleep(Duration::from_millis(20));
        last = si.state(USER);
    }
    last
}

/// A start refused before any page (no client ID set) writes its line, with the refusal's code. Red on c2848e364: no line at all.
#[test]
fn a_start_refused_before_any_page_writes_its_return_into_core_log() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let (si, _server) = sign_in(Answer::Body(String::new()));
    assert!(si.run_in_app(Command::StartOAuthSignInInApp { account_draft_id: USER.into() }, &log).is_err(), "no client ID: refused");
    assert_eq!(sign_in_lines(&log), vec!["sign-in: provider=none return=refused code=oauth.no_client_id step=start".to_string()]);
}

/// The sheet closed with no answer (an empty callback) reads `cancelled`. Red on c2848e364: the line reads `refused code=oauth.refused`.
#[test]
fn a_sheet_closed_with_no_answer_writes_return_cancelled_into_core_log() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let (si, _server) = sign_in(Answer::Body(String::new()));
    set_client(&si);
    start(&si, &log);
    assert!(finish(&si, &log, String::new()).is_err(), "an empty answer is refused");
    assert_eq!(sign_in_lines(&log), vec!["sign-in: provider=microsoft365 return=cancelled".to_string()]);
}

/// An answer whose exchange the provider refuses: the answer's `accepted` line, then the exchange's own line with its reason and
/// duration. Red on c2848e364: only the `accepted` line is written (the length assertion).
#[test]
fn an_exchange_the_provider_refuses_writes_return_refused_step_exchange_into_core_log() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let (si, _server) = sign_in(Answer::Body(r#"{"error":"invalid_grant","error_description":"AADSTS70008: the made-up code has expired"}"#.into()));
    set_client(&si);
    let state = start(&si, &log);
    finish(&si, &log, answer_with_code(&state)).expect("the answer is taken");
    assert!(matches!(wait_until_not_waiting(&si), OAuthSignInState::Refused { .. }), "the exchange ends Refused");
    let lines = wait_for_lines(&log, 2);
    assert_eq!(lines.len(), 2, "{lines:?}");
    assert_eq!(lines[0], "sign-in: provider=microsoft365 return=accepted");
    let (head, ms) = split_ms(&lines[1]);
    assert_eq!(head, "sign-in: provider=microsoft365 return=refused step=exchange reason=provider");
    assert!(ms.is_some(), "a duration in ms: {}", lines[1]);
}

/// An answer whose token server cannot be reached reads `failed` with the reason `unreachable`. Red on c2848e364: only the
/// `accepted` line is written (the length assertion).
#[test]
fn an_exchange_whose_server_cannot_be_reached_writes_return_failed_into_core_log() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let (si, _server) = sign_in(Answer::Unreachable("the sign-in server made-up.example could not be reached: connection refused".into()));
    set_client(&si);
    let state = start(&si, &log);
    finish(&si, &log, answer_with_code(&state)).expect("the answer is taken");
    assert!(matches!(wait_until_not_waiting(&si), OAuthSignInState::Refused { .. }), "the exchange ends Refused");
    let lines = wait_for_lines(&log, 2);
    assert_eq!(lines.len(), 2, "{lines:?}");
    assert_eq!(lines[0], "sign-in: provider=microsoft365 return=accepted");
    let (head, ms) = split_ms(&lines[1]);
    assert_eq!(head, "sign-in: provider=microsoft365 return=failed step=exchange reason=unreachable");
    assert!(ms.is_some(), "a duration in ms: {}", lines[1]);
}

/// No secret and no person in the file: two sign-ins of a made-up address into one log, the first refused by the provider in words
/// that carry the address and a made-up token (consent required), the second Done with made-up tokens issued. The file must hold
/// none of the address, its parts, the code, the tokens, the client ID or the states; a mutant that writes the provider's words, the
/// callback URL or the draft into the line turns it red. Red on c2848e364: the leak checks pass there (the base writes `accepted`
/// lines only), the last assertion fails (no exchange line). Red on a1eafd197: the last assertion (no `return=done` line, E3.1).
#[test]
fn the_log_file_holds_no_token_no_code_and_no_address_given_to_the_sign_in() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let refusal = format!(r#"{{"error":"invalid_grant","error_description":"AADSTS65001: {USER} must consent first; {ACCESS} {REFRESH}"}}"#);
    let (si, server) = sign_in(Answer::Body(refusal));
    set_client(&si);
    let first = start(&si, &log);
    finish(&si, &log, answer_with_code(&first)).expect("the first answer is taken");
    assert!(matches!(wait_until_not_waiting(&si), OAuthSignInState::Refused { .. }), "the first exchange ends Refused");
    wait_for_lines(&log, 2);
    *server.answer.lock().unwrap() =
        Answer::Body(format!(r#"{{"access_token":"{ACCESS}","refresh_token":"{REFRESH}","expires_in":3600}}"#));
    let second = start(&si, &log);
    finish(&si, &log, answer_with_code(&second)).expect("the second answer is taken");
    assert_eq!(wait_until_not_waiting(&si), OAuthSignInState::Done, "the second sign-in ends Done");
    wait_for_lines(&log, 4);
    let text = std::fs::read_to_string(&log).unwrap_or_default();
    let (local, domain) = USER.split_once('@').unwrap();
    let id = client_id();
    for leak in [USER, local, domain, "example-tenant", "@", CODE, ACCESS, REFRESH, id.as_str(), first.as_str(), second.as_str(), "state=", "http", "whoosh:", "callback", "consent first"] {
        assert!(!text.contains(leak), "core.log holds a value it must never hold (class of {} chars)", leak.len());
    }
    let lines = sign_in_lines(&log);
    let exchange: Vec<String> = lines.iter().filter(|l| l.contains("step=exchange")).map(|l| split_ms(l).0).collect();
    assert_eq!(
        exchange,
        vec![
            "sign-in: provider=microsoft365 return=refused step=exchange reason=consent_required".to_string(),
            "sign-in: provider=microsoft365 return=done step=exchange".to_string(),
        ],
        "{lines:?}"
    );
}

/// Ruling E3.1: an answer whose exchange ends Done writes its own line with its duration, after the answer's `accepted` line. Red on
/// a1eafd197: only the `accepted` line is written (the length assertion).
#[test]
fn an_exchange_that_ends_done_writes_return_done_step_exchange_into_core_log() {
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("core.log");
    let (si, _server) = sign_in(Answer::Body(format!(r#"{{"access_token":"{ACCESS}","refresh_token":"{REFRESH}","expires_in":3600}}"#)));
    set_client(&si);
    let state = start(&si, &log);
    finish(&si, &log, answer_with_code(&state)).expect("the answer is taken");
    assert_eq!(wait_until_not_waiting(&si), OAuthSignInState::Done, "the exchange ends Done");
    let lines = wait_for_lines(&log, 2);
    assert_eq!(lines.len(), 2, "{lines:?}");
    assert_eq!(lines[0], "sign-in: provider=microsoft365 return=accepted");
    let (head, ms) = split_ms(&lines[1]);
    assert_eq!(head, "sign-in: provider=microsoft365 return=done step=exchange");
    assert!(ms.is_some(), "a duration in ms: {}", lines[1]);
}
