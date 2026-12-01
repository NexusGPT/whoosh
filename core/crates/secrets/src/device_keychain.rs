//! The iPhone's Keychain store (iOS only, round 13): one generic-password item per secret in the data-protection Keychain, made
//! with the SecItem calls from the attributes device_item.rs chooses. Service and account are the Mac's (`Namespace::reference`);
//! the items never ride iCloud and stay on this device. Every status the system returns is said in the Mac store's words
//! (refusal.rs): errSecMissingEntitlement (-34018) on an unsigned build is a refusal, never a panic.
use contracts::{CoreError, KeychainRef};
use core_foundation::base::{CFType, CFTypeRef, TCFType};
use core_foundation::boolean::CFBoolean;
use core_foundation::data::CFData;
use core_foundation::dictionary::CFDictionary;
use core_foundation::string::{CFString, CFStringRef};
use security_framework_sys::access_control::kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly;
use security_framework_sys::base::errSecDuplicateItem;
use security_framework_sys::item::{
    kSecAttrAccount, kSecAttrService, kSecAttrSynchronizable, kSecClass, kSecClassGenericPassword,
    kSecReturnData, kSecUseDataProtectionKeychain, kSecValueData,
};
use security_framework_sys::keychain_item::{
    SecItemAdd, SecItemCopyMatching, SecItemDelete, SecItemUpdate,
};

use crate::device_item::{self, Accessibility, ItemKey, ItemValue};
use crate::refusal::{os_refusal, ITEM_NOT_FOUND};
use crate::{DeleteSecret, Namespace, ReadSecret, Secret, SecretKind, StoreSecret};

#[link(name = "Security", kind = "framework")]
extern "C" {
    // The key an item's accessibility is written under; security-framework-sys 2.17 declares its values, not the key.
    static kSecAttrAccessible: CFStringRef;
}

pub struct DeviceKeychain {
    namespace: Namespace,
}

impl DeviceKeychain {
    pub fn new(namespace: Namespace) -> Self {
        DeviceKeychain { namespace }
    }
    pub fn namespace(&self) -> &Namespace {
        &self.namespace
    }
}

fn key(k: ItemKey) -> CFString {
    let constant = unsafe {
        match k {
            ItemKey::Class => kSecClass,
            ItemKey::Service => kSecAttrService,
            ItemKey::Account => kSecAttrAccount,
            ItemKey::Synchronizable => kSecAttrSynchronizable,
            ItemKey::UseDataProtectionKeychain => kSecUseDataProtectionKeychain,
            ItemKey::Accessible => kSecAttrAccessible,
            ItemKey::ReturnData => kSecReturnData,
        }
    };
    unsafe { CFString::wrap_under_get_rule(constant) }
}

fn value(v: &ItemValue) -> CFType {
    match v {
        ItemValue::GenericPassword => {
            unsafe { CFString::wrap_under_get_rule(kSecClassGenericPassword) }.into_CFType()
        }
        ItemValue::Text(s) => CFString::from(s.as_str()).into_CFType(),
        ItemValue::Bool(b) => CFBoolean::from(*b).into_CFType(),
        ItemValue::Accessibility(Accessibility::AfterFirstUnlockThisDeviceOnly) => unsafe {
            CFString::wrap_under_get_rule(kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly)
        }
        .into_CFType(),
    }
}

/// The dictionary a SecItem call takes; the secret's bytes join it only here, as kSecValueData.
fn dictionary(
    attributes: &[(ItemKey, ItemValue)],
    secret: Option<&Secret>,
) -> CFDictionary<CFString, CFType> {
    let mut pairs: Vec<(CFString, CFType)> = attributes
        .iter()
        .map(|(k, v)| (key(*k), value(v)))
        .collect();
    if let Some(s) = secret {
        pairs.push((
            unsafe { CFString::wrap_under_get_rule(kSecValueData) },
            CFData::from_buffer(s.expose()).into_CFType(),
        ));
    }
    CFDictionary::from_CFType_pairs(&pairs)
}

impl StoreSecret for DeviceKeychain {
    fn execute(
        &self,
        kind: SecretKind,
        name: &str,
        secret: &Secret,
    ) -> Result<KeychainRef, CoreError> {
        let reference = self.namespace.reference(kind, name)?;
        let add = dictionary(&device_item::add(&reference), Some(secret));
        let mut status = unsafe { SecItemAdd(add.as_concrete_TypeRef(), std::ptr::null_mut()) };
        if status == errSecDuplicateItem {
            let search = dictionary(&device_item::search(&reference), None);
            let update = dictionary(&device_item::update(), Some(secret));
            status = unsafe {
                SecItemUpdate(search.as_concrete_TypeRef(), update.as_concrete_TypeRef())
            };
        }
        if status != 0 {
            return Err(os_refusal(status, name));
        }
        Ok(reference)
    }
}

impl ReadSecret for DeviceKeychain {
    fn execute(&self, reference: &KeychainRef) -> Result<Secret, CoreError> {
        self.namespace.kind_of(reference)?;
        let query = dictionary(&device_item::read(reference), None);
        let mut found: CFTypeRef = std::ptr::null();
        let status = unsafe { SecItemCopyMatching(query.as_concrete_TypeRef(), &mut found) };
        if status != 0 {
            return Err(os_refusal(status, &reference.account));
        }
        if found.is_null() {
            return Err(CoreError::NotFound {
                kind: "secret".into(),
                id: reference.account.clone(),
            });
        }
        let data = unsafe { CFData::wrap_under_create_rule(found as _) };
        Ok(Secret::new(data.bytes().to_vec()))
    }
}

impl DeleteSecret for DeviceKeychain {
    fn execute(&self, reference: &KeychainRef) -> Result<(), CoreError> {
        self.namespace.kind_of(reference)?;
        let query = dictionary(&device_item::search(reference), None);
        match unsafe { SecItemDelete(query.as_concrete_TypeRef()) } {
            0 => Ok(()),
            ITEM_NOT_FOUND => Ok(()),
            status => Err(os_refusal(status, &reference.account)),
        }
    }
}
