//! detect-ios E1: on the iPhone the DnsPort asks the system's own resolver (dns_sd's DNSServiceQueryRecord). No test asks it:
//! the answers below are RDATA in wire format (RFC 1035 3.3.9 MX, RFC 2782 SRV), the form the service hands its callback,
//! encoded by hand from those RFCs (not captured from a live server: no test reaches the network). The wait is tested on a
//! local socket pair.
#![cfg(target_vendor = "apple")]
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::unix::net::UnixStream;
use std::time::{Duration, Instant};

use autoconfig::adapters::dns_system::*;
use autoconfig::adapters::platform_dns::{DnsSource, PlatformDns};
use autoconfig::{DnsAnswer, DnsQuery, MxRecord, NetError, SrvRecord};

const SRV_RDATA: &[u8] = b"\x00\x00\x00\x01\x03\xe1\x04imap\x07example\x03org\x00"; // 0 1 993 imap.example.org.
const MX_RDATA: &[u8] = b"\x00\x0a\x0bexample-org\x04mail\x0aprotection\x07outlook\x03com\x00"; // 10 example-org.mail.protection.outlook.com.
const SOA: u16 = 6;
const MX: u16 = 15;
const SRV: u16 = 33;
const CNAME: u16 = 5;

#[test]
fn srv_and_mx_rdata_are_read_from_their_wire_form() {
    assert_eq!(parse_srv(SRV_RDATA), Some(SrvRecord { priority: 0, weight: 1, port: 993, target: "imap.example.org.".into() }));
    assert_eq!(parse_mx(MX_RDATA), Some(MxRecord { preference: 10, exchange: "example-org.mail.protection.outlook.com.".into() }));
    assert_eq!(name_from_wire(b"\x00").as_deref(), Some("."), "the root: a service not offered");
}

#[test]
fn a_cut_or_compressed_rdata_is_no_record() {
    // each refusal beside the whole answer it is cut from, read: a reader that refuses everything fails here (the lead, after 87cf612e2)
    assert!(parse_srv(SRV_RDATA).is_some(), "the whole SRV answer is read");
    for cut in 0..SRV_RDATA.len() {
        assert_eq!(parse_srv(&SRV_RDATA[..cut]), None, "an SRV answer cut at {cut} of {} bytes", SRV_RDATA.len());
    }
    let mut longer = SRV_RDATA.to_vec();
    longer.push(0);
    assert_eq!(parse_srv(&longer), None, "a byte after the name's closing zero: a reader that stops at the first zero would take it");
    assert!(parse_mx(b"\x00\x0a\x02mx\x00").is_some(), "the same preference with its name written out is read");
    assert_eq!(parse_mx(b"\x00\x0a\xc0\x0c"), None, "a compression pointer has no message to point into");
    assert_eq!(parse_mx(b"\x00\x0a\x05ab\x00"), None, "a label longer than the bytes left");
}

#[test]
fn the_services_answers_become_the_ports_answers() {
    let srv = DnsQuery::Srv("_imaps._tcp.example.org".into());
    let got = Collected { records: vec![(CNAME, b"\x00".to_vec()), (SRV, SRV_RDATA.to_vec())], error: None };
    assert_eq!(answer_for(&srv, &got), Ok(DnsAnswer::Srv(vec![SrvRecord { priority: 0, weight: 1, port: 993, target: "imap.example.org.".into() }])));
    assert_eq!(answer_for(&srv, &Collected { records: vec![], error: Some(NO_SUCH_RECORD) }), Ok(DnsAnswer::Srv(vec![])));
    assert_eq!(answer_for(&srv, &Collected { records: vec![], error: Some(NO_SUCH_NAME) }), Ok(DnsAnswer::Srv(vec![])));

    let mx = DnsQuery::Mx("example.org".into());
    assert_eq!(
        answer_for(&mx, &Collected { records: vec![(MX, MX_RDATA.to_vec())], error: None }),
        Ok(DnsAnswer::Mx(vec![MxRecord { preference: 10, exchange: "example-org.mail.protection.outlook.com.".into() }]))
    );

    let exists = DnsQuery::Exists("example.org".into());
    assert_eq!(answer_for(&exists, &Collected { records: vec![(SOA, vec![0; 22])], error: None }), Ok(DnsAnswer::Exists(true)));
    assert_eq!(answer_for(&exists, &Collected { records: vec![], error: Some(NO_SUCH_RECORD) }), Ok(DnsAnswer::Exists(true)));
    assert_eq!(answer_for(&exists, &Collected { records: vec![], error: Some(NO_SUCH_NAME) }), Ok(DnsAnswer::Exists(false)));

    assert_eq!(answer_for(&mx, &Collected { records: vec![], error: Some(SERVICE_TIMEOUT) }), Err(NetError::Timeout));
    assert!(matches!(answer_for(&mx, &Collected { records: vec![], error: Some(-65563) }), Err(NetError::Other(_))));
}

#[test]
fn a_service_that_never_answers_is_a_timeout_and_never_a_hang() {
    let (quiet, _other_end) = UnixStream::pair().expect("socket pair");
    let started = Instant::now();
    let mut steps = 0;
    let r = wait_readable(quiet.as_raw_fd(), started + Duration::from_millis(300), || { steps += 1; Ok(true) });
    assert_eq!(r, Err(NetError::Timeout));
    assert_eq!(steps, 0, "nothing was read from a silent socket");
    assert!(started.elapsed() < Duration::from_secs(2), "the wait passed its bound: {:?}", started.elapsed());
}

#[test]
fn a_service_that_answers_is_read_until_its_answer_is_whole() {
    let (ready, mut other_end) = UnixStream::pair().expect("socket pair");
    other_end.write_all(b"x").expect("write");
    let mut steps = 0;
    let r = wait_readable(ready.as_raw_fd(), Instant::now() + Duration::from_secs(2), || { steps += 1; Ok(steps == 2) });
    assert_eq!((r, steps), (Ok(()), 2), "read again while the answer was not whole");
}

#[test]
fn the_start_up_line_names_the_system_service() {
    assert_eq!(service_words(Ok(())), "net: resolver=ok part=system-service");
    assert_eq!(service_words(Err(-65563)), "net: resolver=failed part=system-service code=-65563");
}

#[test]
fn the_iphone_asks_the_system_service_and_the_mac_keeps_its_resolver() {
    assert_eq!(DnsSource::for_os("ios"), DnsSource::SystemService);
    assert_eq!(DnsSource::for_os("macos"), DnsSource::Hickory);
    if DnsSource::current() == DnsSource::Hickory {
        assert!(matches!(PlatformDns::new(), Ok(PlatformDns::Hickory(_))), "the Mac builds the resolver it had");
    }
}
