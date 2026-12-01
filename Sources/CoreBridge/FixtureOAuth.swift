import Foundation

/// Contracts delta 14 under --fixture-core: the bring-your-own OAuth2 sign-in, answered by a FAKE authority inside the
/// fixture core. No browser opens, no network is dialled and no Keychain item is written (the hidden rig shows nothing):
/// StartOAuthSignIn moves the draft to Waiting with an authorize URL on the fake authority's address, and the provider's
/// answer arrives with `fixture oauth approve|refuse <address> [words]` (ControlSocket), as a person finishing or
/// cancelling the sign-in in the browser would. The client ID is checked by the contract's own rule
/// (`checkOauthClientId`), so a wrong paste is refused in the real words.
final class FixtureOAuthBook: @unchecked Sendable {
    struct Draft { var provider: OAuthProvider; var clientId: String; var state: OAuthSignInState }
    private(set) var drafts: [String: Draft] = [:]
    /// The fake authority's address; never dialled (the answer comes by the fixture verb).
    static let authority = "http://127.0.0.1/fixture-authority"

    func setClient(_ draft: String, provider: OAuthProvider, clientId: String) throws {
        let d = try oauthAccountDraftId(address: draft)
        let id = try checkOauthClientId(provider: provider, clientId: clientId)
        drafts[d] = Draft(provider: provider, clientId: id, state: .ready)
    }

    func start(_ draft: String) throws {
        let d = try oauthAccountDraftId(address: draft)
        guard var e = drafts[d] else {
            throw CoreError.Invalid(field: "client_id", reasonWords: "paste the client ID of the app you registered first")
        }
        let scope = oauthEndpoints(provider: e.provider).scopes.joined(separator: " ")
        var q = URLComponents(string: Self.authority + "/authorize")!
        q.queryItems = [URLQueryItem(name: "client_id", value: e.clientId), URLQueryItem(name: "response_type", value: "code"),
                        URLQueryItem(name: "scope", value: scope), URLQueryItem(name: "code_challenge_method", value: "S256"),
                        URLQueryItem(name: "login_hint", value: d)]
        e.state = .waiting(authorizeUrl: q.url!.absoluteString)
        drafts[d] = e
    }

    /// The fake authority's answer: approve makes the sign-in Done; refuse carries the provider's words.
    func answer(_ draft: String, approve: Bool, words: String) throws {
        let d = try oauthAccountDraftId(address: draft)
        guard var e = drafts[d], case .waiting = e.state else {
            throw CoreError.Invalid(field: "sign_in", reasonWords: "no sign-in is waiting for \(d)")
        }
        e.state = approve ? .done : .refused(words: words.isEmpty ? "the provider refused the sign-in" : "the provider refused the sign-in: \(words)")
        drafts[d] = e
    }

    /// A208, the phone's sign-in by the app's own address, with the engine's rules (core/crates/oauth/src/flow.rs `finish_in_app`):
    /// `StartOAuthSignInInApp` reads Waiting on an authorize URL that returns to `whoosh://oauth/callback` with a state and a PKCE
    /// challenge (random, never a provider's); `FinishOAuthSignIn` takes the URL the sheet came back with, once: the right state makes
    /// the sign-in Done (the fake authority approves; nothing is exchanged), a wrong state, another address, a provider's error or an
    /// empty answer (the sheet closed) read Refused in the engine's words, and an answer with no sign-in waiting is refused.
    private(set) var pendingState: [String: String] = [:]
    static let appRedirect = "whoosh://oauth/callback"

    func inApp(_ command: Command) throws -> CommandOutcome {
        switch command {
        case .startOAuthSignInInApp(let draft): try startInApp(draft)
        case .finishOAuthSignIn(let draft, let url): try finishInApp(draft, url)
        default: throw CoreError.Invalid(field: "command", reasonWords: "this is not a sign-in command")
        }
        return CommandOutcome(undoEntryId: nil, createdId: nil)
    }

    private static func randomWord() -> String {
        (0..<32).map { _ in String("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_".randomElement()!) }.joined()
    }

    func startInApp(_ draft: String) throws {
        let d = try oauthAccountDraftId(address: draft)
        guard var e = drafts[d] else {
            throw CoreError.Invalid(field: "client_id", reasonWords: "paste the client ID of the app you registered first")
        }
        let state = Self.randomWord()
        let scope = oauthEndpoints(provider: e.provider).scopes.joined(separator: " ")
        var q = URLComponents(string: Self.authority + "/authorize")!
        q.queryItems = [URLQueryItem(name: "client_id", value: e.clientId), URLQueryItem(name: "response_type", value: "code"),
                        URLQueryItem(name: "redirect_uri", value: Self.appRedirect), URLQueryItem(name: "scope", value: scope),
                        URLQueryItem(name: "state", value: state), URLQueryItem(name: "code_challenge", value: Self.randomWord()),
                        URLQueryItem(name: "code_challenge_method", value: "S256"), URLQueryItem(name: "login_hint", value: d)]
        e.state = .waiting(authorizeUrl: q.url!.absoluteString)
        drafts[d] = e
        pendingState[d] = state
    }

    func finishInApp(_ draft: String, _ url: String) throws {
        let d = try oauthAccountDraftId(address: draft)
        guard let want = pendingState.removeValue(forKey: d), var e = drafts[d] else {
            throw CoreError.Invalid(field: "callback_url", reasonWords: "no sign-in of this address is waiting for an answer, so this answer was not used")
        }
        func refuse(_ words: String) throws -> Never {
            e.state = .refused(words: words)
            drafts[d] = e
            throw CoreError.Invalid(field: "callback_url", reasonWords: words)
        }
        let trimmed = url.trimmingCharacters(in: .whitespaces)
        if trimmed.isEmpty { try refuse("the sign-in sheet was closed before the sign-in finished; nothing was saved") }
        let base = trimmed.split(separator: "?", maxSplits: 1).first.map(String.init) ?? trimmed
        if base != Self.appRedirect { try refuse("the answer did not come back to this app's sign-in address, so it was not used") }
        let items = URLComponents(string: trimmed)?.queryItems ?? []
        func get(_ k: String) -> String? { items.first { $0.name == k }?.value }
        if get("state") != want { try refuse("the answer did not carry this sign-in's state, so it was not used") }
        if let err = get("error") { try refuse("the provider refused the sign-in: \(get("error_description") ?? err)") }
        if get("code") == nil { try refuse("the answer carried no code, so the sign-in did not finish") }
        e.state = .done
        drafts[d] = e
    }

    func state(_ draft: String) -> OAuthSignInState {
        guard let d = try? oauthAccountDraftId(address: draft) else { return .needsClientId }
        return drafts[d]?.state ?? .needsClientId
    }
}
