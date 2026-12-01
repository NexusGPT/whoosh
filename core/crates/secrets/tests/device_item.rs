//! Round 13: the iPhone Keychain store's pure parts, checked on any system (no Keychain is touched, on this Mac or elsewhere). The
//! attributes are the ones device_keychain.rs hands to the SecItem calls on iOS; the words are the ones both stores return.
use contracts::{CoreError, KeychainRef};
use secrets::device_item::{self, Accessibility, ItemKey, ItemValue};
use secrets::{keychain_refusal, Namespace, SecretKind};

fn fixture_ref() -> KeychainRef {
    Namespace::production()
        .reference(SecretKind::AccountCredential, "acct-fixture-1")
        .expect("ref")
}

fn values(attributes: &[(ItemKey, ItemValue)], key: ItemKey) -> Vec<&ItemValue> {
    attributes
        .iter()
        .filter(|(k, _)| *k == key)
        .map(|(_, v)| v)
        .collect()
}

/// Fails if any query or write sets synchronizable true (or drops the key, which leaves the read open to an iCloud item).
#[test]
fn iphone_items_never_ride_icloud() {
    for kind in SecretKind::ALL {
        let r = Namespace::production().reference(kind, "q").expect("ref");
        for (call, attributes) in [
            ("search", device_item::search(&r)),
            ("read", device_item::read(&r)),
            ("add", device_item::add(&r)),
        ] {
            assert_eq!(
                values(&attributes, ItemKey::Synchronizable),
                vec![&ItemValue::Bool(false)],
                "{call} {kind:?}"
            );
        }
    }
}

/// Fails if the add or the update leaves the accessibility out (the iPhone's default then applies: readable only while unlocked,
/// so a fetch with the phone locked cannot read the password) or writes another one.
#[test]
fn iphone_items_are_readable_after_first_unlock_on_this_device_only() {
    let want = ItemValue::Accessibility(Accessibility::AfterFirstUnlockThisDeviceOnly);
    assert_eq!(
        values(&device_item::add(&fixture_ref()), ItemKey::Accessible),
        vec![&want],
        "add"
    );
    assert_eq!(
        values(&device_item::update(), ItemKey::Accessible),
        vec![&want],
        "update"
    );
    assert_eq!(
        device_item::ACCESSIBILITY,
        Accessibility::AfterFirstUnlockThisDeviceOnly
    );
    // the search names the item only: an accessibility in it would miss an item written before this round's choice
    assert!(
        values(&device_item::search(&fixture_ref()), ItemKey::Accessible).is_empty(),
        "search"
    );
}

/// Fails if the item is named differently from the Mac's (service = `io.nexus.whoosh.` + kind, account = the stored name), leaves
/// the data-protection Keychain, is not a generic password, or the read does not ask for the bytes.
#[test]
fn iphone_queries_name_the_mac_item_in_the_data_protection_keychain() {
    let r = fixture_ref();
    assert_eq!(r.service, "io.nexus.whoosh.account-credential");
    let search = device_item::search(&r);
    assert_eq!(
        values(&search, ItemKey::Class),
        vec![&ItemValue::GenericPassword]
    );
    assert_eq!(
        values(&search, ItemKey::Service),
        vec![&ItemValue::Text(
            "io.nexus.whoosh.account-credential".into()
        )]
    );
    assert_eq!(
        values(&search, ItemKey::Account),
        vec![&ItemValue::Text("acct-fixture-1".into())]
    );
    assert_eq!(
        values(&search, ItemKey::UseDataProtectionKeychain),
        vec![&ItemValue::Bool(true)]
    );
    assert!(
        values(&search, ItemKey::ReturnData).is_empty(),
        "a delete or an update must not ask for data"
    );
    assert_eq!(
        values(&device_item::read(&r), ItemKey::ReturnData),
        vec![&ItemValue::Bool(true)]
    );
    // the update writes the accessibility only (the store adds the bytes): never a new service or account
    assert_eq!(device_item::update().len(), 1);
}

/// Fails if "not found" (-25300) comes back as a refusal: the engine's start then reads a missing password as a broken Keychain,
/// and a delete of a gone item as a failure.
#[test]
fn not_found_is_not_found_not_a_refusal() {
    let e = keychain_refusal(
        -25300,
        "acct-fixture-1",
        Some("The specified item could not be found in the keychain.".into()),
    );
    assert!(
        matches!(&e, CoreError::NotFound { kind, id } if kind == "secret" && id == "acct-fixture-1"),
        "{e:?}"
    );
}

/// Fails if errSecMissingEntitlement (-34018, an unsigned build) is not a refusal in the Mac's words, or is marked retryable.
#[test]
fn missing_entitlement_is_a_refusal_in_the_engine_words() {
    let e = keychain_refusal(
        -34018,
        "acct-fixture-1",
        Some("A required entitlement isn't present.".into()),
    );
    let CoreError::Action { failure } = &e else {
        panic!("not a refusal: {e:?}")
    };
    assert_eq!(
        failure.reason_words,
        "the Keychain refused: A required entitlement isn't present. (status -34018)"
    );
    assert!(!failure.retryable);
    // the sentence the owner reads on the account at start (rust_core.rs start_stored_account)
    assert_eq!(
        format!("The app could not read this account's password from the Keychain: {e}"),
        "The app could not read this account's password from the Keychain: acct-fixture-1: the Keychain refused: A required entitlement isn't present. (status -34018)"
    );
    let bare = keychain_refusal(-34018, "acct-fixture-1", None);
    assert!(
        matches!(&bare, CoreError::Action { failure } if failure.reason_words == "the Keychain refused (status -34018)"),
        "{bare:?}"
    );
}

/// Fails if a locked phone before its first unlock (-25308, interaction not allowed) is final: the next start must try again.
#[test]
fn a_phone_not_yet_unlocked_is_retryable() {
    let e = keychain_refusal(-25308, "acct-fixture-1", None);
    assert!(
        matches!(&e, CoreError::Action { failure } if failure.retryable),
        "{e:?}"
    );
}
