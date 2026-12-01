//! The real implementations of the ports. One file per external system.
pub mod body_cap;
pub mod dns_hickory;
#[cfg(target_vendor = "apple")]
pub mod dns_system;
#[cfg(feature = "live")]
pub mod http_reqwest;
pub mod net_report;
pub mod platform_dns;
pub mod tls_probe;
pub mod tls_trust;
