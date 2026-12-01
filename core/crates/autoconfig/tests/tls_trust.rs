//! detect-ios point 3: one TLS set-up for the probe and the IMAP connection (autoconfig adapters/tls_trust.rs). The iPhone verifies
//! through the system; every other platform keeps native roots. The person's extra trusted certificates are honoured either way.
//! A loopback TLS server only (sync-imap's test CA and leaf, read by path): nothing reaches the network. The system verifier is
//! built here but never asked to verify on this Mac: Apple's trust evaluation may fetch revocation data online.
use std::io::{BufRead, BufReader, Write};
use std::net::TcpListener;
use std::sync::Arc;

use autoconfig::adapters::net_report::tls_line;
use autoconfig::adapters::tls_probe::TlsProbe;
use autoconfig::adapters::tls_trust::{client_config, Trust};
use autoconfig::{trace, NetError, ProbePort, ProbeRequest, Protocol, Security};
use rustls::pki_types::{CertificateDer, PrivateKeyDer, PrivatePkcs8KeyDer, ServerName};

const TEST_CA: &[u8] = include_bytes!("../../sync-imap/tests/support/tls/test-ca.der");
const TEST_LEAF: &[u8] = include_bytes!("../../sync-imap/tests/support/tls/test-leaf.der");
const TEST_LEAF_KEY: &[u8] = include_bytes!("../../sync-imap/tests/support/tls/test-leaf-key.der");

/// One TLS connection on 127.0.0.1 with the test leaf (signed by the test CA): it greets as an IMAP server. Returns the port.
fn tls_server() -> u16 {
    let provider = Arc::new(rustls::crypto::ring::default_provider());
    let key = PrivateKeyDer::Pkcs8(PrivatePkcs8KeyDer::from(TEST_LEAF_KEY.to_vec()));
    let config = Arc::new(
        rustls::ServerConfig::builder_with_provider(provider).with_safe_default_protocol_versions().expect("versions").with_no_client_auth()
            .with_single_cert(vec![CertificateDer::from(TEST_LEAF.to_vec())], key).expect("the test leaf"),
    );
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind loopback");
    let port = listener.local_addr().expect("addr").port();
    std::thread::spawn(move || {
        let Ok((sock, _)) = listener.accept() else { return };
        sock.set_read_timeout(Some(std::time::Duration::from_secs(5))).ok();
        let Ok(conn) = rustls::ServerConnection::new(config) else { return };
        let mut tls = rustls::StreamOwned::new(conn, sock);
        let _ = tls.write_all(b"* OK ready\r\n");
        let _ = tls.flush();
        let mut line = String::new();
        let _ = BufReader::new(tls).read_line(&mut line);   // held open until the client is done
    });
    port
}

/// Connects with `config` and reads the greeting line.
fn greeting(config: rustls::ClientConfig, port: u16) -> std::io::Result<String> {
    let sock = std::net::TcpStream::connect(("127.0.0.1", port))?;
    sock.set_read_timeout(Some(std::time::Duration::from_secs(5)))?;
    let conn = rustls::ClientConnection::new(Arc::new(config), ServerName::try_from("127.0.0.1").expect("name")).map_err(std::io::Error::other)?;
    let mut tls = BufReader::new(rustls::StreamOwned::new(conn, sock));
    let mut line = String::new();
    tls.read_line(&mut line)?;
    Ok(line.trim_end().to_string())
}

#[test]
fn the_iphone_verifies_through_the_system_and_every_other_platform_keeps_native_roots() {
    assert_eq!(Trust::for_os("ios"), Trust::SystemVerifier);
    for os in ["macos", "linux", "windows"] {
        assert_eq!(Trust::for_os(os), Trust::NativeRoots, "{os}");
    }
    assert_eq!(Trust::current(), Trust::for_os(std::env::consts::OS));
}

#[test]
fn the_start_up_line_names_the_system_verifier_in_place_of_the_roots_count() {
    // the lead, after 42d6e34cd: the iPhone's line also keeps the count native roots would give, the fact that shows the cause there
    let line = tls_line(Trust::SystemVerifier);
    let rest = line.strip_prefix("net: tls=system-verifier native_roots=").unwrap_or_else(|| panic!("{line}"));
    let (n, errors) = rest.split_once(" errors=").unwrap_or_else(|| panic!("{line}"));
    assert!(n.parse::<usize>().is_ok() && errors.parse::<usize>().is_ok(), "counts only: {line}");
    assert!(tls_line(Trust::NativeRoots).starts_with("net: roots="), "{}", tls_line(Trust::NativeRoots));
}

#[test]
fn the_system_verifier_takes_the_persons_extra_trusted_certificate_and_refuses_one_that_is_not_a_certificate() {
    assert!(client_config(Trust::SystemVerifier, &[TEST_CA.to_vec()]).is_ok());
    let bad = client_config(Trust::SystemVerifier, &[b"not a certificate".to_vec()]).err().unwrap_or_default();
    assert!(bad.contains("a trusted certificate was refused"), "{bad:?}");
}

#[test]
fn native_roots_honour_the_persons_extra_trusted_certificate_and_refuse_the_server_without_it() {
    let port = tls_server();
    assert_eq!(greeting(client_config(Trust::NativeRoots, &[TEST_CA.to_vec()]).expect("config"), port).expect("greeted"), "* OK ready");
    let port = tls_server();
    assert!(greeting(client_config(Trust::NativeRoots, &[]).expect("config"), port).is_err(), "the test CA is no system root");
}

/// Point 1's class for a refused certificate, through the real probe on this Mac (its trust: native roots, no extra one).
#[test]
fn the_probe_names_a_refused_certificate_as_its_own_class() {
    if Trust::current() != Trust::NativeRoots { return; }
    let port = tls_server();
    let probe = TlsProbe::new().expect("probe");
    let r = probe.execute(&ProbeRequest { host: "127.0.0.1".into(), port, protocol: Protocol::Imap, security: Security::Ssl });
    assert!(matches!(r, Err(NetError::TlsCertificate(_))), "{r:?}");
    assert_eq!(trace::net_error_class(&r.err().expect("refused")), "tls-certificate");
}
