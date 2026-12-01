import Foundation

/// A208: "Sign in again" on the Mac for a Microsoft account (Settings: AccountsSession.signInAgain -> SignInController.signInAgain(accountId:)).
/// It runs the CORE's own sign-in, the loopback route the Mac's Add account uses: StartOAuthSignIn with the account's OWN client ID (the core
/// reads it back from the account's Keychain item; SetOAuthClient with the default registration only when none is stored), then (the core opens the person's browser itself and waits on its loopback), then the state until Done or Refused. The
/// new refresh token lands in the account's own Keychain item and the core resumes the account's sync when it ends Done
/// (core/crates/engine/src/sign_in/in_app.rs `start_for`); no account is added. This file opens no browser and no window: the core's
/// opener does, and a hidden test copy's core plays the browser itself (sign_in/mod.rs `SignInParts::production`).
@MainActor
enum MacReSignIn {
    /// Starts the sign-in; `ended` gets `.done(.microsoft)` or `.failed(words)` (the catalogue's sentence). False when the address is not one.
    static func begin(address: String, core: WhooshCore, ended: @escaping @MainActor (SignInController.Phase) -> Void) -> Bool {
        guard let draft = try? oauthAccountDraftId(address: address) else { ended(.failed(Words.text("Type your address first."))); return false }
        let clientId = DefaultSignInClients.microsoftInUse   // used only when the core holds no client ID of this account
        Task { @MainActor in
            if let words = await Task.detached(operation: { start(core, draft, clientId) }).value { ended(.failed(words)); return }
            while true {
                try? await Task.sleep(nanoseconds: 500_000_000)
                let s = await Task.detached { core.oauthSignInState(accountDraftId: draft) }.value
                switch s {
                case .done: ended(.done(.microsoft)); return
                case .refused(let w): ended(.failed(PhoneReSignIn.sentence(code: nil, words: w))); return
                case .waiting: continue
                default: ended(.failed(PhoneReSignIn.sentence(code: nil, words: ""))); return
                }
            }
        }
        return true
    }

    /// The start with the account's OWN client ID, which the core reads back from the account's Keychain item; only when the core holds
    /// none (`oauth.no_client_id`) the default registration is set and the start runs again. Nil when the sign-in is waiting, else the
    /// refusal's catalogue sentence.
    nonisolated static func start(_ core: WhooshCore, _ draft: String, _ clientId: String?) -> String? {
        do {
            do { _ = try core.run(command: .startOAuthSignIn(accountDraftId: draft)) }
            catch CoreError.Action(let f) where f.code == "oauth.no_client_id" {
                guard let clientId else { return Words.text(SignInWords.noRegistration) }
                _ = try core.run(command: .setOAuthClient(accountDraftId: draft, provider: .microsoft, clientId: clientId))
                _ = try core.run(command: .startOAuthSignIn(accountDraftId: draft))
            }
        } catch CoreError.Action(let f) { return PhoneReSignIn.sentence(code: f.code, words: f.reasonWords) }
        catch CoreError.Invalid(_, let w) { return PhoneReSignIn.sentence(code: nil, words: w) }
        catch { return PhoneReSignIn.sentence(code: nil, words: "\(error)") }
        return nil
    }
}
