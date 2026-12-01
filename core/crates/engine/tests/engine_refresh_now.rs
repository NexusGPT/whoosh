//! Unit P2 (24 Nov 2026, the lead's rulings P2.1, P2.2, P2.6): the phone's pull asks the engine to "check the server now"
//! (`WhooshCore::check_server_now`). The call wakes each listening account's own loop (the worker behind its IDLE connection: no second
//! connection, no new login), answers when that check ended or failed, and is bound by REFRESH_WAIT_S. An account with no listening
//! connection (still at its first fetch, offline, failed, signed out, unknown) answers at once with its state. Two calls at the same time
//! make one check. On loopback only: sync-imap's IMAP fake with made-up mail; no outside network, no real account.
//! Ruling P2.8 (24 Nov 2026): the call is a plain BLOCKING one (UniFFI 0.29's Swift for an async method of the interface does not compile
//! in Swift 6 mode). Every test calls it from its own thread, never from a runtime's: the test's thread, or a thread it spawns.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;

use std::sync::{Arc, Barrier};
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::{RustCore, SyncPhase, TestTransport};
use imap_fakes::{Fault, FakeImap};
use secrets::{MemoryKeychain, Namespace, Secret, SecretKind, StoreSecret};
use store::Store;

const USER: &str = "owner@example.test";
const PW: &str = "app-password"; // the IMAP fake's own made-up password
const WAIT: Duration = Duration::from_secs(25);
/// "At once": an answer that needs no server comes well inside the owner's 50 ms budget for any operation.
const AT_ONCE: Duration = Duration::from_millis(50);

fn detector() -> Box<dyn engine::Detect> {
    Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default()))
}

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() {
            return;
        }
        std::thread::sleep(Duration::from_millis(40));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn config(imap_port: u16) -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(),
        imap_port,
        imap_security: ConnectionSecurity::Ssl,
        smtp_host: "127.0.0.1".into(),
        smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls,
        username: USER.into(),
        smtp_username: USER.into(),
        auth_method: AuthMethod::Password,
        source: DetectionSource::Manual,
    }
}

/// How many messages of the account the store holds in INBOX (the store's own read, not a list query).
fn in_inbox(core: &RustCore, id: &str) -> usize {
    core.store().uids_in_folder(id, "INBOX").unwrap().len()
}

/// A stored password account (the given password) on the fake, started; INBOX holds one made-up message.
fn started(imap: &FakeImap, password: &str) -> (RustCore, String, tempfile::TempDir) {
    imap.seed("INBOX", 1);
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let r = StoreSecret::execute(&*keychain, SecretKind::AccountCredential, USER, &Secret::new(password.as_bytes().to_vec())).unwrap();
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let id = store
        .add_account(USER, "Owner", MailProvider::Imap, &format!("{}\u{1f}{}", r.service, r.account), false, config(imap.port), 1)
        .unwrap();
    let core = RustCore::with_parts(store, keychain, detector(), TestTransport::PlainLoopback);
    core.start_stored_accounts();
    (core, id, dir)
}

fn listening(imap: &FakeImap) -> (RustCore, String, tempfile::TempDir) {
    let (core, id, dir) = started(imap, PW);
    wait_until("the account listens", || core.sync_phase(&id) == Some(SyncPhase::Listening));
    wait_until("its IDLE runs", || imap.with(|s| s.idle_starts) >= 1);
    (core, id, dir)
}

fn count(imap: &FakeImap, what: &str) -> usize {
    imap.log().iter().filter(|l| l.contains(what)).count()
}

/// One resync of a folder by the engine: `SELECT "INBOX" (QRESYNC (...))` on a QRESYNC server (the fake's default), the CHANGEDSINCE
/// fetch on a CONDSTORE one; a first fetch or a body download sends neither.
fn resyncs(imap: &FakeImap) -> usize {
    count(imap, "INBOX\" (QRESYNC (") + count(imap, "CHANGEDSINCE")
}

/// The blocking call, from the caller's own thread (not a runtime's), timed.
fn check(core: &RustCore, ids: Vec<String>) -> (Vec<ServerCheckAnswer>, Duration) {
    let t0 = Instant::now();
    let out: Vec<ServerCheckAnswer> = core.check_server_now(ids);
    (out, t0.elapsed())
}

fn outcome_of(answers: &[ServerCheckAnswer], id: &str) -> ServerCheck {
    let mine: Vec<&ServerCheckAnswer> = answers.iter().filter(|a| a.account_id == id).collect();
    assert_eq!(mine.len(), 1, "one answer per account asked: {answers:?}");
    mine[0].outcome
}

/// Test 1. A mail the server holds but its IDLE never announced (the fake's `seed` stores it silently) is in the store when the call
/// answers: the call woke the account's waiting loop at once (well before REFRESH_WAIT_S), the loop asked the server on the connection it
/// already holds (no new LOGIN), and the answer came after that check ended. An empty list asks every account. Broken copies: the call
/// answering Checked without waking the loop (the new mail is not stored); the call waiting for the bound instead of the check's end.
#[test]
fn the_call_wakes_the_waiting_loop_and_answers_when_its_check_ended() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (core, id, _dir) = listening(&imap);
    wait_until("the first message is listed", || in_inbox(&core, &id) == 1);
    let logins0 = count(&imap, "LOGIN");
    imap.seed("INBOX", 1); // on the server, never announced by IDLE
    std::thread::sleep(Duration::from_millis(300));
    assert_eq!(in_inbox(&core, &id), 1, "with no call, the silent mail is not fetched (the fake's IDLE never told)");

    let (answers, took) = check(&core, vec![id.clone()]);
    assert_eq!(outcome_of(&answers, &id), ServerCheck::Checked, "the listening account was checked");
    assert!(took < Duration::from_secs(2), "the loop was woken at once and answered at its check's end, not at the bound: {took:?}");
    assert_eq!(in_inbox(&core, &id), 2, "the new mail is stored when the call answers");
    assert_eq!(count(&imap, "LOGIN"), logins0, "no new login: the check runs on the account's own connections");

    let (all, _) = check(&core, vec![]);
    assert_eq!(all.len(), 1, "an empty list asks every account: {all:?}");
    assert_eq!(outcome_of(&all, &id), ServerCheck::Checked);
}

/// Test 2. Two calls at the same time make one check: the server sees one resync of INBOX and both callers get the same answer. The fake
/// answers each command after 150 ms, so the check is still asked or running when the second call arrives, which joins it. Broken copy:
/// each call asks its own check (two resyncs).
#[test]
fn two_calls_at_the_same_time_make_one_check() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (core, id, _dir) = listening(&imap);
    let core = Arc::new(core);
    std::thread::sleep(Duration::from_millis(300));
    imap.seed("INBOX", 1);
    imap.with(|s| s.latency_ms = 150);
    let before = resyncs(&imap);
    let gate = Arc::new(Barrier::new(2));
    let callers: Vec<_> = (0..2)
        .map(|_| {
            let (core, gate, id) = (core.clone(), gate.clone(), id.clone());
            std::thread::spawn(move || {
                gate.wait();
                check(&core, vec![id]).0
            })
        })
        .collect();
    let answers: Vec<Vec<ServerCheckAnswer>> = callers.into_iter().map(|h| h.join().unwrap()).collect();
    imap.with(|s| s.latency_ms = 0);
    for a in &answers {
        assert_eq!(outcome_of(a, &id), ServerCheck::Checked, "both callers are answered by the one check");
    }
    assert_eq!(resyncs(&imap) - before, 1, "two calls at the same time make one check of INBOX");
    assert_eq!(in_inbox(&core, &id), 2, "the one check stored the new mail");
}

/// Test 3. An account with no listening connection answers at once with its state, and no error: still at its first fetch, offline (its
/// IDLE connection lost and reconnecting), failed (a refused sign-in) and an id the core does not hold. Broken copy: the call waiting for
/// the bound on such an account (it answers after REFRESH_WAIT_S).
#[test]
fn an_account_with_no_connection_answers_at_once_with_its_state() {
    let rt = tokio::runtime::Runtime::new().unwrap();

    // still at its first fetch: every command of the fake is slow, so the first screen takes seconds
    let slow = rt.block_on(FakeImap::start());
    slow.with(|s| s.latency_ms = 400);
    let (core, id, _d1) = started(&slow, PW);
    wait_until("the first fetch runs", || core.sync_phase(&id) == Some(SyncPhase::Fetching));
    let (a, took) = check(&core, vec![id.clone()]);
    assert_eq!(outcome_of(&a, &id), ServerCheck::FirstFetch);
    assert!(took < AT_ONCE, "first fetch answered at once: {took:?}");
    drop(core);

    // offline: the IDLE connection is lost and every new IDLE meets a BYE, so the account waits to reconnect
    let flaky = rt.block_on(FakeImap::start());
    let (core, id, _d2) = listening(&flaky);
    flaky.fault(Fault::bye("IDLE", "made-up server going down").times(1000));
    flaky.drop_idle();
    wait_until("the account says new mail is paused", || {
        core.sync_states().iter().any(|s| s.account_id == id && s.provider_status_words.as_deref().is_some_and(|w| w.contains("paused")))
    });
    let (a, took) = check(&core, vec![id.clone()]);
    assert_eq!(outcome_of(&a, &id), ServerCheck::Offline);
    assert!(took < AT_ONCE, "offline answered at once: {took:?}");
    drop(core);

    // failed: the server refuses the sign-in (a made-up wrong password)
    let strict = rt.block_on(FakeImap::start());
    let (core, id, _d3) = started(&strict, "not-the-password");
    wait_until("the sign-in is refused", || matches!(core.sync_phase(&id), Some(SyncPhase::Failed(_))));
    let (a, took) = check(&core, vec![id.clone(), "acct-nobody".into()]);
    assert_eq!(outcome_of(&a, &id), ServerCheck::NotSyncing);
    assert_eq!(outcome_of(&a, "acct-nobody"), ServerCheck::NotSyncing, "an unknown account answers too, with no error");
    assert!(took < AT_ONCE, "a failed account answered at once: {took:?}");
}

/// Test 4. The bound holds with a server that never answers: once the account listens, the made-up server holds every answer for a
/// minute; the call answers TimedOut after REFRESH_WAIT_S and not much later. The call blocks only the thread that makes it (a thread
/// of the test's, as the phone makes it on a detached task, never its main thread): that thread is still held while this one goes on.
/// Broken copies: no bound (the call waits for the server's minute); an answer before the check ended or timed out.
#[test]
fn the_bound_holds_with_a_server_that_never_answers() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (core, id, _dir) = listening(&imap);
    std::thread::sleep(Duration::from_millis(300));
    imap.with(|s| s.latency_ms = 60_000);
    let bound = Duration::from_secs(contracts::constants::REFRESH_WAIT_S);

    let core = Arc::new(core);
    let t0 = Instant::now();
    let caller = {
        let (core, id) = (core.clone(), id.clone());
        std::thread::spawn(move || -> Vec<ServerCheckAnswer> { core.check_server_now(vec![id]) })
    };
    std::thread::sleep(Duration::from_millis(500));
    assert!(!caller.is_finished(), "a server that never answers cannot have answered yet: the calling thread is still held");
    let answers = caller.join().unwrap();
    let took = t0.elapsed();
    assert_eq!(outcome_of(&answers, &id), ServerCheck::TimedOut);
    assert!(took >= bound - Duration::from_millis(100), "answered after the bound, not before: {took:?}");
    assert!(took < bound + Duration::from_secs(2), "answered at the bound, not after the server's minute: {took:?}");
}
