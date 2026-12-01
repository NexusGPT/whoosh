//! detect-ios point 1c: two lines about this device's own network set-up, for core.log once per engine open (the engine writes
//! them on the iPhone only, on a background thread). They read local configuration only and send nothing; no name server
//! address and no certificate name is written, counts only.
//!
//! `net: roots=<certificates found> errors=<errors met>`: what `rustls_native_certs::load_native_certs()` returns here, the roots
//! the probe's and the IMAP connection's TLS start from where native roots are used; on the iPhone (detect-ios point 3) the line
//! reads `net: tls=system-verifier native_roots=<n> errors=<m>` instead (`tls_line`).
//! `net: resolver=…`, the two places HickoryDns::new reads, in its order:
//!   `resolver=ok servers=<n>`                             the system's resolver configuration answered with n name servers
//!   `resolver=ok servers=<n> failed part=system-store`    the system's configuration failed; /etc/resolv.conf named n usable ones
//!   `resolver=failed part=resolv-conf`                    both failed (the system's first, then /etc/resolv.conf)
//! On the iPhone (detect-ios E1) the resolver line names the system's DNS service instead (`system_service_line`).
use crate::adapters::dns_hickory::{usable_nameservers, RESOLV_CONF};
use crate::adapters::tls_trust::Trust;

/// (certificates found, errors met) by `rustls_native_certs::load_native_certs()` on this device.
fn native_counts() -> (usize, usize) {
    let found = rustls_native_certs::load_native_certs();
    (found.certs.len(), found.errors.len())
}

pub fn roots_line() -> String {
    let (certs, errors) = native_counts();
    format!("net: roots={certs} errors={errors}")
}

/// The trust line of the start-up report (detect-ios point 3): the roots count where native roots are read, else
/// `net: tls=system-verifier native_roots=<n> errors=<m>`.
pub fn tls_line(trust: Trust) -> String {
    match trust {
        Trust::NativeRoots => roots_line(),
        // the count native roots would give stays in the line: on the iPhone it is the fact that shows why they were replaced
        Trust::SystemVerifier => { let (certs, errors) = native_counts(); format!("net: tls=system-verifier native_roots={certs} errors={errors}") }
    }
}

/// The resolver line for a system answer (`Some(count)`, or None when it failed) and the text of /etc/resolv.conf ("" unread).
pub fn resolver_words(system_servers: Option<usize>, resolv_conf: &str) -> String {
    match system_servers {
        Some(n) => format!("net: resolver=ok servers={n}"),
        None => match usable_nameservers(resolv_conf).len() {
            0 => "net: resolver=failed part=resolv-conf".into(),
            n => format!("net: resolver=ok servers={n} failed part=system-store"),
        },
    }
}

/// detect-ios E1: on the iPhone the detector asks the system's DNS service (platform_dns.rs), so its line names that service:
/// `net: resolver=ok part=system-service`, or `failed part=system-service code=<n>` (a local connection to the device's own
/// DNS daemon, opened and closed; nothing is asked).
#[cfg(target_vendor = "apple")]
fn system_service_line() -> Option<String> {
    use crate::adapters::platform_dns::DnsSource;
    (DnsSource::current() == DnsSource::SystemService).then(|| crate::adapters::dns_system::service_words(crate::adapters::dns_system::service_check()))
}
#[cfg(not(target_vendor = "apple"))]
fn system_service_line() -> Option<String> { None }

pub fn resolver_line() -> String {
    if let Some(line) = system_service_line() { return line; }
    let system = hickory_resolver::system_conf::read_system_conf().ok().map(|(config, _)| config.name_servers().len());
    let conf = if system.is_none() { std::fs::read_to_string(RESOLV_CONF).unwrap_or_default() } else { String::new() };
    resolver_words(system, &conf)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_resolver_line_names_counts_and_parts_never_an_address() {
        let conf = "nameserver 192.168.1.1\nnameserver fe80::1%en0\nnameserver 2001:db8::53\n";
        assert_eq!(resolver_words(Some(3), conf), "net: resolver=ok servers=3");
        assert_eq!(resolver_words(None, conf), "net: resolver=ok servers=2 failed part=system-store");
        assert_eq!(resolver_words(None, ""), "net: resolver=failed part=resolv-conf");
        assert!(!resolver_words(None, conf).contains("192.168"));
    }

    #[test]
    fn the_lines_read_on_this_mac_hold_counts_only() {
        let roots = roots_line();
        let rest = roots.strip_prefix("net: roots=").unwrap_or_else(|| panic!("{roots}"));
        let (n, errors) = rest.split_once(" errors=").unwrap_or_else(|| panic!("{roots}"));
        assert!(n.parse::<usize>().is_ok() && errors.parse::<usize>().is_ok(), "{roots}");
        let resolver = resolver_line();
        assert!(resolver.starts_with("net: resolver="), "{resolver}");
        // an IPv4 address holds a dot, an IPv6 one a colon: the line holds no dot and only the colon of "net:"
        assert!(!resolver.contains('.') && resolver.matches(':').count() == 1, "no address: {resolver}");
    }
}
