import SwiftUI

/// The Mailboxes screen's keys, registered once with the frame (docs/IPHONE-CONTRACT.md section 3; PhoneFrameRegistration.swift is the pattern). The frame
/// draws them: on the phone the foot bar (way out, the field, the field's key), on the closed Duo the side column (way out, act, tools, a space, the
/// field's key). The accepted drawing: screen 16's foot is Back, "Go to…", Settings; screen 17's foot is Back, "Find an account", "+" (Add account); the Duo's
/// column for 16 reads Back, Edit, a space, Settings (docs/design/boards/iphone-duo-s1/d.mjs, K.boxes).
@MainActor
enum MailboxesKeys {
    static let surface = "iphone-mailboxes"
    /// Screen 17's "+" key: its id is the one the check clicks (the frame registers a key's act under its id).
    static let addAccountId = "iphone-mailboxes.add-account"

    static func set() -> PhoneKeySet? {
        let st = MailboxesPhoneState.shared
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        // "Go to…" and "Find an account" open the phone palette, whose "Go to" lines list the mailboxes, labels and accounts (PalettePhone).
        let go = { PalettePhone.open() }
        if st.mode == .accounts {
            return PhoneKeySet(surface: surface, keys: [
                PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "chevron.left", word: "Back") { st.leave() },
                PhoneKey(id: id(.act, nil), slot: .act, symbol: "checkmark", word: "Done") { st.leave() },
                PhoneKey(id: id(.field, nil), slot: .field, symbol: "magnifyingglass", word: "Find an account") { _ = go() },
                // The drawing's "+" (owner 2026-11-19: a phone can be standalone and connected to the Mac, so it adds an account itself). It replaces the Settings key
                // on screen 17 only; the quick start part registers the screen `iphone-add-account` (this part names only its id). The key's id is the act's id.
                PhoneKey(id: addAccountId, slot: .fieldKey, symbol: "plus", word: "Add account") { _ = PhoneRouter.shared.openPart("iphone-add-account") },
            ])
        }
        return PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "chevron.left", word: "Back") { PhoneRouter.shared.showInbox() },
            PhoneKey(id: id(.tools, 0), slot: .tools, symbol: st.editing ? "checkmark" : "line.3.horizontal", word: st.editing ? "Done" : "Edit") { st.toggleEditing() },
            PhoneKey(id: id(.field, nil), slot: .field, symbol: "magnifyingglass", word: "Go to…") { _ = go() },
            PhoneKey(id: id(.fieldKey, nil), slot: .fieldKey, symbol: "gear", word: "Settings") { PhoneRouter.shared.openSettings() },
        ])
    }
}
