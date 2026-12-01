import Foundation

/// The socket's clicks of the Settings screen. A click runs the same act as the drawn control of the same id (the verb never presses the glass).
/// Built when asked, so the rows that exist now (accounts, kinds, slots) have their ids; a click on an id with no act answers no.
@MainActor
enum SettingsPhoneClicks {
    private static var state: SettingsPhoneState { .shared }
    private static let accountRowsCap = 40

    static func all() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            "iphone-settings.back": { m in state.leave(m); return true },
            "iphone-settings.done": { m in state.close(m); return true },
            PhoneKeySet.id(SettingsPhoneKeys.surface, .field): { _ in state.startFinder(); return true },
            "iphone-settings.find.cancel": { _ in state.closeFinder(); return true },
            "iphone-settings.row.outside": { _ in SettingsPhoneOutside.shared.open(); return true },
            SettingsPhoneAddAccount.ax: { _ in SettingsPhoneAddAccount.shared.open() },
            "iphone-settings.sync.now": { m in
                guard SettingsPhoneSync.read(m).phase != .unpaired else { return false }
                state.syncNow(m); return true
            },
            SettingsPhoneQuickStart.ax: { m in SettingsPhoneQuickStart.shared.showAgain(m) },
            "iphone-settings.general.emblems": { _ in GeneralStore.shared.setShowEmblems(!GeneralStore.shared.showEmblems) },
            "iphone-settings.general.undo": { _ in state.toggleChoice("undo"); return true },
        ]
        for item in SettingsPhoneGroup.items { c["iphone-settings.row.\(item.id)"] = { _ in item.open(state) } }
        for p in [SettingsPhonePage.language, .appearance] { c["iphone-settings.row.\(p.rawValue)"] = { _ in state.open(p); return true } }
        for i in 0..<accountRowsCap {
            c["iphone-settings.accounts.row.\(i)"] = { _ in
                let rows = SettingsPhoneAccounts.ordered(AccountsSession.shared)
                guard rows.indices.contains(i) else { return false }
                state.openAccount(rows[i].id); return true
            }
        }
        c["iphone-settings.accounts.edit"] = { _ in state.editing.toggle(); return true }
        for i in 0..<accountRowsCap {
            for (word, step) in [("up", -1), ("down", 1)] {
                c["iphone-settings.accounts.row.\(i).\(word)"] = { _ in
                    let rows = SettingsPhoneAccounts.ordered(AccountsSession.shared)
                    guard rows.indices.contains(i) else { return false }
                    return SettingsPhoneAccounts.move(rows[i].id, by: step, AccountsSession.shared)
                }
            }
        }
        for n in GeneralStore.undoChoices {
            c["iphone-settings.general.undo.\(n)"] = { _ in let ok = GeneralStore.shared.setUndoSeconds(n); state.openChoice = ""; return ok }
        }
        for choice in SettingsPhoneLanguagePage.choices {
            c["iphone-settings.language.\(choice.code)"] = { _ in GeneralStore.shared.setLanguage(choice.code) }
        }
        for a in GeneralStore.Appearance.allCases {
            c["iphone-settings.appearance.\(a.rawValue)"] = { _ in GeneralStore.shared.setAppearance(a) }
        }
        // The test door of the word guard: registered on a test copy only (the rig's socket); a real copy has no such id and no click answers it.
        if SettingsPhoneState.testCopy { c["iphone-settings.test-appear"] = { m in state.appeared(m); return true } }
        account(&c); swipes(&c)
        return c
    }

    private static func account(_ c: inout [String: (AppModel) -> Bool]) {
        c["iphone-settings.account.signature"] = { _ in SettingsPhoneAccountActs.focusSignature() }
        c["iphone-settings.account.signature.save"] = { _ in SettingsPhoneAccountActs.saveSignature() }
        c["iphone-settings.account.by-kind"] = { _ in state.open(.notifications); return true }
        for hex in AccountsSession.shared.accounts.map(\.colour) where !hex.isEmpty {
            c["iphone-settings.account.colour." + SettingsPhoneAccounts.hexId(hex)] = { _ in SettingsPhoneAccountActs.pickColour(hex) }
        }
        c["iphone-settings.account.top-back"] = { _ in state.back() }
        c["iphone-settings.account.pause"] = { _ in SettingsPhoneAccountActs.pause() }
        c["iphone-settings.account.notifications"] = { _ in SettingsPhoneAccountActs.banners() }
        c["iphone-settings.account.sign-in"] = { m in SettingsPhoneAccountActs.signIn(m) }
        c["iphone-settings.account.remove"] = { _ in SettingsPhoneAccountActs.askRemove() }
        c["iphone-settings.account.remove.cancel"] = { _ in SettingsPhoneAccountActs.cancelRemove() }
        c["iphone-settings.account.remove.confirm"] = { _ in SettingsPhoneAccountActs.confirmRemove() }
    }

    /// The four slots' lines and picks; and the sample row's four swipes (the same act as the finger and the row's named accessibility actions).
    private static func swipes(_ c: inout [String: (AppModel) -> Bool]) {
        for slot in SwipeSlot.allCases {
            c["iphone-settings.swipes.\(slot.rawValue)"] = { _ in state.toggleChoice(slot.rawValue); return true }
            for a in SwipeAction.allCases { c["iphone-settings.swipes.\(slot.rawValue).\(a.rawValue)"] = { _ in SettingsPhoneSwipes.set(slot, a) } }
            c["\(SettingsPhoneSwipes.sampleAx).\(slot.rawValue)"] = { _ in SettingsPhoneSwipes.tried(slot); return true }
            c["\(SettingsPhoneSwipes.sampleAx).\(slot.rawValue).peek"] = { _ in SwipePeek.shared.hold(SettingsPhoneSwipes.sampleAx, slot); return true }
        }
    }
}
