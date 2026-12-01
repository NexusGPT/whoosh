//! The Keychain's answers in the engine's words, one vocabulary for the Mac store (keychain.rs) and the iPhone store
//! (device_keychain.rs). `keychain_refusal` is pure: the OS's own sentence is passed in, so the mapping is tested on any system.
use contracts::{ActionFailed, CoreError};

/// errSecItemNotFound: the item is gone. A read answers `NotFound`; a delete counts it as done.
pub const ITEM_NOT_FOUND: i32 = -25300;

/// A Keychain status as the engine says it. `os_text` is the system's sentence for the status, when it has one.
pub fn keychain_refusal(status: i32, account: &str, os_text: Option<String>) -> CoreError {
    if status == ITEM_NOT_FOUND {
        return CoreError::NotFound {
            kind: "secret".into(),
            id: account.to_string(),
        };
    }
    let words = match os_text {
        Some(text) => format!("the Keychain refused: {text} (status {status})"),
        None => format!("the Keychain refused (status {status})"),
    };
    // -128 user cancelled, -25308 interaction not allowed, -25293 auth failed: the owner can retry.
    let retryable = matches!(status, -128 | -25308 | -25293);
    CoreError::Action {
        failure: ActionFailed {
            account_name: account.to_string(),
            reason_words: words,
            retryable,
            code: None,
        },
    }
}

/// The system's own sentence for a status (SecCopyErrorMessageString: macOS, and iOS from 11.3).
#[cfg(any(target_os = "macos", target_os = "ios"))]
pub(crate) fn os_text(status: i32) -> Option<String> {
    use core_foundation::base::TCFType;
    use core_foundation::string::CFString;
    let s = unsafe {
        security_framework_sys::base::SecCopyErrorMessageString(status, std::ptr::null_mut())
    };
    if s.is_null() {
        return None;
    }
    Some(unsafe { CFString::wrap_under_create_rule(s) }.to_string())
}

/// A status from the Security framework, in the engine's words.
#[cfg(any(target_os = "macos", target_os = "ios"))]
pub(crate) fn os_refusal(status: i32, account: &str) -> CoreError {
    keychain_refusal(status, account, os_text(status))
}
