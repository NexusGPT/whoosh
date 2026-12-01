//! unit N1d (the lead's ruling 5 of 29 Nov 12:49): the notice's "Retry" on a failed send is the engine's existing `Command::SendNow` on THE SAME
//! outbox entry (contracts command.rs:163; outbox_tick.rs `send_now`; the outbox's `may_deliver` admits Failed). A GUARD of existing behaviour:
//! green on the base is its expected result (no engine change in N1d for it). Through the real core, its outbox timer and the real sender,
//! against the in-process IMAP fake and the staged SMTP server (send/tests/staged/mod.rs; 127.0.0.1 only), copied from engine_send_retry.rs.
//! The lead runs `cargo test -p engine --test engine_send_now_failed 2>&1`.
#![allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;
#[allow(dead_code, unused_imports)]
#[path = "../../sync-imap/tests/support/mod.rs"]
mod imap_fakes;
#[path = "../../send/tests/staged/mod.rs"]
mod staged;

use std::sync::atomic::Ordering;
use std::sync::Arc;
use std::time::{Duration, Instant};

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::{RustCore, SyncPhase, TestTransport};
use imap_fakes::FakeImap;
use secrets::{MemoryKeychain, Namespace};
use staged::{BreakAt, How, StagedSmtp};
use store::Store;

const USER: &str = "owner@example.test";
const PW: &str = "app-password";
const WAIT: Duration = Duration::from_secs(contracts::constants::SEND_RETRY_START_S + 30);

fn wait_for<T: std::fmt::Debug>(what: &str, mut read: impl FnMut() -> T, ok: impl Fn(&T) -> bool) -> T {
    let t0 = Instant::now();
    loop {
        let v = read();
        if ok(&v) { return v; }
        if t0.elapsed() >= WAIT { panic!("never reached within {WAIT:?}: {what}; last read: {v:?}"); }
        std::thread::sleep(Duration::from_millis(100));
    }
}
fn config(imap_port: u16, smtp_port: u16) -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}
fn state(core: &RustCore, entry: &str) -> serde_json::Value {
    core.state(format!("outbox/{entry}/send_state")).map(|s| serde_json::from_str(&s).expect("send_state is JSON")).unwrap_or(serde_json::Value::Null)
}
/// A core with one account on the IMAP fake and the staged SMTP server, and one message sent at once (SendNow).
fn sent_once(smtp: &StagedSmtp) -> (RustCore, String, tempfile::TempDir, FakeImap, tokio::runtime::Runtime) {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let imap = rt.block_on(FakeImap::start());
    imap.seed("INBOX", 1);
    let db = tempfile::tempdir().unwrap();
    let keys = Arc::new(MemoryKeychain::new(Namespace::rig()));
    let det: Box<dyn engine::Detect> = Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default()));
    let core = RustCore::with_parts(Store::open(&db.path().join("whoosh.sqlite")).unwrap(), keys, det, TestTransport::PlainLoopback);
    let id = core.run(Command::AddAccountConfigured { address: USER.into(), display_name: Some("Owner".into()), config: config(imap.port, smtp.port), password: SecretText { value: PW.into() } })
        .expect("added").created_id.unwrap();
    wait_for("listening", || core.sync_phase(&id), |p| *p == Some(SyncPhase::Listening));
    let draft = core.run(Command::SaveDraft { from_account_id: None, to: vec!["friend@example.test".into()], cc: vec![], subject: "Re: the quote".into(), body: "Yes, that works.".into(), reply_to_thread_id: None })
        .expect("saved").created_id.unwrap();
    let entry = core.run(Command::Send { draft_id: draft }).expect("queued").created_id.unwrap();
    let _ = core.run(Command::SendNow { outbox_id: entry.clone() });   // its failure is the entry's state, read below
    (core, entry, db, imap, rt)
}

#[test]
fn a_failed_entry_sent_now_leaves_once() {
    // a break after the body: the entry is Failed with no next try of its own (engine_send_retry.rs b), then the server works again
    let smtp = StagedSmtp::start(BreakAt::AfterData, How::Reset, 1);
    let (core, entry, _db, _imap, _rt) = sent_once(&smtp);
    let failed = wait_for("failed after the body", || state(&core, &entry), |v| v["state"] == "failed");
    assert!(failed["next_try_ms"].is_null(), "no try of its own: {failed}");
    assert_eq!(smtp.mail_sessions(), 1);
    // the notice's Retry: SendNow on the same entry
    core.run(Command::SendNow { outbox_id: entry.clone() }).expect("a failed entry may be sent now");
    let sent = wait_for("sent after the retry", || state(&core, &entry), |v| v["state"] == "sent");
    assert_eq!(sent["attempts"], 2, "{sent}");
    std::thread::sleep(Duration::from_millis(3 * contracts::constants::OUTBOX_TICK_MS));
    assert_eq!(smtp.mail_sessions(), 2, "the retry delivered once, and nothing after it");
    assert!(core.run(Command::SendNow { outbox_id: entry.clone() }).is_err(), "a sent entry is refused in words");
}
