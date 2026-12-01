//! detect-ios point 1: every detection writes one line to core.log (beside the store), through the WhooshCore entry the app calls.
//! The line names each step with a class word and never holds the address, its domain, a URL or a server's name.
//! Stub ports only (the autoconfig test fakes, reused by path): nothing reaches the network.
#[allow(dead_code, unused_imports)]
#[path = "../../autoconfig/tests/support/mod.rs"]
mod detect_fakes;

use std::sync::Arc;

use contracts::*;
use detect_fakes::{FakeDns, FakeHttp, FakeProbe};
use engine::{RustCore, TestTransport};
use secrets::{MemoryKeychain, Namespace};
use store::Store;

fn core_with(detector: Box<dyn engine::Detect>) -> (RustCore, tempfile::TempDir) {
    let dir = tempfile::tempdir().unwrap();
    let store = Store::open(&dir.path().join("whoosh.sqlite")).unwrap();
    (RustCore::with_parts(store, Arc::new(MemoryKeychain::new(Namespace::rig())), detector, TestTransport::PlainLoopback), dir)
}

/// The `detect:` lines of the core.log beside the store, each without its leading time.
fn detect_lines(dir: &tempfile::TempDir) -> Vec<String> {
    let text = std::fs::read_to_string(dir.path().join("core.log")).unwrap_or_default();
    text.lines().filter_map(|l| l.split_once(' ').map(|(_, rest)| rest.to_string())).filter(|l| l.starts_with("detect:")).collect()
}

/// The line without its closing `ms=<n>` (the time varies), after checking that `ms=` holds a number.
fn without_ms(line: &str) -> String {
    let (head, ms) = line.rsplit_once(" ms=").unwrap_or_else(|| panic!("no ms= in {line:?}"));
    assert!(!ms.is_empty() && ms.chars().all(|c| c.is_ascii_digit()), "ms is not a number in {line:?}");
    head.to_string()
}

#[test]
fn a_detection_that_finds_nothing_writes_one_line_with_each_steps_class_and_no_address() {
    let (core, dir) = core_with(Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default())));
    let r = core.detect_provider("someone@example.test".into());
    assert!(matches!(r.outcome, DetectionOutcome::Refused { .. }), "{:?}", r.outcome);
    let lines = detect_lines(&dir);
    assert_eq!(lines.len(), 1, "one line per detection: {lines:?}");
    let line = &lines[0];
    for secret in ["someone", "example.test", "example", "v1.1/", "autodiscover.", "http", "@"] {
        assert!(!line.contains(secret), "the line holds {secret:?}: {line}");
    }
    // the fakes: the provider database says 404, every other host does not resolve, DNS has no records, no probe answers
    assert_eq!(
        without_ms(line),
        "detect: ispdb=status-404[status-404] autoconfig=host-not-found[host-not-found*2] srv=empty[exists,empty*2] \
         autodiscover=host-not-found[host-not-found*2] mx=empty[empty] guess=refused[refused*6] \
         outcome=refused-nothing-answered provider=none sign_in=false"
    );
}

#[test]
fn a_microsoft_domain_found_by_its_mail_record_says_so_in_its_line() {
    let dns = FakeDns::default().with_mx("example.test", &[(0, "example-test.mail.protection.outlook.com.")]);
    let (core, dir) = core_with(Box::new(autoconfig::Detector::new(FakeHttp::default(), dns, FakeProbe::default())));
    let r = core.detect_provider("someone@example.test".into());
    assert_eq!((r.provider, r.sign_in_needed), (Some(DetectedProvider::Microsoft365), true));
    let lines = detect_lines(&dir);
    assert_eq!(lines.len(), 1, "{lines:?}");
    assert!(!lines[0].contains("someone") && !lines[0].contains("example") && !lines[0].contains("outlook"), "{}", lines[0]);
    assert_eq!(
        without_ms(&lines[0]),
        "detect: ispdb=status-404[status-404] autoconfig=host-not-found[host-not-found*2] srv=empty[exists,empty*2] \
         autodiscover=host-not-found[host-not-found*2] mx=answered[records] outcome=found provider=microsoft365 sign_in=true"
    );
}

#[test]
fn an_invalid_address_writes_one_line_with_no_step_and_not_the_address() {
    let (core, dir) = core_with(Box::new(autoconfig::Detector::new(FakeHttp::default(), FakeDns::default(), FakeProbe::default())));
    core.detect_provider("someone-without-a-domain".into());
    let lines = detect_lines(&dir);
    assert_eq!(lines.len(), 1, "{lines:?}");
    assert_eq!(without_ms(&lines[0]), "detect: steps=none outcome=refused-invalid-address provider=none sign_in=false");
}
