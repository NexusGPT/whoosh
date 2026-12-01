//! A208 (19 Nov 2026, grant 24): opening a thread of an account (`Command::OpenThread`) starts at most one look at its Sent folder,
//! never while one is in flight and not again within SYNC_SENT_OPEN_GAP_S after the previous one ended; the act returns at once (the look's
//! answer arrives by event). Its own test binary: the pace here keeps the timed look out of the way (one minute) and a short gap.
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

/// A password account an earlier run stored, started and listening on INBOX; INBOX holds one message (`Message-ID: <1@example.test>`).
fn listening(imap: &FakeImap) -> (RustCore, String, tempfile::TempDir) {
    imap.seed("INBOX", 1);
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
    (core, id, dir)
}

/// The reply another device sent: in Sent, answering the INBOX message.
#[allow(dead_code)] // shared with sync_sent_look.rs; this file sends no reply
fn reply_raw() -> Vec<u8> {
    "From: Owner <owner@example.test>\r\nTo: sender1@example.test\r\nSubject: Re: Message 1\r\nMessage-ID: <reply-1@phone.example.test>\r\nIn-Reply-To: <1@example.test>\r\nReferences: <1@example.test>\r\nDate: Sat, 07 Nov 2026 11:00:00 +0000\r\n\r\nSent from the other device.\r\n".as_bytes().to_vec()
}

fn count(imap: &FakeImap, what: &str) -> usize {
    imap.log().iter().filter(|l| l.contains(what)).count()
}

/// Test 3. The fake holds its STATUS answer two seconds: the act still returns within INTERACTION_COMMIT_MS, and so does the thread's
/// read; a second act while the look is held, and a third within the gap after it, start no look; one after the gap starts one.
/// Broken copies: the in-flight check removed (the second act starts a second look); the gap check removed (the third act starts one).
#[test]
fn opening_a_thread_returns_at_once_and_starts_at_most_one_look() {
    engine::sync::set_look_timing_for_test(Duration::from_secs(60), Duration::from_millis(1500));
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (core, id, _dir) = listening(&imap);
    let row = core
        .inbox(own_list(&id))
        .into_iter()
        .next()
        .expect("the INBOX message is listed");
    assert_eq!(
        count(&imap, "STATUS \"Sent\""),
        0,
        "no timed look yet (one minute)"
    );
    wait_until("the look loop runs", || engine::sync::look_listening(&id)); // its wake is registered: an act now reaches it
    imap.with(|s| s.status_hold_ms = 2_000);
    let budget = Duration::from_millis(contracts::constants::INTERACTION_COMMIT_MS);
    let t0 = Instant::now();
    core.run(Command::OpenThread {
        thread_id: row.thread_id.clone(),
    })
    .expect("the thread opens");
    assert!(
        t0.elapsed() < budget,
        "the act returns at once: {:?}",
        t0.elapsed()
    );
    let t1 = Instant::now();
    assert!(
        core.thread(row.thread_id.clone()).is_some(),
        "the thread reads"
    );
    assert!(
        t1.elapsed() < budget,
        "the thread's read does not wait for the look: {:?}",
        t1.elapsed()
    );
    wait_until("the act's look asked", || {
        count(&imap, "STATUS \"Sent\"") == 1
    });
    core.run(Command::OpenThread {
        thread_id: row.thread_id.clone(),
    })
    .expect("opened again");
    std::thread::sleep(Duration::from_millis(2_300)); // the held answer (two seconds) has come: the look ended, the gap runs
    core.run(Command::OpenThread {
        thread_id: row.thread_id.clone(),
    })
    .expect("opened within the gap");
    std::thread::sleep(Duration::from_millis(300));
    assert_eq!(
        count(&imap, "STATUS \"Sent\""),
        1,
        "an act while the look is held, or within the gap after it, starts none"
    );
    imap.with(|s| s.status_hold_ms = 0);
    std::thread::sleep(Duration::from_millis(1_600)); // the gap has passed
    core.run(Command::OpenThread {
        thread_id: row.thread_id.clone(),
    })
    .expect("opened after the gap");
    wait_until("one more look after the gap", || {
        count(&imap, "STATUS \"Sent\"") == 2
    });
}
