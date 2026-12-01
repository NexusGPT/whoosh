//! detect(email) -> DetectionResult: the five steps in the owner's order, stopping at the first that answers.
use crate::consts::PRODUCT_URL;
use crate::domain::{address::EmailAddress, config::{DetectionResult, Outcome, Provider, Refusal, Step}};
use crate::ports::{DnsAnswer, DnsPort, DnsQuery, HttpPort, HttpRequest, HttpResponse, NetError, Part, ProbeOk, ProbePort, ProbeRequest};
use crate::steps::{self, mail_record::provider_for_imap_host, StepResult};
use crate::trace;

/// The result with its provider read from the configuration's IMAP host; a sign-in is needed for Microsoft 365.
fn finish(outcome: Outcome, steps_tried: Vec<Step>, microsoft_365_tenant: bool) -> DetectionResult {
    let provider = if microsoft_365_tenant {
        Some(Provider::Microsoft365)
    } else {
        match &outcome {
            Outcome::Found(c) => provider_for_imap_host(&c.imap_host),
            Outcome::ImapOnly(c) => provider_for_imap_host(&c.imap_host),
            Outcome::Refused(_) => None,
        }
    };
    let sign_in_needed = provider == Some(Provider::Microsoft365);
    DetectionResult { outcome, steps_tried, microsoft_365_tenant, provider, sign_in_needed }
}

/// The owner's order (docs/PRD.md "## Add account by IMAP with provider autodetection").
/// The mail record follows Autodiscover and precedes the guess (SPEC A76); the manual fields follow every step.
pub const STEP_ORDER: [Step; 6] = [Step::Ispdb, Step::AutoconfigUrls, Step::Srv, Step::Autodiscover, Step::MailRecord, Step::Guess];

/// "Whoosh/<version> (+https://whoosh.app)", sent on every autoconfig HTTP request.
pub fn user_agent() -> String { format!("Whoosh/{} (+{PRODUCT_URL})", env!("CARGO_PKG_VERSION")) }

pub struct Detector<H, D, P> {
    http: H,
    dns: D,
    probe: P,
}

impl<H: HttpPort, D: DnsPort, P: ProbePort> Detector<H, D, P> {
    pub fn new(http: H, dns: D, probe: P) -> Self { Self { http, dns, probe } }

    pub fn detect(&self, email: &str) -> DetectionResult { self.detect_with_progress(email, &mut |_| {}) }

    /// As `detect`, calling `on_step` before each step runs (the progress line of J4.1).
    pub fn detect_with_progress(&self, email: &str, on_step: &mut dyn FnMut(Step)) -> DetectionResult {
        let mut steps_tried = Vec::new();
        let email = match EmailAddress::parse(email) {
            Ok(e) => e,
            Err(reason) => return finish(Outcome::Refused(Refusal::InvalidAddress(reason)), steps_tried, false),
        };
        let ua = user_agent();
        // each call's class goes to the detection's record (trace.rs) when the engine captures one; the answers are unchanged
        let (http, dns, probe) = (Recorded(&self.http), Recorded(&self.dns), Recorded(&self.probe));
        for step in STEP_ORDER {
            on_step(step);
            steps_tried.push(step);
            trace::begin_step(step);
            let result = match step {
                Step::Ispdb => steps::ispdb::run(&http, &email, &ua),
                Step::AutoconfigUrls => steps::autoconfig_urls::run(&http, &email, &ua),
                Step::Srv => steps::srv::run(&dns, &email),
                Step::Autodiscover => steps::autodiscover::run(&http, &email, &ua),
                Step::MailRecord => steps::mail_record::run(&dns, &email),
                Step::Guess => steps::guess::run(&probe, &email),
            };
            match result {
                StepResult::Answered(outcome, m365) => { trace::end_step(Some("answered")); return finish(outcome, steps_tried, m365) }
                StepResult::Stop(refusal) => { trace::end_step(Some("stopped")); return finish(Outcome::Refused(refusal), steps_tried, false) }
                StepResult::Missed => trace::end_step(None),
            }
        }
        finish(Outcome::Refused(Refusal::NothingAnswered(email.domain().to_string())), steps_tried, false)
    }
}

/// A port whose every answer is also written, as its class only, to the detection's record (trace.rs).
struct Recorded<P>(P);
impl<H: HttpPort> HttpPort for Recorded<H> {
    fn execute(&self, request: &HttpRequest) -> Result<HttpResponse, NetError> { let r = self.0.execute(request); trace::call(trace::http_class(&r)); r }
}
impl<D: DnsPort> DnsPort for Recorded<D> {
    fn execute(&self, query: &DnsQuery) -> Result<DnsAnswer, NetError> { let r = self.0.execute(query); trace::call(trace::dns_class(&r)); r }
}
impl<P: ProbePort> ProbePort for Recorded<P> {
    fn execute(&self, request: &ProbeRequest) -> Result<ProbeOk, NetError> { let r = self.0.execute(request); trace::call(trace::probe_class(&r)); r }
}

/// One part of the detector as it started: ready, or not started (each call answers `NetError::NotStarted`, so the steps
/// that need it miss with the class no-resolver or no-probe).
pub enum Started<T> {
    Ready(T),
    NotStarted(Part),
}
impl<H: HttpPort> HttpPort for Started<H> {
    fn execute(&self, request: &HttpRequest) -> Result<HttpResponse, NetError> {
        match self { Self::Ready(h) => h.execute(request), Self::NotStarted(p) => Err(NetError::NotStarted(*p)) }
    }
}
impl<D: DnsPort> DnsPort for Started<D> {
    fn execute(&self, query: &DnsQuery) -> Result<DnsAnswer, NetError> {
        match self { Self::Ready(d) => d.execute(query), Self::NotStarted(p) => Err(NetError::NotStarted(*p)) }
    }
}
impl<P: ProbePort> ProbePort for Started<P> {
    fn execute(&self, request: &ProbeRequest) -> Result<ProbeOk, NetError> {
        match self { Self::Ready(p) => p.execute(request), Self::NotStarted(part) => Err(NetError::NotStarted(*part)) }
    }
}

/// Builds the detector's three parts in order (HTTP, DNS, probe), each by its own constructor, called once.
/// detect-ios point 2: a DNS or probe part that cannot start no longer refuses the detector; the steps that need it miss
/// (class no-resolver or no-probe) and the others run. Nothing runs without HTTP: that part and its error's words come back.
pub fn start_parts<H, D, P>(
    http: impl FnOnce() -> Result<H, String>,
    dns: impl FnOnce() -> Result<D, String>,
    probe: impl FnOnce() -> Result<P, String>,
) -> Result<(H, Started<D>, Started<P>), (Part, String)> {
    let http = http().map_err(|e| (Part::Http, e))?;
    let dns = dns().map_or(Started::NotStarted(Part::Dns), Started::Ready);
    let probe = probe().map_or(Started::NotStarted(Part::Probe), Started::Ready);
    Ok((http, dns, probe))
}
