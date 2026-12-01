import Foundation

/// The acts of the account page (screen 54) and of the removal review: the drawn controls and the socket's clicks both call these, so a press
/// and a click do the same. The account is the one the page shows (`SettingsPhoneState.accountId`). Words and writes are the Mac's
/// (`AccountsSession`: pause, banners, the removal review); only the removal sentence and the sign-in door are the phone's.
@MainActor
enum SettingsPhoneAccountActs {
    private static var state: SettingsPhoneState { .shared }
    private static var session: AccountsSession { .shared }
    private static var id: String { state.accountId }

    static func pause() -> Bool { session.togglePause(id) }
    static func banners() -> Bool { session.toggleNotifications(id) }

    /// Sign in again. The test engine takes it as a successful sign-in; a real account of a provider with its own sign-in goes there; a password
    /// account enters its password again on the add-account screen. The Mac's door is never used for it: it names a Mac screen.
    static func signIn(_ m: AppModel) -> Bool {
        guard session.entry(id) != nil else { return false }
        if CoreHost.shared.fixture != nil { return session.signInAgain(id, model: m) }
        // A208: the route comes from the provider the core stored for the account, never from its address's domain (a Microsoft 365
        // account on a company's own domain is in no domain list): SignInController.signInAgain(accountId:). Nil = a password account.
        if let started = SignInController.shared.signInAgain(accountId: id, model: m) { return started }
        return SettingsPhoneAddAccount.shared.open()
    }

    /// Signature: the field takes the focus (the socket's `type` then fills it, as on the Mac), Save writes it with the core's `setSignature`.
    static func focusSignature() -> Bool { guard session.entry(id) != nil else { return false }; session.fieldFocus = .signature(id); return true }
    static func saveSignature() -> Bool { let ok = session.submitSignature(id); if ok { session.clearDrafts() }; return ok }

    static func pickColour(_ hex: String) -> Bool { session.pickColour(hex, for: id) }

    /// Asks for the review: nothing is touched until Remove.
    static func askRemove() -> Bool { session.askRemove(id) }
    static func cancelRemove() -> Bool { session.removing = nil; return true }

    /// Remove: the core's command through the Mac's session; on success the page has nothing left to show, so it steps back to the list.
    static func confirmRemove() -> Bool {
        let ok = session.confirmRemove()
        if ok { _ = state.back() }
        return ok
    }

    /// What the review says the removal takes, in the phone's words from the core's own counts: the account, this iPhone, the mail and the sign-in,
    /// and what was still waiting to send. The core's sentence names "this Mac", so it is not used here.
    static func sentence(_ a: AccountEntry) -> String {
        let base = SettingsPhoneWords.removes(a.name)
        guard let r = CoreHost.shared.core.accountRemoval(accountId: a.id), r.outbox > 0 else { return base }
        return base + " " + SettingsPhoneWords.unsent(r.outbox)
    }
}
