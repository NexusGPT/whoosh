//! detect-ios point 2: the detector starts when its DNS part or its probe part cannot. `start_parts` is what the engine's
//! run_detect builds the real detector with (ReqwestHttp::new, HickoryDns::new, TlsProbe::new); here each constructor is a stub.
//! The steps that need a part that did not start miss with the class no-resolver or no-probe; a failed HTTP part still refuses.
mod support;
use autoconfig::*;
use support::*;

const ISPDB: &str = consts::ISPDB_BASE;
const M365_V2: &str = "https://autodiscover-s.outlook.com/autodiscover/autodiscover.json?Email=jane@contoso.example&Protocol=AutodiscoverV1";

fn no_dns() -> Result<FakeDns, String> { Err("the system resolver configuration cannot be read".into()) }
fn no_probe() -> Result<FakeProbe, String> { Err("the probe could not start".into()) }

fn classes(t: &trace::Trace) -> Vec<(&'static str, String)> { t.steps.iter().map(|s| (s.step.as_str(), s.class.clone())).collect() }

#[test]
fn a_dns_part_that_cannot_start_still_lets_the_provider_database_answer() {
    let http = FakeHttp::default().ok(format!("{ISPDB}gmail.com"), fixture("ispdb-gmail.com.xml"));
    let parts = start_parts(|| Ok(http), no_dns, || Ok(FakeProbe::default()));
    assert!(parts.is_ok(), "the detector did not start without its DNS part: {:?}", parts.as_ref().err());
    let Ok((http, dns, probe)) = parts else { unreachable!() };
    let r = Detector::new(http, dns, probe).detect("jane@gmail.com");
    assert_eq!(found(&r).imap_host, "imap.gmail.com");
    assert_eq!(found(&r).source, Source::Ispdb);
}

#[test]
fn without_a_resolver_the_two_dns_steps_miss_as_no_resolver_and_autodiscover_still_finds_microsoft_365() {
    let http = FakeHttp::default().ok(M365_V2, fixture("autodiscover-m365.json"));
    let parts = start_parts(|| Ok(http), no_dns, || Ok(FakeProbe::default()));
    assert!(parts.is_ok(), "the detector did not start without its DNS part: {:?}", parts.as_ref().err());
    let Ok((http, dns, probe)) = parts else { unreachable!() };
    let (r, t) = trace::capture(|| Detector::new(http, dns, probe).detect("jane@contoso.example"));
    assert_eq!((r.provider, r.sign_in_needed), (Some(Provider::Microsoft365), true));
    assert_eq!(classes(&t), vec![
        ("ispdb", "status-404".to_string()),
        ("autoconfig", "host-not-found".to_string()),
        ("srv", "no-resolver".to_string()),
        ("autodiscover", "answered".to_string()),
    ]);
}

#[test]
fn without_a_resolver_a_microsoft_domain_known_only_by_its_mail_record_misses_mx_as_no_resolver() {
    let parts = start_parts(|| Ok(FakeHttp::default()), no_dns, || Ok(FakeProbe::default()));
    assert!(parts.is_ok(), "the detector did not start without its DNS part: {:?}", parts.as_ref().err());
    let Ok((http, dns, probe)) = parts else { unreachable!() };
    let (r, t) = trace::capture(|| Detector::new(http, dns, probe).detect("jane@contoso.example"));
    assert_eq!(r.outcome, Outcome::Refused(Refusal::NothingAnswered("contoso.example".into())));
    let c = classes(&t);
    assert_eq!((c[2].0, c[2].1.as_str()), ("srv", "no-resolver"));
    assert_eq!((c[4].0, c[4].1.as_str()), ("mx", "no-resolver"));
    assert_eq!((c[5].0, c[5].1.as_str()), ("guess", "refused"));
}

#[test]
fn a_probe_part_that_cannot_start_makes_the_guess_miss_as_no_probe() {
    let parts = start_parts(|| Ok(FakeHttp::default()), || Ok(FakeDns::default()), no_probe);
    assert!(parts.is_ok(), "the detector did not start without its probe part: {:?}", parts.as_ref().err());
    let Ok((http, dns, probe)) = parts else { unreachable!() };
    let (r, t) = trace::capture(|| Detector::new(http, dns, probe).detect("jane@silent.example"));
    assert_eq!(r.outcome, Outcome::Refused(Refusal::NothingAnswered("silent.example".into())));
    assert_eq!(r.steps_tried, STEP_ORDER.to_vec());
    let guess = t.steps.last().expect("the guess ran");
    assert_eq!((guess.step, guess.class.as_str()), (Step::Guess, "no-probe"));
}

#[test]
fn an_http_part_that_cannot_start_still_refuses_with_its_own_words() {
    let parts = start_parts(|| Err::<FakeHttp, String>("no TLS provider".into()), || Ok(FakeDns::default()), || Ok(FakeProbe::default()));
    let Err((part, words)) = parts else { panic!("the detector started without its HTTP part") };
    assert_eq!((part, words.as_str()), (Part::Http, "no TLS provider"));
}
