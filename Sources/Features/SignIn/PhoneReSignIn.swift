import Foundation

/// A208: "Sign in again" on an iPhone for a Microsoft account (Settings: SettingsPhoneAccountActs -> AccountsSession.signInAgain ->
/// SignInController.beginMailSignIn). It runs the CORE's sign-in by the app's own address, the add path's door: SetOAuthClient with the
/// default registration, StartOAuthSignInInApp (return address whoosh://oauth/callback, no loopback, no browser), the iPhone's own sheet
/// (PhoneSignInSheet), FinishOAuthSignIn with the URL it came back with, then the state until Done or Refused. The refresh token is
/// written to the core's Keychain item of that address, the one the stored account refreshes from. Never the Mac's loopback
/// (StartOAuthSignIn), and never the Swift route that needs a plist client ID (SignInService). Google and Fastmail keep their own route.
@MainActor
enum PhoneReSignIn {
    /// What one engine step answered: the URL to open, or the refusal as the phone shows it (the catalogue's sentence for the engine's
    /// code, in the phone's language; the engine's English words are never shown alone). Never a code or a token.
    struct Step: Sendable { let url: String?; let words: String? }

    /// The catalogue sentence of an engine refusal: its code (`ActionFailed.code`, or the `code: words` tag of a state read), else the
    /// sign-in refusal's sentence.
    nonisolated static func sentence(code: String?, words: String) -> String {
        if let p = EngineRefusal.parse(words) { return EngineRefusal.sentence(p.code) }
        if let code, EngineRefusal.owns(code) { return EngineRefusal.sentence(code) }
        return EngineRefusal.sentence("oauth.refused")
    }

    /// Starts the sign-in; `ended` gets `.done(.microsoft)` or `.failed(words)`. False when the address is not one.
    static func begin(address: String, core: WhooshCore, ended: @escaping @MainActor (SignInController.Phase) -> Void) -> Bool {
        guard let draft = try? oauthAccountDraftId(address: address) else { ended(.failed(Words.text("Type your address first."))); return false }
        let clientId = DefaultSignInClients.microsoftInUse   // used only when the core holds no client ID of this account
        Task { @MainActor in
            let step = await Task.detached { start(core, draft, clientId) }.value
            guard let url = step.url else { ended(.failed(step.words ?? Words.text("The sign-in sheet could not open."))); return }
            open(url, core: core, draft: draft, ended: ended)
        }
        return true
    }

    /// Opens the sheet on `url`; its answer goes to FinishOAuthSignIn, then the state is read until it leaves Waiting. A single-tenant
    /// fallback reads Waiting on a new URL: that one is opened in turn.
    private static func open(_ url: String, core: WhooshCore, draft: String, ended: @escaping @MainActor (SignInController.Phase) -> Void) {
        PhoneSignInSheet.shared.present(url) { answer in
            Task { @MainActor in
                var back = ""
                if case .callback(let u) = answer { back = u }
                let sent = back
                let words = await Task.detached { finish(core, draft, sent) }.value
                switch answer {
                case .cancelled: ended(.failed(Words.text(SignInWords.cancelled))); return
                case .failed(let w): ended(.failed(w)); return
                case .callback: break
                }
                if let words { ended(.failed(words)); return }
                while true {
                    try? await Task.sleep(nanoseconds: 500_000_000)
                    let s = await Task.detached { core.oauthSignInState(accountDraftId: draft) }.value
                    switch s {
                    case .done: ended(.done(.microsoft)); return
                    case .refused(let w): ended(.failed(sentence(code: nil, words: w))); return
                    case .waiting(let next) where next != url: open(next, core: core, draft: draft, ended: ended); return
                    case .waiting: continue
                    default: ended(.failed(Words.text("The sign-in sheet closed without an answer."))); return
                    }
                }
            }
        }
    }

    nonisolated static func start(_ core: WhooshCore, _ draft: String, _ clientId: String?) -> Step {
        do {
            // the account's OWN client ID first (the core reads it back from the account's Keychain item); the default only when none is stored
            do { _ = try core.run(command: .startOAuthSignInInApp(accountDraftId: draft)) }
            catch CoreError.Action(let f) where f.code == "oauth.no_client_id" {
                guard let clientId else { return Step(url: nil, words: Words.text(SignInWords.noRegistration)) }
                _ = try core.run(command: .setOAuthClient(accountDraftId: draft, provider: .microsoft, clientId: clientId))
                _ = try core.run(command: .startOAuthSignInInApp(accountDraftId: draft))
            }
        } catch CoreError.Action(let f) { return Step(url: nil, words: sentence(code: f.code, words: f.reasonWords)) }
        catch CoreError.Invalid(_, let w) { return Step(url: nil, words: sentence(code: nil, words: w)) }
        catch { return Step(url: nil, words: sentence(code: nil, words: "\(error)")) }
        switch core.oauthSignInState(accountDraftId: draft) {
        case .waiting(let url): return Step(url: url, words: nil)
        case .refused(let w): return Step(url: nil, words: sentence(code: nil, words: w))
        default: return Step(url: nil, words: nil)
        }
    }

    /// The sheet's answer to the engine; nil when it was taken, else the refusal's catalogue sentence (the engine's words never echo the URL).
    nonisolated static func finish(_ core: WhooshCore, _ draft: String, _ callbackURL: String) -> String? {
        do { _ = try core.run(command: .finishOAuthSignIn(accountDraftId: draft, callbackUrl: callbackURL)) }
        catch CoreError.Action(let f) { return sentence(code: f.code, words: f.reasonWords) }
        catch CoreError.Invalid(_, let w) { return sentence(code: nil, words: w) }
        catch { return sentence(code: nil, words: "\(error)") }
        return nil
    }
}
