//! The secrets lane: Keychain adapter and ports. The database never holds a secret; it holds
//! the `KeychainRef` this crate returns (docs/DATA-MAP.md, CREDENTIAL records).
// round 13: the iPhone store's item, as plain data (tested on the Mac), and the Keychain's words shared by both stores
pub mod device_item;
mod kind;
mod memory;
mod port;
mod refusal;
// rig-core: the hidden test copy's keyring, kept in one file of its run folder (test data only)
mod rig_file;
mod secret;

#[cfg(target_os = "macos")]
mod keychain;

#[cfg(target_os = "ios")]
mod device_keychain;

pub use kind::{Namespace, SecretKind};
pub use memory::MemoryKeychain;
pub use port::{DeleteSecret, ReadSecret, StoreSecret};
pub use refusal::{keychain_refusal, ITEM_NOT_FOUND};
pub use rig_file::RigFileKeychain;
pub use secret::Secret;

#[cfg(target_os = "macos")]
pub use keychain::{ItemAttributes, Keychain, SyncMode};

#[cfg(target_os = "ios")]
pub use device_keychain::DeviceKeychain;
