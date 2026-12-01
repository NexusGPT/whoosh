//! A208 (19 Nov 2026, grant 24): a listening account looks at its Sent folder every SYNC_SENT_CHECK_S (one STATUS on a pooled session, no
//! SELECT) and reads it only when a counter changed (sync.rs `look_loop`, `look_once`). A reply another device sends lands in the server's
//! Sent (round 19, J7-shared: the phone's reply never reached the Mac's thread); it must reach this device's thread. The pace is shortened
//! for the tests (`set_look_timing_for_test`). On loopback only: sync-imap's IMAP fake; no outside network, no real account.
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
fn reply_raw() -> Vec<u8> {
    "From: Owner <owner@example.test>\r\nTo: sender1@example.test\r\nSubject: Re: Message 1\r\nMessage-ID: <reply-1@phone.example.test>\r\nIn-Reply-To: <1@example.test>\r\nReferences: <1@example.test>\r\nDate: Sat, 07 Nov 2026 11:00:00 +0000\r\n\r\nSent from the other device.\r\n".as_bytes().to_vec()
}

fn count(imap: &FakeImap, what: &str) -> usize {
    imap.log().iter().filter(|l| l.contains(what)).count()
}

#[derive(Default)]
struct Heard(std::sync::Mutex<Vec<CoreEvent>>);
impl EventSink for Heard {
    fn on_event(&self, event: CoreEvent) {
        self.0.lock().unwrap().push(event)
    }
}

fn quick() {
    engine::sync::set_look_timing_for_test(Duration::from_millis(300), Duration::from_millis(300));
}

/// Test 1. A reply another device puts in Sent reaches the store and joins its thread within the look's interval, with NO list read and
/// no act; it raises no arrival notice and moves no unread count (its own reply is not new mail). Broken copies: the look's roles hold
/// INBOX instead of Sent (`LOOKED_AT`): the reply never arrives; the arrival path screening every folder as INBOX (junk_filter.rs
/// `store_arrivals`: `if is_inbox(d, account, folder) {` made `if true || is_inbox(d, account, folder) {`): the reply raises an arrival notice.
#[test]
fn a_reply_another_device_puts_in_sent_reaches_its_thread_within_the_interval() {
    quick();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (core, id, _dir) = listening(&imap);
    let row = core
        .inbox(own_list(&id))
        .into_iter()
        .next()
        .expect("the INBOX message is listed");
    let heard = Arc::new(Heard::default());
    core.subscribe(StreamKind::Inbox, heard.clone());
    let unread_before: Vec<(String, u32)> = core
        .counts()
        .tabs
        .iter()
        .map(|t| (t.tab_id.clone(), t.unread))
        .collect();
    // the first look has read the (empty) Sent folder and stored its position (looks run one after another, so a second STATUS means the
    // first look ended): the reply then comes as a change set's new message, a live arrival. Added before that, it would come in the first
    // read with no stored position, which scores and announces nothing (sync.rs `apply_changes`, Reset), and the notice check could not fail.
    wait_until("the first look ended", || {
        count(&imap, "STATUS \"Sent\"") >= 2
    });
    imap.add_raw("Sent", reply_raw());
    wait_until("the reply in the thread", || {
        core.thread(row.thread_id.clone())
            .is_some_and(|t| t.message_ids.len() == 2)
    });
    let t = core.thread(row.thread_id.clone()).unwrap();
    let folders: Vec<String> = t
        .message_ids
        .iter()
        .filter_map(|m| core.message(m.clone()))
        .map(|m| m.folder)
        .collect();
    assert!(
        folders.iter().any(|f| f == "Sent"),
        "the reply is stored from Sent: {folders:?}"
    );
    // a reply the person sent is not new mail: no arrival notice (no banner, no sound, no notch), no unread count moves. The notice is
    // sent just after the write the thread read above already sees (junk_filter.rs `store_arrivals`): wait for it before counting.
    std::thread::sleep(Duration::from_millis(300));
    let arrivals = heard
        .0
        .lock()
        .unwrap()
        .iter()
        .filter(|e| matches!(e, CoreEvent::ArrivalNotice { .. }))
        .count();
    assert_eq!(arrivals, 0, "a Sent arrival raises no arrival notice");
    let unread_after: Vec<(String, u32)> = core
        .counts()
        .tabs
        .iter()
        .map(|t| (t.tab_id.clone(), t.unread))
        .collect();
    assert_eq!(
        unread_after, unread_before,
        "a Sent arrival changes no tab's unread count"
    );
}

/// Test 2. An unchanged Sent folder costs one STATUS per look and no SELECT: after the first look read it once, four more looks select
/// nothing. Broken copy: every look reads the folder (`let changed = true;` in `look_once`).
#[test]
fn an_unchanged_sent_folder_is_asked_by_status_and_never_selected_again() {
    quick();
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    let (_core, _id, _dir) = listening(&imap);
    wait_until("the first look", || count(&imap, "STATUS \"Sent\"") >= 1);
    std::thread::sleep(Duration::from_millis(400)); // the first look's read of the folder (no counters known yet) ends
    let (status0, select0) = (
        count(&imap, "STATUS \"Sent\""),
        count(&imap, "SELECT \"Sent\""),
    );
    wait_until("four more looks", || {
        count(&imap, "STATUS \"Sent\"") >= status0 + 4
    });
    assert_eq!(
        count(&imap, "SELECT \"Sent\""),
        select0,
        "an unchanged Sent folder is never selected again"
    );
}
