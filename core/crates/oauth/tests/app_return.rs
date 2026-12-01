//! A208: the phone's way back from the provider, beside the Mac's loopback. A sign-in started in the app returns to the app's own
//! address (`whoosh://oauth/callback`, ruling E2), binds no loopback and opens no browser; the URL the sheet came back with is checked against
//! the started sign-in and runs the same exchange and storage as the loopback. Against a fake authority (an in-process token
//! endpoint): no provider is ever called, and no test prints a code, a token or a verifier. Each test names the mutant it catches.
use std::sync::{Arc, Mutex};
use std::time::Duration;

use contracts::{
    Clock, CoreError, OAuthAuthority, OAuthProvider, OAuthSignInState, OAUTH_APP_REDIRECT_URI,
};
use oauth::*;
use secrets::{MemoryKeychain, Namespace, ReadSecret};

const DRAFT: &str = "Person@Outlook-Example.com";
const KEY: &str = "person@outlook-example.com";

fn client_id() -> String {
    [8, 4, 4, 4, 12]
        .iter()
        .map(|n| "c".repeat(*n))
        .collect::<Vec<_>>()
        .join("-")
}

struct FixedClock;
impl Clock for FixedClock {
    fn now_ms(&self) -> i64 {
        1_000
    }
    fn utc_offset_s(&self) -> i32 {
        0
    }
}

/// The fake authority's token endpoint: checks the PKCE verifier against the challenge of the authorize URL, keeps every form.
#[derive(Default)]
struct FakeAuthority {
    challenge: Mutex<Option<String>>,
    forms: Mutex<Vec<Vec<(String, String)>>>,
}
impl TokenEndpoint for FakeAuthority {
    fn post_form(&self, _url: &str, form: &[(&str, &str)]) -> Result<String, CoreError> {
        self.forms.lock().unwrap().push(
            form.iter()
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect(),
        );
        let get = |k: &str| {
            form.iter()
                .find(|(n, _)| *n == k)
                .map(|(_, v)| v.to_string())
                .unwrap_or_default()
        };
        let want = self.challenge.lock().unwrap().clone().unwrap_or_default();
        if get("grant_type") != "authorization_code"
            || Pkce::from_verifier(get("code_verifier")).challenge != want
        {
            return Ok(
                r#"{"error":"invalid_grant","error_description":"PKCE verification failed"}"#
                    .into(),
            );
        }
        Ok(r#"{"access_token":"at-1","refresh_token":"rt-1","expires_in":3600}"#.into())
    }
}

/// A browser that must never be asked: the app's sheet opens the page, never the core.
#[derive(Default)]
struct NoBrowserAsked {
    asked: Mutex<u32>,
}
impl OpenBrowser for NoBrowserAsked {
    fn open(&self, _url: &str) -> Result<(), CoreError> {
        *self.asked.lock().unwrap() += 1;
        Err(CoreError::Unexpected {
            reason_words: "the core opened a browser on the app's sign-in".into(),
        })
    }
}

fn endpoints(p: OAuthProvider) -> OAuthAuthority {
    let mut e = contracts::oauth_endpoints(p);
    e.authorize_url = "http://127.0.0.1:1/authorize".into(); // the fake authority: never the real one in a test
    e.token_url = "http://127.0.0.1:1/token".into();
    e
}

struct Rig {
    s: SignIns,
    authority: Arc<FakeAuthority>,
    browser: Arc<NoBrowserAsked>,
    kc: Arc<MemoryKeychain>,
}

fn rig() -> Rig {
    let kc = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let authority = Arc::new(FakeAuthority::default());
    let browser = Arc::new(NoBrowserAsked::default());
    let mut s = SignIns::new(
        kc.clone(),
        kc.clone(),
        authority.clone(),
        browser.clone(),
        Arc::new(FixedClock),
        Duration::from_secs(5),
    );
    s.endpoints = endpoints;
    s.set_client(DRAFT, OAuthProvider::Microsoft, &client_id())
        .unwrap();
    Rig {
        s,
        authority,
        browser,
        kc,
    }
}

/// One query value of a URL, percent-decoded for the two characters the return address holds.
fn field(url: &str, k: &str) -> String {
    url.split(&format!("{k}="))
        .nth(1)
        .map(|v| v.split('&').next().unwrap().to_string())
        .unwrap_or_default()
        .replace("%3A", ":")
        .replace("%2F", "/")
}

/// Starts the app's sign-in and hands the challenge to the fake authority, as the provider's page would see it. Returns the state.
fn start(r: &Rig) -> String {
    let url = r.s.start_in_app(DRAFT, OAUTH_APP_REDIRECT_URI).unwrap();
    *r.authority.challenge.lock().unwrap() = Some(field(&url, "code_challenge"));
    field(&url, "state")
}

fn callback(fields: &[(&str, &str)]) -> String {
    redirect_with(OAUTH_APP_REDIRECT_URI, fields)
}

fn wait_done(s: &SignIns) -> OAuthSignInState {
    for _ in 0..250 {
        let st = s.state(DRAFT);
        if !matches!(st, OAuthSignInState::Waiting { .. }) {
            return st;
        }
        std::thread::sleep(Duration::from_millis(20));
    }
    s.state(DRAFT)
}

fn refused_words(e: Result<(), CoreError>) -> String {
    match e {
        Err(CoreError::Invalid { reason_words, .. }) => reason_words,
        other => panic!("expected a refusal in words, got {other:?}"),
    }
}

/// Mutants caught: the authorize URL keeps the loopback redirect (`start_in_app` binding a loopback); the exchange sends another
/// redirect than the authorize URL's; the core opens a browser; the refresh token is not kept (`exchange` not shared).
#[test]
fn the_right_answer_adds_the_sign_in_by_the_apps_own_address() {
    let r = rig();
    let url = r.s.start_in_app(DRAFT, OAUTH_APP_REDIRECT_URI).unwrap();
    assert!(
        url.contains("redirect_uri=whoosh%3A%2F%2Foauth%2Fcallback"),
        "the authorize URL returns to the app's address"
    );
    assert!(
        url.contains("code_challenge_method=S256")
            && !field(&url, "code_challenge").is_empty()
            && !field(&url, "state").is_empty()
    );
    assert!(!url.contains("localhost"), "no loopback on the phone");
    assert_eq!(
        r.s.state(DRAFT),
        OAuthSignInState::Waiting {
            authorize_url: url.clone()
        }
    );
    assert_eq!(
        *r.browser.asked.lock().unwrap(),
        0,
        "the core opens no browser: the app's sheet does"
    );
    *r.authority.challenge.lock().unwrap() = Some(field(&url, "code_challenge"));
    let state = field(&url, "state");
    r.s.finish_in_app(DRAFT, &callback(&[("code", "the-code"), ("state", &state)]))
        .unwrap();
    assert_eq!(wait_done(&r.s), OAuthSignInState::Done);
    let form = r.authority.forms.lock().unwrap()[0].clone();
    assert!(
        form.iter()
            .any(|(k, v)| k == "redirect_uri" && v == OAUTH_APP_REDIRECT_URI),
        "the exchange names the same return address"
    );
    assert!(
        !form.iter().any(|(k, _)| k == "client_secret"),
        "a public client: no secret"
    );
    let kept = r.s.reference_of(&refresh_secret_name(KEY)).unwrap();
    assert_eq!(
        ReadSecret::execute(&*r.kc, &kept).unwrap().expose(),
        b"rt-1",
        "the refresh token is in the Keychain"
    );
}

/// Mutant caught: `finish_in_app` without the state comparison (the code of another sign-in would be exchanged).
#[test]
fn a_wrong_state_is_refused_and_nothing_is_kept() {
    let r = rig();
    let _ = start(&r);
    let words = refused_words(r.s.finish_in_app(
        DRAFT,
        &callback(&[("code", "the-code"), ("state", "someone-else")]),
    ));
    assert!(words.contains("state"), "{words}");
    assert!(
        matches!(r.s.state(DRAFT), OAuthSignInState::Refused { words } if words.contains("state"))
    );
    assert!(
        r.authority.forms.lock().unwrap().is_empty(),
        "no code was sent to the token endpoint"
    );
    assert!(
        r.s.reference_of(&refresh_secret_name(KEY)).is_err(),
        "no refresh token kept"
    );
}

/// Mutant caught: the provider's `error` ignored (the answer then reads "no code", not the provider's own words).
#[test]
fn a_provider_refusal_shows_the_providers_own_words() {
    let r = rig();
    let state = start(&r);
    let said = "AADSTS65001: The user or administrator has not consented to use the application.";
    let words = refused_words(r.s.finish_in_app(
        DRAFT,
        &callback(&[
            ("error", "consent_required"),
            ("error_description", said),
            ("state", &state),
        ]),
    ));
    assert!(
        words.contains("the provider refused the sign-in") && words.contains("AADSTS65001"),
        "{words}"
    );
    assert!(
        matches!(r.s.state(DRAFT), OAuthSignInState::Refused { words } if words.contains("AADSTS65001"))
    );
    assert!(r.authority.forms.lock().unwrap().is_empty());
}

/// Mutant caught: the pending sign-in read and not taken (`get` for `remove`): the same answer would be exchanged twice.
#[test]
fn a_second_use_of_one_answer_is_refused_and_the_sign_in_stays_done() {
    let r = rig();
    let state = start(&r);
    let answer = callback(&[("code", "the-code"), ("state", &state)]);
    r.s.finish_in_app(DRAFT, &answer).unwrap();
    assert_eq!(wait_done(&r.s), OAuthSignInState::Done);
    let words = refused_words(r.s.finish_in_app(DRAFT, &answer));
    assert!(words.contains("not used"), "{words}");
    assert_eq!(
        r.s.state(DRAFT),
        OAuthSignInState::Done,
        "a second use changes nothing"
    );
    assert_eq!(
        r.authority.forms.lock().unwrap().len(),
        1,
        "one exchange only"
    );
}

/// Mutant caught: an answer accepted with no started sign-in (no pending check).
#[test]
fn an_answer_with_no_started_sign_in_is_refused() {
    let r = rig();
    let words = refused_words(
        r.s.finish_in_app(DRAFT, &callback(&[("code", "the-code"), ("state", "any")])),
    );
    assert!(
        words.contains("no sign-in of this address is waiting"),
        "{words}"
    );
    assert_eq!(
        r.s.state(DRAFT),
        OAuthSignInState::Ready,
        "the state is left as it was"
    );
    assert!(r.authority.forms.lock().unwrap().is_empty());
    // a loopback sign-in started after an app one replaces it: the app's answer is then not used
    let state = start(&r);
    let _ = r.s.start(DRAFT); // the loopback start (its browser refuses here); the app's pending answer is forgotten
    assert!(r
        .s
        .finish_in_app(DRAFT, &callback(&[("code", "the-code"), ("state", &state)]))
        .is_err());
}

/// Mutants caught: an empty answer (the person closed the sheet) left Waiting; an answer to another address accepted.
#[test]
fn a_closed_sheet_and_a_foreign_address_are_refused_in_words() {
    let r = rig();
    let _ = start(&r);
    let words = refused_words(r.s.finish_in_app(DRAFT, ""));
    assert!(words.contains("closed"), "{words}");
    assert!(
        matches!(r.s.state(DRAFT), OAuthSignInState::Refused { .. }),
        "the screen can sign in again"
    );
    let state = start(&r);
    let foreign = redirect_with(
        "http://localhost:1/",
        &[("code", "the-code"), ("state", &state)],
    );
    let words = refused_words(r.s.finish_in_app(DRAFT, &foreign));
    assert!(words.contains("sign-in address"), "{words}");
    assert!(r.authority.forms.lock().unwrap().is_empty());
}

/// Ruling E2 (24 Nov 2026): Microsoft's page registers a mobile return address only as `customScheme://...` (its field refused the
/// one-slash `whoosh:/oauth/callback`: "Must start with HTTPS, HTTP, or 'customScheme://' Must be a valid URI"). The address is a
/// scheme followed by `://` and a host, with no query and no fragment, and it is the one the owner registered.
/// Mutant caught: the constant back in the one-slash form.
#[test]
fn the_app_return_address_has_a_form_a_provider_registers() {
    let (scheme, rest) = OAUTH_APP_REDIRECT_URI
        .split_once("://")
        .expect("the return address starts with a scheme followed by ://");
    assert!(
        scheme.chars().next().is_some_and(|c| c.is_ascii_alphabetic())
            && scheme.chars().all(|c| c.is_ascii_alphanumeric() || matches!(c, '+' | '-' | '.')),
        "the part before :// is a scheme"
    );
    assert!(
        !rest.is_empty() && !rest.starts_with('/'),
        "a host follows ://"
    );
    assert!(
        !OAUTH_APP_REDIRECT_URI.contains('?') && !OAUTH_APP_REDIRECT_URI.contains('#'),
        "no query and no fragment"
    );
    assert_eq!(
        OAUTH_APP_REDIRECT_URI, "whoosh://oauth/callback",
        "the address the owner registered at Microsoft"
    );
}

/// Ruling E2: the sheet's answer in the registered form is taken; another host, another path, a longer path or the old one-slash
/// form is refused in words and nothing is sent to the token endpoint. Mutants caught: a compare by scheme only, a compare by prefix,
/// the old form still accepted.
#[test]
fn the_finish_accepts_the_registered_form_and_refuses_another_host_or_path() {
    for other in [
        "whoosh://other/callback",
        "whoosh://oauth/elsewhere",
        "whoosh://oauth/callback/more",
        "whoosh:/oauth/callback",
    ] {
        let r = rig();
        let state = start(&r);
        let answer = redirect_with(other, &[("code", "the-code"), ("state", &state)]);
        let words = refused_words(r.s.finish_in_app(DRAFT, &answer));
        assert!(words.contains("sign-in address"), "{other}: {words}");
        assert!(
            r.authority.forms.lock().unwrap().is_empty(),
            "{other}: no code was sent to the token endpoint"
        );
    }
    let r = rig();
    let state = start(&r);
    let answer = redirect_with(
        "whoosh://oauth/callback",
        &[("code", "the-code"), ("state", &state)],
    );
    r.s.finish_in_app(DRAFT, &answer).unwrap();
    assert_eq!(wait_done(&r.s), OAuthSignInState::Done);
}
