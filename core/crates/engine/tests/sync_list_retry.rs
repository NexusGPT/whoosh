//! A208 (19 Nov 2026, grant 20): a list read that names a failed account spends its retry AT MOST ONCE per failure (sync.rs
//! `retry_on_list_read`). The app re-reads the list on every core change event and a failure is one: with a retry on every read, a refused
//! sign-in was asked again about 12 times a second while the account's own list was shown (checks/phonesignin-check.py MAC-7, run 14d:
//! 1409 refused in two minutes). Both tests are red on the code before the rule (rust_core.rs `inbox_rows` calling `retry_now` on every read).
//! On loopback only: sync-imap's IMAP fake; no outside network, no real account.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;

use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::{RustCore, SyncPhase, TestTransport};
use imap_fakes::FakeImap;
use secrets::{MemoryKeychain, Namespace, Secret, SecretKind, StoreSecret};
use store::Store;

const USER: &str = "owner@example.test";
const PW: &str = "app-password"; // the IMAP fake's own password
const WAIT: Duration = Duration::from_secs(25);

fn detector() -> Box<dyn engine::Detect> {
    Box::new(autoconfig::Detector::new(
        FakeHttp::default(),
        FakeDns::default(),
        FakeProbe::default(),
    ))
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

fn own_list(id: &str) -> InboxQuery {
    InboxQuery {
        tab_id: "primary".into(),
        account_id: Some(id.to_string()),
        label_id: None,
        mailbox: None,
        account_ids: vec![],
        filters: vec![],
        smart_folder_id: None,
    }
}

fn logins(imap: &FakeImap) -> usize {
    imap.log()
        .iter()
        .filter(|l| l.to_ascii_uppercase().contains(" LOGIN "))
        .count()
}

/// Test a. A password account an earlier run stored, synced and listening; the server then refuses its password and the account is
/// paused and resumed, so its new run signs in, is refused (a failure the clock does not retry) and waits. Fifty reads of the account's
/// own list, as the app makes on every change event: exactly ONE sign-in more than the refused one, the first read's.
/// Red before the rule: every read asks the server again (one sign-in per read).
#[test]
fn fifty_list_reads_after_a_refused_sign_in_ask_the_server_once() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 2);
    let keychain = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let r = StoreSecret::execute(
        &*keychain,
        SecretKind::AccountCredential,
        USER,
        &Secret::new(PW.as_bytes().to_vec()),
    )
    .unwrap();
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    let id = store
        .add_account(
            USER,
            "Owner",
            MailProvider::Imap,
            &format!("{}\u{1f}{}", r.service, r.account),
            false,
            config(imap.port),
            1,
        )
        .unwrap();
    let core = RustCore::with_parts(store, keychain, detector(), TestTransport::PlainLoopback);
    core.start_stored_accounts();
    wait_until("the account listens", || {
        core.sync_phase(&id) == Some(SyncPhase::Listening)
    });
    imap.with(|s| s.refuse_login = Some("Invalid credentials".into()));
    core.run(Command::PauseAccount {
        account_id: id.clone(),
        paused: true,
    })
    .expect("paused");
    core.run(Command::PauseAccount {
        account_id: id.clone(),
        paused: false,
    })
    .expect("resumed");
    wait_until("the refused sign-in", || {
        matches!(core.sync_phase(&id), Some(SyncPhase::Failed(_)))
    });
    std::thread::sleep(Duration::from_millis(500)); // the background readers kicked by the failure settle first
    let before = logins(&imap);
    for _ in 0..50 {
        let _ = core.inbox(own_list(&id));
        std::thread::sleep(Duration::from_millis(20));
    }
    wait_until("the first read's sign-in", || logins(&imap) > before);
    std::thread::sleep(Duration::from_millis(800)); // any further sign-in would land in this time
    assert_eq!(
        logins(&imap),
        before + 1,
        "fifty list reads: exactly one sign-in more than the refused one"
    );
    assert!(
        matches!(core.sync_phase(&id), Some(SyncPhase::Failed(_))),
        "the account still waits for the person"
    );
}

/// Test b. The rule for every kind of failure, on the run's own wait (the callbacks `run_account` gives the sync engine): a refused
/// sign-in that waits for the person, AND a server out of reach whose wait ends by itself (its timer, SYNC_BACKOFF_MAX_MS: too long
/// for a test, so the wait's end is played): each failure gets ONE list-read retry; the retry it woke that fails again gets none; a wait
/// that ended by itself and a real act (`retry_now`: Sign in again) each give the next failure its first retry back (a success clears
/// it too: sync.rs `list_retry_clear` at Outcome::Complete, test a's resumed account would show it).
/// Red before the rule: `retry_on_list_read` did not exist; every list read called `retry_now`.
#[test]
fn a_list_read_spends_its_retry_once_per_failure_for_every_kind_of_failure() {
    use engine::sync::{list_retry_wait_for_test as wait, retry_now, retry_on_list_read};
    let id = "list-retry-test-account";
    let asked = |n: usize| (0..n).filter(|_| retry_on_list_read(id)).count();
    assert_eq!(
        asked(5),
        0,
        "an account that is not waiting after a failure: no read asks"
    );
    wait(id, true); // the first failure: the run waits
    assert_eq!(
        asked(50),
        1,
        "fifty reads: the first asks, the others do nothing"
    );
    wait(id, false); // the read's ask woke the run ...
    wait(id, true); // ... and its try failed again (a refused sign-in): no list read asks for this failure
    assert_eq!(asked(50), 0, "the retry the read woke failed: later reads do nothing until the wait ends or the person acts");
    wait(id, false); // a server out of reach: the wait ended by itself (its timer) ...
    wait(id, true); // ... and the timer's try failed: a NEW failure
    assert_eq!(
        asked(50),
        1,
        "a wait that ended by itself gives the next failure its first retry"
    );
    retry_now(id); // a real act of the person (Sign in again)
    wait(id, false);
    wait(id, true);
    assert_eq!(
        asked(50),
        1,
        "a real act gives the next failure its first retry"
    );
    wait(id, false);
    assert_eq!(asked(5), 0, "the run is not waiting: no read asks");
}
