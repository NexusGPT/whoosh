//! detect-ios point 1: what a detection did, for one line of the engine's core.log. Each step that ran, in order, with its
//! class and the classes of the calls it made. Every word comes from the closed list below: never the address, its domain,
//! a URL, a server's name or an error's own text (reqwest's error text holds the URL, and the autoconfig URL holds the address).
//!
//! The closed list.
//! A call's class:
//!   status-<code>   an HTTP answer with that status (status-200: a body came back)
//!   empty           an HTTP 200 with an empty body, or a DNS answer with no record
//!   records         a DNS answer with at least one record
//!   exists          the domain exists (the SRV step's first question)
//!   no-domain       the domain does not exist
//!   greeted         a probed server greeted over TLS
//!   no-network      no route out (NetError::Offline)
//!   host-not-found  the name does not resolve
//!   timeout         no answer in time
//!   refused         the connection was refused, or this copy's network guard refused the host
//!   tls-certificate the server's certificate was refused
//!   tls             any other TLS failure
//!   no-resolver     the DNS part of the detector could not start
//!   no-probe        the probe part of the detector could not start
//!   other           anything else
//! A step's class: answered (it gave the settings), stopped (it ended the detection with a refusal), parse (it missed after
//! an HTTP 200 with a body: the answer gave no usable settings), missed (it made no call), else the class of its last call.
//! The outcome's kind: Outcome::kind. The provider: Provider::as_str or none.
//!
//! The record is kept per thread while `capture` runs (a detection runs its ports on the caller's thread), so the engine reads
//! it without a change to the `Detect` trait the app's tests build on. Outside `capture` nothing is recorded.
use std::cell::RefCell;

use crate::domain::config::{DetectionResult, Step};
use crate::ports::{DnsAnswer, HttpResponse, NetError, Part, ProbeOk};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StepTrace {
    pub step: Step,
    /// The step's class (the closed list above).
    pub class: String,
    /// Each call's class, in the order made.
    pub calls: Vec<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Trace {
    pub steps: Vec<StepTrace>,
}

thread_local! {
    static ACTIVE: RefCell<Option<Trace>> = const { RefCell::new(None) };
}

/// Runs `f` with a fresh record on this thread and returns what it recorded (empty when `f` ran no autoconfig detection).
pub fn capture<R>(f: impl FnOnce() -> R) -> (R, Trace) {
    let before = ACTIVE.with(|a| a.borrow_mut().replace(Trace::default()));
    let r = f();
    let trace = ACTIVE.with(|a| std::mem::replace(&mut *a.borrow_mut(), before)).unwrap_or_default();
    (r, trace)
}

fn with(f: impl FnOnce(&mut Trace)) { ACTIVE.with(|a| if let Some(t) = a.borrow_mut().as_mut() { f(t) }); }

pub(crate) fn begin_step(step: Step) { with(|t| t.steps.push(StepTrace { step, class: String::new(), calls: Vec::new() })); }

pub(crate) fn call(class: String) { with(|t| if let Some(s) = t.steps.last_mut() { s.calls.push(class) }); }

/// Closes the step that ran last: `outcome` is "answered", "stopped" or None for a miss (its class is then read from its calls).
pub(crate) fn end_step(outcome: Option<&'static str>) {
    with(|t| if let Some(s) = t.steps.last_mut() {
        s.class = match outcome {
            Some(o) => o.to_string(),
            None if s.calls.iter().any(|c| c == "status-200") => "parse".into(),
            None => s.calls.last().cloned().unwrap_or_else(|| "missed".into()),
        };
    });
}

pub fn net_error_class(e: &NetError) -> &'static str {
    match e {
        NetError::Offline => "no-network",
        NetError::HostNotFound => "host-not-found",
        NetError::Timeout => "timeout",
        NetError::Refused => "refused",
        NetError::TlsCertificate(_) => "tls-certificate",
        NetError::Tls(_) => "tls",
        NetError::NotStarted(Part::Dns) => "no-resolver",
        NetError::NotStarted(Part::Probe) => "no-probe",
        NetError::NotStarted(Part::Http) | NetError::Other(_) => "other",
    }
}

pub(crate) fn http_class(r: &Result<HttpResponse, NetError>) -> String {
    match r {
        Ok(a) if a.status == 200 && a.body.trim().is_empty() => "empty".into(),
        Ok(a) => format!("status-{}", a.status),
        Err(e) => net_error_class(e).into(),
    }
}

pub(crate) fn dns_class(r: &Result<DnsAnswer, NetError>) -> String {
    match r {
        Ok(DnsAnswer::Srv(v)) if v.is_empty() => "empty".into(),
        Ok(DnsAnswer::Mx(v)) if v.is_empty() => "empty".into(),
        Ok(DnsAnswer::Srv(_) | DnsAnswer::Mx(_)) => "records".into(),
        Ok(DnsAnswer::Exists(true)) => "exists".into(),
        Ok(DnsAnswer::Exists(false)) => "no-domain".into(),
        Err(e) => net_error_class(e).into(),
    }
}

pub(crate) fn probe_class(r: &Result<ProbeOk, NetError>) -> String {
    match r { Ok(_) => "greeted".into(), Err(e) => net_error_class(e).into() }
}

/// "a,b*3,c": a run of the same class written once with its count.
fn calls_words(calls: &[String]) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut i = 0;
    while i < calls.len() {
        let n = calls[i..].iter().take_while(|c| **c == calls[i]).count();
        out.push(if n == 1 { calls[i].clone() } else { format!("{}*{n}", calls[i]) });
        i += n;
    }
    out.join(",")
}

/// The one line of a detection: `detect: <step>=<class>[<calls>] … outcome=<kind> provider=<id|none> sign_in=<bool> ms=<n>`.
/// A step the record does not hold (a detector that is not this crate's, or the hidden check's local answer) reads
/// `<step>=unrecorded`; a detection that ran no step reads `steps=none`.
pub fn line(trace: &Trace, result: &DetectionResult, ms: u128) -> String {
    let steps: Vec<String> = if !trace.steps.is_empty() {
        trace.steps.iter().map(|s| format!("{}={}[{}]", s.step.as_str(), s.class, calls_words(&s.calls))).collect()
    } else if !result.steps_tried.is_empty() {
        result.steps_tried.iter().map(|s| format!("{}=unrecorded", s.as_str())).collect()
    } else {
        vec!["steps=none".into()]
    };
    let provider = result.provider.map(|p| p.as_str()).unwrap_or("none");
    format!("detect: {} outcome={} provider={provider} sign_in={} ms={ms}", steps.join(" "), result.outcome.kind(), result.sign_in_needed)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn runs_of_a_class_are_counted_and_the_order_kept() {
        let c = |v: &[&str]| calls_words(&v.iter().map(|s| s.to_string()).collect::<Vec<_>>());
        assert_eq!(c(&["refused", "refused", "timeout", "refused"]), "refused*2,timeout,refused");
        assert_eq!(c(&[]), "");
    }

    #[test]
    fn an_error_is_written_as_its_class_and_never_its_text() {
        let e = NetError::Other("error sending request for url (https://autoconfig.example.org/mail/config-v1.1.xml?emailaddress=jane@example.org)".into());
        assert_eq!(http_class(&Err(e)), "other");
        assert_eq!(probe_class(&Err(NetError::TlsCertificate("invalid peer certificate: UnknownIssuer".into()))), "tls-certificate");
        assert_eq!(dns_class(&Err(NetError::NotStarted(Part::Dns))), "no-resolver");
        assert_eq!(probe_class(&Err(NetError::NotStarted(Part::Probe))), "no-probe");
    }

    #[test]
    fn nothing_is_recorded_outside_capture() {
        begin_step(Step::Ispdb);
        call("refused".into());
        let ((), t) = capture(|| {});
        assert!(t.steps.is_empty());
    }
}
