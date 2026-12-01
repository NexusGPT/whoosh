//! The iPhone's Keychain item as plain data (round 13): the attributes that name one item, and what an add or an update writes.
//! device_keychain.rs turns these into the SecItem dictionaries on iOS; this file has no system calls, so `cargo test -p secrets`
//! checks the choices on the Mac without touching any Keychain.
//!
//! The choices: a generic password in the data-protection Keychain; service and account as on the Mac (`Namespace::reference`);
//! never synchronised to iCloud (the Mac production copy's `SyncMode::LocalOnly` reading); readable from the first unlock after a
//! restart, also while the phone is locked (a fetch in the background), and on this device only (a backup restored on another
//! phone carries no password). No access group: the app's own default group.
use contracts::KeychainRef;

/// One attribute key of a SecItem dictionary (the `kSec*` constant device_keychain.rs maps it to is named on each).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ItemKey {
    /// kSecClass
    Class,
    /// kSecAttrService
    Service,
    /// kSecAttrAccount
    Account,
    /// kSecAttrSynchronizable
    Synchronizable,
    /// kSecUseDataProtectionKeychain
    UseDataProtectionKeychain,
    /// kSecAttrAccessible
    Accessible,
    /// kSecReturnData
    ReturnData,
}

/// When the iPhone lets the engine read an item.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Accessibility {
    /// kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
    AfterFirstUnlockThisDeviceOnly,
}

/// One attribute value.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ItemValue {
    /// kSecClassGenericPassword
    GenericPassword,
    Text(String),
    Bool(bool),
    Accessibility(Accessibility),
}

pub type Attributes = Vec<(ItemKey, ItemValue)>;

/// The accessibility every item is written with.
pub const ACCESSIBILITY: Accessibility = Accessibility::AfterFirstUnlockThisDeviceOnly;

/// What names one item, for a read, an update or a delete: its class, service and account, the local store (never iCloud), the
/// data-protection Keychain.
pub fn search(reference: &KeychainRef) -> Attributes {
    vec![
        (ItemKey::Class, ItemValue::GenericPassword),
        (ItemKey::Service, ItemValue::Text(reference.service.clone())),
        (ItemKey::Account, ItemValue::Text(reference.account.clone())),
        (ItemKey::Synchronizable, ItemValue::Bool(false)),
        (ItemKey::UseDataProtectionKeychain, ItemValue::Bool(true)),
    ]
}

/// A read: the item's search, asking for its bytes back.
pub fn read(reference: &KeychainRef) -> Attributes {
    let mut a = search(reference);
    a.push((ItemKey::ReturnData, ItemValue::Bool(true)));
    a
}

/// A new item: the search plus when it can be read. The secret's bytes are added by the store, never kept here.
pub fn add(reference: &KeychainRef) -> Attributes {
    let mut a = search(reference);
    a.push((ItemKey::Accessible, ItemValue::Accessibility(ACCESSIBILITY)));
    a
}

/// What an update of an existing item writes besides the bytes: the same accessibility, so an older item takes it too.
pub fn update() -> Attributes {
    vec![(ItemKey::Accessible, ItemValue::Accessibility(ACCESSIBILITY))]
}
