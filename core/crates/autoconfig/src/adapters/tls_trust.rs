//! detect-ios point 3: the one TLS client set-up of the guess step's probe (tls_probe.rs) and of the IMAP connection (sync-imap
//! transport.rs `connector`). The ring provider and safe default protocol versions, as before. The trust:
//!   NativeRoots     the certificates rustls_native_certs finds (the keychain on a Mac), plus the person's extra trusted ones
//!   SystemVerifier  the system's own verifier (rustls-platform-verifier), plus the person's extra trusted ones as anchors
//! Here, in autoconfig, because sync-imap's transport module is private to its crate and autoconfig depends on nothing of
//! sync-imap: sync-imap reaches this function through a dependency on autoconfig.
use std::sync::Arc;

use rustls::pki_types::CertificateDer;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Trust { NativeRoots, SystemVerifier }

impl Trust {
    /// The trust for an operating system named as `std::env::consts::OS` names it.
    /// iOS: rustls_native_certs reads certificate files there (its unix path), and an iPhone has none, so every server would be
    /// refused; the system's verifier is asked instead. Every other platform keeps native roots, as before.
    pub fn for_os(os: &str) -> Self { if os == "ios" { Self::SystemVerifier } else { Self::NativeRoots } }

    /// The trust of the platform this program was built for.
    pub fn current() -> Self { Self::for_os(std::env::consts::OS) }
}

/// The client configuration for `trust`, the person's extra trusted certificates (DER) added.
pub fn client_config(trust: Trust, extra_roots_der: &[Vec<u8>]) -> Result<rustls::ClientConfig, String> {
    let provider = Arc::new(rustls::crypto::ring::default_provider());
    let builder = rustls::ClientConfig::builder_with_provider(provider.clone()).with_safe_default_protocol_versions().map_err(|e| e.to_string())?;
    match trust {
        Trust::NativeRoots => {
            let mut roots = rustls::RootCertStore::empty();
            for cert in rustls_native_certs::load_native_certs().certs {
                roots.add(cert).map_err(|e| e.to_string())?;
            }
            for der in extra_roots_der {
                roots.add(CertificateDer::from(der.clone())).map_err(|e| format!("a trusted certificate was refused: {e}"))?;
            }
            Ok(builder.with_root_certificates(roots).with_no_client_auth())
        }
        Trust::SystemVerifier => {
            // rustls-platform-verifier 0.7.1, src/verification/apple.rs: new_with_extra_roots reads each DER as a SecCertificate (a bad
            // one is refused here) and gives them to the trust evaluation as anchors beside the system's own
            // (set_trust_anchor_certificates_only(false)); `dangerous()` is rustls's only way to set a verifier that is not webpki's.
            let extra = extra_roots_der.iter().map(|der| CertificateDer::from(der.clone()));
            let verifier = rustls_platform_verifier::Verifier::new_with_extra_roots(extra, provider)
                .map_err(|e| format!("a trusted certificate was refused: {e}"))?;
            Ok(builder.dangerous().with_custom_certificate_verifier(Arc::new(verifier)).with_no_client_auth())
        }
    }
}
