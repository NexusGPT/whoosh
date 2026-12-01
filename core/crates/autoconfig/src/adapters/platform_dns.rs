//! detect-ios E1: which DnsPort the detector builds. The iPhone asks the system's own DNS service (dns_system.rs): hickory
//! cannot read the phone's configuration (its core.log, 24 Nov 06:09: `net: resolver=failed part=resolv-conf`). Every other
//! platform keeps HickoryDns, unchanged.
use crate::adapters::dns_hickory::HickoryDns;
#[cfg(target_vendor = "apple")]
use crate::adapters::dns_system::SystemDns;
use crate::ports::{DnsAnswer, DnsPort, DnsQuery, NetError};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DnsSource { SystemService, Hickory }

impl DnsSource {
    /// The source for an operating system named as `std::env::consts::OS` names it.
    pub fn for_os(os: &str) -> Self { if os == "ios" { Self::SystemService } else { Self::Hickory } }
    pub fn current() -> Self { Self::for_os(std::env::consts::OS) }
}

pub enum PlatformDns {
    #[cfg(target_vendor = "apple")]
    System(SystemDns),
    Hickory(HickoryDns),
}

impl PlatformDns {
    /// The DnsPort of this platform (run_detect's DNS part).
    pub fn new() -> Result<Self, String> {
        match DnsSource::current() {
            DnsSource::SystemService => Self::system(),
            DnsSource::Hickory => HickoryDns::new().map(Self::Hickory),
        }
    }

    #[cfg(target_vendor = "apple")]
    fn system() -> Result<Self, String> { SystemDns::new().map(Self::System) }
    #[cfg(not(target_vendor = "apple"))]
    fn system() -> Result<Self, String> { HickoryDns::new().map(Self::Hickory) }
}

impl DnsPort for PlatformDns {
    fn execute(&self, query: &DnsQuery) -> Result<DnsAnswer, NetError> {
        match self {
            #[cfg(target_vendor = "apple")]
            Self::System(d) => d.execute(query),
            Self::Hickory(d) => d.execute(query),
        }
    }
}
