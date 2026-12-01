//! A208, the real core: the phone's sign-in by the app's own address, end to end on loopback. A local fake authority on 127.0.0.1
//! (its token endpoint only: the phone's sheet is played by the test, which reads the authorize URL and hands back the callback);
//! sync-imap's IMAP and SMTP fakes accept XOAUTH2 with the issued access token. No outside network, no window, no real account.
//! Two facts the owner's real-phone test rests on:
//!   1. an account added on that sign-in is STORED as Microsoft, with the refresh token's own Keychain reference (the one the
//!      refresh reads), whatever its domain or its server host: the provider comes from the sign-in (sign_in/token.rs `provider_of`);
//!   2. a second sign-in of an existing account (Settings' "Sign in again") writes the SAME Keychain item, so the account's running
//!      token (the same `RefreshingToken`, no restart) sends the NEW refresh token at its next refresh;
//!   3. that second sign-in resumes a sync stopped by a refused refresh at once, with no read of any list and no restart;
//!   4. the same on the Mac's loopback route (StartOAuthSignIn, the core playing the browser through `Follower`): one account still.
//! Broken copies that turn them red: docs/lanes/phonesignin.md, rounds 5 and 7.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::sign_in::authority::AuthorityHttp;
use engine::sign_in::browser::{Follower, NoBrowser};
use engine::{Keyring, OAuthMutant, RustCore, SignInParts, TestTransport};
use imap_fakes::{smtp::FakeSmtp, FakeImap};
use secrets::{MemoryKeychain, Namespace, ReadSecret, Secret, SecretKind, StoreSecret};
use store::Store;

/// The IMAP fake's own XOAUTH2 user. Its domain is in no provider list of the app (a company's own domain), and the account's server
/// is 127.0.0.1, in no host table: the stored provider can come from the sign-in only.
const USER: &str = "owner@example.test";
/// The access token the fake authority issues: the IMAP fake's XOAUTH2 token.
const ACCESS: &str = "token-1";
const WAIT: Duration = Duration::from_secs(20);

fn client_id() -> String {
    [8, 4, 4, 4, 12]
        .iter()
        .map(|n| "c".repeat(*n))
        .collect::<Vec<_>>()
        .join("-")
}
fn mutant() -> OAuthMutant {
    std::env::var("WHOOSH_TEST_OAUTH_MUTANT")
        .map(|v| OAuthMutant::from_name(&v))
        .unwrap_or(OAuthMutant::None)
}
fn detector() -> Box<dyn engine::Detect> {
    Box::new(autoconfig::Detector::new(
        FakeHttp::default(),
        FakeDns::default(),
        FakeProbe::default(),
    ))
}
fn item(kc: &MemoryKeychain, name: &str) -> Option<String> {
    let r = Namespace::rig()
        .reference(SecretKind::AccountCredential, name)
        .ok()?;
    ReadSecret::execute(kc, &r)
        .ok()
        .map(|s| String::from_utf8_lossy(s.expose()).into_owned())
}

fn decode(s: &str) -> String {
    let b = s.as_bytes();
    let (mut out, mut i) = (Vec::new(), 0);
    while i < b.len() {
        match b[i] {
            b'+' => {
                out.push(b' ');
                i += 1
            }
            b'%' if i + 2 < b.len() => {
                out.push(u8::from_str_radix(&s[i + 1..i + 3], 16).unwrap_or(b'?'));
                i += 3
            }
            c => {
                out.push(c);
                i += 1
            }
        }
    }
    String::from_utf8_lossy(&out).into_owned()
}
fn fields(q: &str) -> Vec<(String, String)> {
    q.split('&')
        .filter(|p| !p.is_empty())
        .map(|p| {
            let (k, v) = p.split_once('=').unwrap_or((p, ""));
            (decode(k), decode(v))
        })
        .collect()
}
fn get(f: &[(String, String)], k: &str) -> String {
    f.iter()
        .find(|(n, _)| n == k)
        .map(|(_, v)| v.clone())
        .unwrap_or_default()
}

/// The fake authority's token endpoint. A code exchange (PKCE checked against the challenge the test handed it) answers the refresh
/// token `issue`; a refresh answers a short-lived access token (under OAUTH_REFRESH_MARGIN_S, so each next use refreshes again) and no
/// rotated refresh token, and logs the refresh token it was sent (test values only, never a real token).
struct Authority {
    port: u16,
    challenge: Mutex<String>,
    issue: Mutex<String>,
    sent_refresh: Mutex<Vec<String>>,
    codes: Mutex<u32>,
    /// a refresh token the refresh grant refuses (an ended token); None = every refresh is answered
    refused: Mutex<Option<String>>,
    /// the client ID of each token request, with its grant (test IDs only)
    clients: Mutex<Vec<(String, String)>>,
}

impl Authority {
    fn start() -> Arc<Authority> {
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        let a = Arc::new(Authority {
            port: l.local_addr().unwrap().port(),
            challenge: Mutex::new(String::new()),
            issue: Mutex::new("rt-1".into()),
            sent_refresh: Mutex::new(vec![]),
            codes: Mutex::new(0),
            refused: Mutex::new(None),
            clients: Mutex::new(vec![]),
        });
        let me = a.clone();
        std::thread::spawn(move || {
            for s in l.incoming().flatten() {
                let me = me.clone();
                std::thread::spawn(move || me.serve(s));
            }
        });
        a
    }
    fn base(&self) -> String {
        format!("http://127.0.0.1:{}", self.port)
    }

    fn serve(&self, mut s: TcpStream) {
        let mut r = BufReader::new(s.try_clone().unwrap());
        let mut line = String::new();
        if r.read_line(&mut line).is_err() {
            return;
        }
        let mut len = 0usize;
        loop {
            let mut h = String::new();
            if r.read_line(&mut h).is_err() || h.trim().is_empty() {
                break;
            }
            if let Some(v) = h.to_ascii_lowercase().strip_prefix("content-length:") {
                len = v.trim().parse().unwrap_or(0);
            }
        }
        let mut body = vec![0u8; len];
        let _ = r.read_exact(&mut body);
        let path = line
            .split_whitespace()
            .nth(1)
            .unwrap_or("")
            .split('?')
            .next()
            .unwrap_or("")
            .to_string();
        let answer = |status: &str, body: &str| {
            format!("HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len())
        };
        let target = line.split_whitespace().nth(1).unwrap_or("").to_string();
        let out = if path.ends_with("/oauth2/v2.0/authorize") {
            // the Mac's loopback route (fact 4): the sign-in page answers at once with the code, to the loopback redirect, as an approval
            let q = fields(target.split_once('?').map(|(_, q)| q).unwrap_or(""));
            *self.challenge.lock().unwrap() = get(&q, "code_challenge");
            let back = ::oauth::redirect_with(&get(&q, "redirect_uri"), &[("code", "the-code"), ("state", &get(&q, "state"))]);
            format!("HTTP/1.1 302 Found\r\nLocation: {back}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        } else if path.ends_with("/oauth2/v2.0/token") {
            let f = fields(&String::from_utf8_lossy(&body));
            self.clients.lock().unwrap().push((get(&f, "grant_type"), get(&f, "client_id")));
            match get(&f, "grant_type").as_str() {
                "authorization_code"
                    if get(&f, "code") == "the-code"
                        && ::oauth::Pkce::from_verifier(get(&f, "code_verifier")).challenge
                            == *self.challenge.lock().unwrap() =>
                {
                    *self.codes.lock().unwrap() += 1;
                    let rt = self.issue.lock().unwrap().clone();
                    answer(
                        "200 OK",
                        &format!(
                            r#"{{"access_token":"{ACCESS}","refresh_token":"{rt}","expires_in":3600}}"#
                        ),
                    )
                }
                "refresh_token" => {
                    let sent = get(&f, "refresh_token");
                    self.sent_refresh.lock().unwrap().push(sent.clone());
                    if self.refused.lock().unwrap().as_deref() == Some(sent.as_str()) {
                        answer(
                            "400 Bad Request",
                            r#"{"error":"invalid_grant","error_description":"AADSTS700082: The refresh token has expired"}"#,
                        )
                    } else {
                        answer(
                            "200 OK",
                            &format!(r#"{{"access_token":"{ACCESS}","expires_in":60}}"#),
                        )
                    }
                }
                _ => answer(
                    "400 Bad Request",
                    r#"{"error":"invalid_grant","error_description":"the code or its PKCE verifier is wrong"}"#,
                ),
            }
        } else {
            answer("404 Not Found", "")
        };
        let _ = s.write_all(out.as_bytes());
    }
}

fn core_at(a: &Authority, keychain: Arc<MemoryKeychain>) -> (RustCore, tempfile::TempDir) {
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let parts = SignInParts {
        login_base: a.base(),
        browser: Arc::new(NoBrowser),
        mutant: mutant(),
    };
    (
        RustCore::with_sign_in(
            store,
            keychain,
            detector(),
            TestTransport::PlainLoopback,
            parts,
        ),
        dir,
    )
}

fn oauth_config(imap_port: u16, smtp_port: u16) -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(),
        imap_port,
        imap_security: ConnectionSecurity::Ssl,
        smtp_host: "127.0.0.1".into(),
        smtp_port,
        smtp_security: ConnectionSecurity::Starttls,
        username: USER.into(),
        smtp_username: USER.into(),
        auth_method: AuthMethod::Oauth2,
        source: DetectionSource::Autodiscover,
    }
}

/// One sign-in as the phone runs it: the default client ID set, the in-app start, the authorize URL read from Waiting (the
/// sheet's page), the callback with its state handed to FinishOAuthSignIn, then the state until it leaves Waiting.
fn phone_sign_in(core: &RustCore, a: &Authority) -> OAuthSignInState {
    core.run(Command::SetOAuthClient {
        account_draft_id: USER.into(),
        provider: OAuthProvider::Microsoft,
        client_id: client_id(),
    })
    .expect("client set");
    core.run(Command::StartOAuthSignInInApp {
        account_draft_id: USER.into(),
    })
    .expect("in-app sign-in started");
    let OAuthSignInState::Waiting { authorize_url } = core.oauth_sign_in_state(USER.into()) else {
        panic!("not waiting: {:?}", core.oauth_sign_in_state(USER.into()))
    };
    let q = fields(authorize_url.split_once('?').map(|(_, q)| q).unwrap_or(""));
    assert_eq!(
        get(&q, "redirect_uri"),
        OAUTH_APP_REDIRECT_URI,
        "the phone's sign-in returns to the app's address"
    );
    assert_eq!(
        get(&q, "redirect_uri"),
        "whoosh://oauth/callback",
        "the form the owner registered at Microsoft (ruling E2)"
    );
    *a.challenge.lock().unwrap() = get(&q, "code_challenge");
    let callback = ::oauth::redirect_with(
        OAUTH_APP_REDIRECT_URI,
        &[("code", "the-code"), ("state", &get(&q, "state"))],
    );
    core.run(Command::FinishOAuthSignIn {
        account_draft_id: USER.into(),
        callback_url: callback,
    })
    .expect("the answer is taken");
    let t0 = Instant::now();
    let mut last = core.oauth_sign_in_state(USER.into());
    while t0.elapsed() < WAIT && matches!(last, OAuthSignInState::Waiting { .. }) {
        std::thread::sleep(Duration::from_millis(30));
        last = core.oauth_sign_in_state(USER.into());
    }
    last
}

/// The account's stored row, read from the core's store file by a second connection: provider, credential reference, oauth flag.
fn stored_row(dir: &tempfile::TempDir) -> store::SyncAccount {
    let s = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    s.sync_accounts()
        .unwrap()
        .into_iter()
        .find(|a| a.account.address.eq_ignore_ascii_case(USER))
        .expect("the account row")
}

fn reference(keychain_ref: &str) -> KeychainRef {
    let (service, account) = keychain_ref
        .split_once('\u{1f}')
        .expect("a stored reference has its separator");
    KeychainRef {
        service: service.into(),
        account: account.into(),
    }
}

/// Round 2 of unit E2: each return of the phone's sign-in writes ONE line into the core's log FILE (`<data dir>/core.log`, the file read
/// on the owner's phone), never only to stderr: after an accepted answer and after a refused one, in class words only (the provider,
/// accepted or the refusal's code). Mutants caught: the line written with `eprintln!` only; a line that carries the callback URL, the
/// code, the state, a token, the address or its tenant.
#[test]
fn each_return_of_the_phones_sign_in_writes_one_class_line_into_core_log() {
    let a = Authority::start();
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let (core, dir) = core_at(&a, keychain);
    assert_eq!(phone_sign_in(&core, &a), OAuthSignInState::Done);
    // ruling E3.1: the exchange's good end writes its line on the exchange's thread, just after its state; it is in the file before
    // the second sign-in starts, so the list below reads in the order of the returns
    let t0 = Instant::now();
    while t0.elapsed() < WAIT
        && !std::fs::read_to_string(dir.path().join("core.log")).unwrap_or_default().contains("return=done")
    {
        std::thread::sleep(Duration::from_millis(20));
    }
    core.run(Command::StartOAuthSignInInApp {
        account_draft_id: USER.into(),
    })
    .expect("a second in-app sign-in started");
    let foreign = ::oauth::redirect_with(
        OAUTH_APP_REDIRECT_URI,
        &[("code", "the-code"), ("state", "someone-else")],
    );
    assert!(
        core.run(Command::FinishOAuthSignIn {
            account_draft_id: USER.into(),
            callback_url: foreign,
        })
        .is_err(),
        "an answer with another state is refused"
    );
    let log = std::fs::read_to_string(dir.path().join("core.log")).unwrap_or_default();
    // a line of the file is "<epoch ms> <line>" (engine log.rs `write`); an exchange's line ends with its duration ` ms=<n>`
    let lines: Vec<&str> = log
        .lines()
        .filter_map(|l| l.split_once(' ').map(|(_, t)| t))
        .filter(|t| t.starts_with("sign-in:"))
        .map(|t| t.rsplit_once(" ms=").map(|(head, _)| head).unwrap_or(t))
        .collect();
    assert_eq!(
        lines,
        vec![
            "sign-in: provider=microsoft365 return=accepted",
            "sign-in: provider=microsoft365 return=done step=exchange",
            "sign-in: provider=microsoft365 return=refused code=oauth.refused",
        ],
        "one line per return, in core.log"
    );
    let tenant = USER.split_once('@').unwrap().1;
    for leak in [USER, tenant, "the-code", "someone-else", "state=", "token-1", "rt-1", "whoosh:", "oauth/callback", "http"] {
        assert!(!log.contains(leak), "core.log holds a value it must never hold (class {})", leak.len());
    }
}

/// Fact 1. Mutant caught: the provider taken from anything but the sign-in (sign_in/token.rs:43 storing another kind), and a
/// reference the refresh cannot read (the stored reference is not the refresh item's).
#[test]
fn an_account_added_on_the_phones_sign_in_is_stored_as_microsoft_with_the_refresh_items_reference()
{
    let a = Authority::start();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let smtp = rt.block_on(FakeSmtp::start(USER, ACCESS));
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let (core, dir) = core_at(&a, keychain.clone());
    assert_eq!(phone_sign_in(&core, &a), OAuthSignInState::Done);
    let out = core
        .run(Command::AddAccountConfigured {
            address: USER.into(),
            display_name: None,
            config: oauth_config(imap.port, smtp.port),
            password: SecretText {
                value: String::new(),
            },
        })
        .expect("the account is added on the phone's sign-in");
    let id = out.created_id.expect("an account id");
    let summary = core
        .accounts()
        .into_iter()
        .find(|x| x.id == id)
        .expect("the account is listed");
    assert_eq!(
        summary.provider,
        MailProvider::Microsoft,
        "the provider comes from the sign-in, not from a domain or host list"
    );
    let row = stored_row(&dir);
    assert_eq!(
        row.account.provider,
        MailProvider::Microsoft,
        "the stored record says Microsoft"
    );
    assert!(
        row.oauth,
        "the account is stored as an OAuth2 account (it is rebuilt from the Keychain at launch)"
    );
    let want = Namespace::rig()
        .reference(
            SecretKind::AccountCredential,
            &format!("{USER}:oauth-refresh"),
        )
        .unwrap();
    assert_eq!(
        reference(&row.keychain_ref),
        want,
        "the stored reference is the refresh token's own item, of the account-credential kind"
    );
    assert_eq!(
        item(&keychain, &format!("{USER}:oauth-refresh")).as_deref(),
        Some("rt-1")
    );
    // the token a launch rebuilds from that reference refreshes with the stored refresh token
    let endpoint: Arc<dyn ::oauth::TokenEndpoint> = Arc::new(AuthorityHttp::new());
    let kc: Arc<dyn Keyring> = keychain.clone();
    let t = engine::sign_in::token::at_launch(endpoint, kc, reference(&row.keychain_ref))
        .expect("rebuilt from the stored reference");
    t.access_token().expect("a refresh");
    assert_eq!(
        a.sent_refresh.lock().unwrap().last().map(String::as_str),
        Some("rt-1"),
        "the refresh reads the item the store names"
    );
}

/// Fact 2. Mutant caught: a second sign-in that keeps its refresh token anywhere but the account's item (the next refresh then sends the
/// old one), or a running token that copies the refresh token at creation instead of reading its item at each refresh.
#[test]
fn a_second_sign_in_of_an_existing_account_feeds_the_next_refresh_without_a_restart() {
    let a = Authority::start();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let smtp = rt.block_on(FakeSmtp::start(USER, ACCESS));
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let (core, dir) = core_at(&a, keychain.clone());
    assert_eq!(phone_sign_in(&core, &a), OAuthSignInState::Done);
    core.run(Command::AddAccountConfigured {
        address: USER.into(),
        display_name: None,
        config: oauth_config(imap.port, smtp.port),
        password: SecretText {
            value: String::new(),
        },
    })
    .expect("added");
    // the account's token as its sync holds it: built once from the stored reference, kept across the second sign-in (no restart)
    let endpoint: Arc<dyn ::oauth::TokenEndpoint> = Arc::new(AuthorityHttp::new());
    let kc: Arc<dyn Keyring> = keychain.clone();
    let running =
        engine::sign_in::token::at_launch(endpoint, kc, reference(&stored_row(&dir).keychain_ref))
            .expect("the running token");
    running.access_token().expect("first refresh");
    assert_eq!(
        a.sent_refresh.lock().unwrap().last().map(String::as_str),
        Some("rt-1")
    );
    // Sign in again: the provider issues a new refresh token
    *a.issue.lock().unwrap() = "rt-new".into();
    assert_eq!(phone_sign_in(&core, &a), OAuthSignInState::Done);
    assert_eq!(
        *a.codes.lock().unwrap(),
        2,
        "two code exchanges: the add and the sign-in again"
    );
    assert_eq!(
        item(&keychain, &format!("{USER}:oauth-refresh")).as_deref(),
        Some("rt-new"),
        "the account's item holds the new token"
    );
    // the access token from the first refresh is short-lived (under the margin): the next use refreshes, with the NEW token
    running.access_token().expect("next refresh");
    assert_eq!(
        a.sent_refresh.lock().unwrap().last().map(String::as_str),
        Some("rt-new"),
        "the next refresh sends the new refresh token"
    );
    assert_eq!(core.accounts().len(), 1, "a second sign-in adds no account");
}

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() {
            return;
        }
        std::thread::sleep(Duration::from_millis(30));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn xoauth2_logins(imap: &FakeImap) -> usize {
    imap.log()
        .iter()
        .filter(|l| l.to_ascii_uppercase().contains("AUTHENTICATE XOAUTH2"))
        .count()
}

/// Fact 3. An account stored by an earlier run, whose refresh token has ended: its sync stops on the refused refresh (a failure the
/// sync tries again only on an action, never on time). The phone's second sign-in, with NO read of any mail list (a list read is such
/// an action, rust_core.rs `inbox_rows`), must bring a new IMAP sign-in with the new token. Broken copy: the resume hook removed
/// (docs/lanes/phonesignin.md, round 7): the sync stays stopped and the test fails at its last wait.
#[test]
fn a_second_sign_in_resumes_a_sync_stopped_by_a_refused_refresh_with_no_list_read() {
    let a = Authority::start();
    *a.refused.lock().unwrap() = Some("rt-1".into());
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let smtp = rt.block_on(FakeSmtp::start(USER, ACCESS));
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    // the Keychain and the store as an earlier run left them: the refresh token (now ended), the client ID, the authority
    let put = |name: String, v: String| {
        StoreSecret::execute(&*keychain, SecretKind::AccountCredential, &name, &Secret::new(v.into_bytes())).unwrap()
    };
    let r = put(format!("{USER}:oauth-refresh"), "rt-1".into());
    put(format!("{USER}:oauth-client"), client_id());
    put(format!("{USER}:oauth-authority"), format!("{}/common/oauth2/v2.0/token", a.base()));
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let stored_ref = format!("{}\u{1f}{}", r.service, r.account);
    let id = store
        .add_account(USER, "Owner", MailProvider::Microsoft, &stored_ref, true, oauth_config(imap.port, smtp.port), 1)
        .unwrap();
    let parts = SignInParts { login_base: a.base(), browser: Arc::new(NoBrowser), mutant: mutant() };
    let core = RustCore::with_sign_in(store, keychain.clone(), detector(), TestTransport::PlainLoopback, parts);
    core.start_stored_accounts();
    wait_until("the refused refresh stops the sync", || {
        core.sync_states().iter().any(|s| s.account_id == id && s.last_error.is_some())
    });
    assert_eq!(xoauth2_logins(&imap), 0, "no IMAP sign-in without a token");
    // Sign in again on the phone: the provider issues a new refresh token, which it accepts
    *a.issue.lock().unwrap() = "rt-new".into();
    assert_eq!(phone_sign_in(&core, &a), OAuthSignInState::Done);
    // no list read, no restart: the sync signs in again by itself, with the new token
    wait_until("a new IMAP sign-in after the sign-in again", || xoauth2_logins(&imap) > 0);
    assert_eq!(
        a.sent_refresh.lock().unwrap().last().map(String::as_str),
        Some("rt-new"),
        "the resumed sync refreshed with the new refresh token"
    );
    assert_eq!(core.accounts().len(), 1, "no second account");
}

/// An account an earlier run stored, whose refresh token has ended (the authority refuses `rt-1`), its sync started and stopped on
/// that refusal. Returns the core, the account id and the folder that holds its store.
fn stopped_account(a: &Arc<Authority>, imap: &FakeImap, smtp_port: u16, browser: Arc<dyn ::oauth::OpenBrowser>) -> (RustCore, String, tempfile::TempDir) {
    stopped_account_with(a, imap, smtp_port, browser, &client_id())
}

/// `stopped_account` with the client ID the account was added with.
fn stopped_account_with(a: &Arc<Authority>, imap: &FakeImap, smtp_port: u16, browser: Arc<dyn ::oauth::OpenBrowser>, stored_client: &str) -> (RustCore, String, tempfile::TempDir) {
    *a.refused.lock().unwrap() = Some("rt-1".into());
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let put = |name: String, v: String| {
        StoreSecret::execute(&*keychain, SecretKind::AccountCredential, &name, &Secret::new(v.into_bytes())).unwrap()
    };
    let r = put(format!("{USER}:oauth-refresh"), "rt-1".into());
    put(format!("{USER}:oauth-client"), stored_client.to_string());
    put(format!("{USER}:oauth-authority"), format!("{}/common/oauth2/v2.0/token", a.base()));
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let stored_ref = format!("{}\u{1f}{}", r.service, r.account);
    let id = store
        .add_account(USER, "Owner", MailProvider::Microsoft, &stored_ref, true, oauth_config(imap.port, smtp_port), 1)
        .unwrap();
    let parts = SignInParts { login_base: a.base(), browser, mutant: mutant() };
    let core = RustCore::with_sign_in(store, keychain, detector(), TestTransport::PlainLoopback, parts);
    core.start_stored_accounts();
    wait_until("the refused refresh stops the sync", || {
        core.sync_states().iter().any(|s| s.account_id == id && s.last_error.is_some())
    });
    assert_eq!(xoauth2_logins(imap), 0, "no IMAP sign-in without a token");
    (core, id, dir)
}

/// Fact 4. The Mac's "Sign in again" on an account whose refresh was refused: the core's own loopback sign-in (StartOAuthSignIn with the
/// default client, the test browser `Follower` following the authority's redirect to the loopback), then, with NO read of any list,
/// a new IMAP sign-in with the new token, and still one account (no "already an account" refusal, no second one). Broken copy: the
/// resume hook removed (docs/lanes/phonesignin.md, round 8).
#[test]
fn the_macs_sign_in_again_on_the_loopback_resumes_the_stopped_sync_with_one_account() {
    let a = Authority::start();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let smtp = rt.block_on(FakeSmtp::start(USER, ACCESS));
    let follower: Arc<dyn ::oauth::OpenBrowser> = Arc::new(Follower { http: Arc::new(AuthorityHttp::new()) });
    let (core, _id, _dir) = stopped_account(&a, &imap, smtp.port, follower);
    *a.issue.lock().unwrap() = "rt-new".into();
    core.run(Command::SetOAuthClient { account_draft_id: USER.into(), provider: OAuthProvider::Microsoft, client_id: client_id() })
        .expect("client set");
    core.run(Command::StartOAuthSignIn { account_draft_id: USER.into() }).expect("the loopback sign-in started");
    wait_until("the Mac's sign-in again is Done", || core.oauth_sign_in_state(USER.into()) == OAuthSignInState::Done);
    wait_until("a new IMAP sign-in after the Mac's sign-in again", || xoauth2_logins(&imap) > 0);
    assert_eq!(
        a.sent_refresh.lock().unwrap().last().map(String::as_str),
        Some("rt-new"),
        "the resumed sync refreshed with the new refresh token"
    );
    assert_eq!(core.accounts().len(), 1, "one account: the sign-in again adds none");
}

/// Fact 5. Sign in again with the account's OWN client ID: an account added with an organisation's own registration (a second test ID,
/// stored in its `<address>:oauth-client` item) is signed in again after a relaunch with NO SetOAuthClient, as the Mac and the phone now
/// do; the core reads that ID back (in_app.rs `restore_stored_client`), so the code exchange and the next refresh both carry it, never
/// the default. Broken copy: the restore removed (docs/lanes/phonesignin.md, round 9): the start is refused with `oauth.no_client_id`.
#[test]
fn a_sign_in_again_uses_the_client_id_the_account_was_added_with() {
    let own = [8, 4, 4, 4, 12].iter().map(|n| "d".repeat(*n)).collect::<Vec<_>>().join("-");
    let a = Authority::start();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let smtp = rt.block_on(FakeSmtp::start(USER, ACCESS));
    let follower: Arc<dyn ::oauth::OpenBrowser> = Arc::new(Follower { http: Arc::new(AuthorityHttp::new()) });
    let (core, _id, _dir) = stopped_account_with(&a, &imap, smtp.port, follower, &own);
    *a.issue.lock().unwrap() = "rt-new".into();
    core.run(Command::StartOAuthSignIn { account_draft_id: USER.into() }).expect("started with the account's own ID, no SetOAuthClient");
    wait_until("the sign-in again is Done", || core.oauth_sign_in_state(USER.into()) == OAuthSignInState::Done);
    wait_until("a new IMAP sign-in after the sign-in again", || xoauth2_logins(&imap) > 0);
    let clients = a.clients.lock().unwrap().clone();
    let code = clients.iter().rev().find(|(g, _)| g == "authorization_code").map(|(_, c)| c.clone());
    assert_eq!(code.as_deref(), Some(own.as_str()), "the code exchange carries the account's own client ID");
    let refresh = clients.iter().rev().find(|(g, _)| g == "refresh_token").map(|(_, c)| c.clone());
    assert_eq!(refresh.as_deref(), Some(own.as_str()), "the next refresh carries the same ID");
    assert!(!clients.iter().any(|(_, c)| c == &client_id()), "the default-shaped ID is never sent");
    assert_eq!(core.accounts().len(), 1);
}
