//! unit N1d (the lead's rulings of 29 Nov 12:49): a sync failure keeps the server's own response code of a refused sign-in, so the phone can tell
//! "the sign-in is refused" (it posts "Sign in again") from "the server or the network is unreachable" (it posts nothing by itself).
//! - A NO at the sign-in step (LOGIN, or AUTHENTICATE: the same step, `Step::ImapLogin`) keeps its RFC 5530 code in `ActionFailed.code`, whatever it
//!   is; a NO with no code at that step is `AUTHENTICATIONFAILED`.
//! - Any other failure (a server that cannot be reached) carries no sign-in code.
//! Written before the code: red on the base 243f0fb58, where `core_err` writes `code: None` for every IMAP failure. Runs against the in-process fake
//! (tests/support) and, for the codes the fake does not send, a ten-line scripted server of this file; no real server. The lead runs
//! `cargo test -p sync-imap --test n1d_sign_in_code 2>&1`.
mod support;

use std::time::Duration;

use contracts::CoreError;
use support::*;
use sync_imap::*;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};

const WITHIN: Duration = Duration::from_secs(10);

/// The failure an adapter on `port` meets when it lists the folders (its first act opens the session).
async fn failure_on(port: u16, password: &str) -> contracts::ActionFailed {
    let cfg = ImapConfig {
        account_id: "acct-n1d".into(), account_name: "Owner".into(), host: "127.0.0.1".into(), port, security: Security::PlainLoopbackOnly,
        username: "owner@example.test".into(), auth: Auth::Password(password.into()), extra_roots_der: Vec::new(), limits: limits(),
    };
    let a = ImapAdapter::new(cfg);
    match tokio::time::timeout(WITHIN, a.list_folders()).await.expect("the adapter answers within ten seconds") {
        Err(CoreError::Action { failure }) => failure,
        other => panic!("a failed sign-in is an Action failure: {other:?}"),
    }
}

/// A server that greets, lists its capabilities and answers LOGIN with `answer` (after the tag): enough for the adapter to reach the sign-in step.
async fn scripted(answer: &'static str) -> u16 {
    let l = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let port = l.local_addr().unwrap().port();
    tokio::spawn(async move {
        while let Ok((sock, _)) = l.accept().await {
            tokio::spawn(async move {
                let (r, mut w) = sock.into_split();
                let mut r = BufReader::new(r);
                let _ = w.write_all(b"* OK [CAPABILITY IMAP4rev1] ready\r\n").await;
                let mut line = String::new();
                while r.read_line(&mut line).await.map(|n| n > 0).unwrap_or(false) {
                    let tag = line.split_whitespace().next().unwrap_or("*").to_string();
                    let cmd = line.split_whitespace().nth(1).unwrap_or("").to_ascii_uppercase();
                    let out = match cmd.as_str() {
                        "CAPABILITY" => format!("* CAPABILITY IMAP4rev1\r\n{tag} OK done\r\n"),
                        "LOGIN" => format!("{tag} {answer}\r\n"),
                        _ => format!("{tag} OK done\r\n"),
                    };
                    if w.write_all(out.as_bytes()).await.is_err() { break; }
                    line.clear();
                }
            });
        }
    });
    port
}

/// A refused sign-in says so in its code: the fake's NO [AUTHENTICATIONFAILED] for a wrong password, and a NO with no code at the login step.
/// Broken copy (red): in sync-imap adapter.rs `core_err`, the code written back as `code: None`.
#[tokio::test(flavor = "multi_thread")]
async fn a_refused_login_says_its_code() {
    let srv = FakeImap::start().await;
    let f = failure_on(srv.port, "not-the-password").await;
    assert_eq!(f.code.as_deref(), Some("AUTHENTICATIONFAILED"), "a wrong password: {f:?}");
    assert!(!f.retryable, "a refused sign-in is not tried again by itself: {f:?}");
    let port = scripted("NO sign-in refused").await;
    let f = failure_on(port, "app-password").await;
    assert_eq!(f.code.as_deref(), Some("AUTHENTICATIONFAILED"), "a NO with no code at the login step: {f:?}");
}

/// A NO at the login step that carries ANOTHER code keeps that code: the phone posts nothing for it.
/// Broken copy (red): in adapter.rs, every NO at the login step written as AUTHENTICATIONFAILED.
#[tokio::test(flavor = "multi_thread")]
async fn a_login_no_with_another_code_keeps_it() {
    let port = scripted("NO [UNAVAILABLE] the server is busy, try later").await;
    let f = failure_on(port, "app-password").await;
    assert_eq!(f.code.as_deref(), Some("UNAVAILABLE"), "{f:?}");
}

/// The control: a server that cannot be reached carries no sign-in code (and is tried again by itself). Green on the base.
#[tokio::test(flavor = "multi_thread")]
async fn an_unreachable_server_says_no_sign_in_code() {
    let port = { let l = std::net::TcpListener::bind("127.0.0.1:0").unwrap(); l.local_addr().unwrap().port() };
    let f = failure_on(port, "app-password").await;
    assert!(!matches!(f.code.as_deref(), Some("AUTHENTICATIONFAILED" | "AUTHORIZATIONFAILED" | "EXPIRED")), "no sign-in code: {f:?}");
    assert!(f.retryable, "an unreachable server is tried again: {f:?}");
}
