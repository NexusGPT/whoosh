import Foundation
#if os(macOS)
import AppKit
#endif

/// Bring your own sign-in (PRD 2026-11-09 "Adding an account must be as easy as Thunderbird"): Whoosh ships no Microsoft or Google client
/// ID and submits nothing to either, ever. For a Microsoft 365 or Google Workspace address the person pastes THEIR organisation's app ID
/// once; the core keeps it in the Keychain and Sign in runs its PKCE loopback flow. The doors are contract delta 14's:
///   · command `SetOAuthClient { account_draft_id, provider, client_id }`: the ID checked by the provider's shape, a wrong paste refused in words
///   · command `StartOAuthSignIn { account_draft_id }`
///   · read `oauth_sign_in_state(account_draft_id)`: NeedsClientId · Ready · Waiting{authorize_url} · Done · Refused{words}, POLLED here
///   · `AddAccountConfigured` (auth_method oauth2, empty password) saves the account once the state is Done.
/// On the iPhone (A208) the same block starts `StartOAuthSignInInApp` instead: the authorize URL returns to the app's own address
/// `whoosh://oauth/callback`, the page opens in the iPhone's own sign-in sheet (PhoneSignInSheet), and the URL it comes back with goes to
/// `FinishOAuthSignIn { account_draft_id, callback_url }`, which runs the same exchange and storage. The Mac keeps the loopback.
/// The draft id is the address, trimmed and lower-cased (`oauthAccountDraftId`). A personal @gmail.com or @googlemail.com address takes an
/// app password only, so it never shows this field.
enum OAuthKind: String, CaseIterable, Sendable {
    case microsoft, google
    var provider: OAuthProvider { self == .microsoft ? .microsoft : .google }
}

enum OAuthPhase: Equatable {
    case idle, waiting, done, refused(String)
    var name: String {
        switch self { case .idle: return "idle"; case .waiting: return "waiting"; case .done: return "done"; case .refused: return "refused" }
    }
    var words: String {
        switch self {
        case .idle: return ""
        case .waiting: return AddAccountWords.waitingBrowser
        case .done: return AddAccountWords.signedIn
        case .refused(let w): return EngineRefusal.parse(w).map { EngineRefusal.sentence($0.code) } ?? w
        }
    }
}

struct OAuthCall: Sendable { let error: String?; let state: OAuthSignInState; var code: String? = nil }

extension AddAccountModel {
    /// The provider whose own sign-in the sheet offers: Microsoft 365, or Google Workspace (not a personal Gmail address).
    var oauthKind: OAuthKind? {
        if AddAccountModel.isPersonalGoogle(domain) { return nil }
        switch AddAccountProviderPick.shared.picked.map({ $0 == .microsoft ? ProviderKind.microsoft : .unknown }) ?? headKind { case .microsoft?: return .microsoft; case .google?: return .google; default: return nil }
    }
    nonisolated static func isPersonalGoogle(_ d: String) -> Bool { d == "gmail.com" || d == "googlemail.com" }

    var oauthDraftId: String? { try? oauthAccountDraftId(address: address) }
    var oauthPhase: OAuthPhase {
        switch oauthState {
        case .waiting: return .waiting
        case .done: return .done
        case .refused(let w): return .refused(w)
        default: return .idle
        }
    }
    /// The app ID is set for this address (the core holds it; it is never read back).
    func oauthSaved(_ k: OAuthKind) -> Bool { oauthState != .needsClientId && !changingAppId }
    var canSignIn: Bool { stage == .summary && oauthKind != nil && oauthPhase != .waiting && oauthPhase != .done }

    /// SPEC A88: a Microsoft 365 address with no own ID saved signs in with Whoosh's default registration (when it ships
    /// one) unless the person opened "Use your organisation’s own ID". nil default = the field shows, as before A88.
    var defaultClientId: String? {
        guard oauthKind == .microsoft, !oauthSaved(.microsoft), !ownIdOpen else { return nil }
        return DefaultSignInClients.microsoftInUse
    }
    var usesDefaultClient: Bool { defaultClientId != nil }

    /// "Use your organisation’s own ID": the app-ID field comes back over the default.
    @discardableResult
    func openOwnId() -> Bool {
        guard usesDefaultClient else { return false }
        ownIdOpen = true; return true
    }

    /// Reads the sign-in's state for this address from the core.
    func refreshOAuth() {
        guard let id = oauthDraftId else { oauthState = .needsClientId; return }
        oauthState = Self.shown(AppModel.shared.core.oauthSignInState(accountDraftId: id))
    }

    /// The engine's state as the screen shows it. A state read carries the engine's English words with no code (only a consent refusal is
    /// tagged); on the iPhone (A208) such a refusal is tagged `oauth.refused`, so the block's line shows the catalogue's sentence in the
    /// phone's language (the owner). The Mac reads the state as before.
    nonisolated static func shown(_ s: OAuthSignInState) -> OAuthSignInState {
        #if os(iOS)
        // the sheet closed by the person (FinishOAuthSignIn with an empty answer, core/crates/oauth/src/flow.rs `finish_in_app`): the Mac's
        // sentence for a cancelled sign-in, never the provider's refusal
        if case .refused(let w) = s, w.hasPrefix(Self.sheetClosedWords) { return .refused(words: Words.text(SignInWords.cancelled)) }
        if case .refused(let w) = s, EngineRefusal.parse(w) == nil { return .refused(words: EngineRefusal.tag("oauth.refused", w)) }
        #endif
        return s
    }

    /// The engine's words for a sheet the person closed (core/crates/oauth/src/flow.rs `finish_in_app`, and the test engine's own,
    /// Sources/CoreBridge/FixtureOAuth.swift `finishInApp`): matched by their start.
    nonisolated static let sheetClosedWords = "the sign-in sheet was closed before the sign-in finished"

    /// Change: the field comes back so a new ID can be pasted (SetOAuthClient replaces the stored one).
    @discardableResult
    func changeAppId() -> Bool {
        guard let k = oauthKind, oauthSaved(k) else { return false }
        changingAppId = true; oauthIdStore = ""; return true
    }

    /// Sign in: set the pasted ID when there is one to set, start the flow, then watch its state.
    @discardableResult
    func signInTapped() -> Bool {
        guard canSignIn, let kind = oauthKind, let draftId = oauthDraftId else { return false }
        commitFocused()
        let id = defaultClientId ?? oauthIdStore.trimmingCharacters(in: .whitespaces)
        let setting = !oauthSaved(kind) || !id.isEmpty
        if !id.isEmpty { signInClientId = id }
        if setting && id.isEmpty { errorText = AddAccountWords.needAppId; errorLink = ""; errorHost = ""; errorHeader = ""; return false }
        errorText = ""; errorLink = ""; errorHost = ""; errorHeader = ""; errorCause = nil; errorEngineCode = nil; errorDetails = ""; detailsOpen = false
        generation += 1; let mine = generation
        let core = AppModel.shared.core, provider = kind.provider
        run(hold: false, { Self.startOAuth(core, draftId, provider, setting ? id : nil) }) { [weak self] call in self?.oauthStarted(call, generation: mine) }
        return true
    }

    nonisolated static func startOAuth(_ core: WhooshCore, _ draftId: String, _ provider: OAuthProvider, _ clientId: String?) -> OAuthCall {
        do {
            if let clientId { _ = try core.run(command: .setOAuthClient(accountDraftId: draftId, provider: provider, clientId: clientId)) }
            #if os(iOS)
            _ = try core.run(command: .startOAuthSignInInApp(accountDraftId: draftId))
            #else
            _ = try core.run(command: .startOAuthSignIn(accountDraftId: draftId))
            #endif
        } catch CoreError.Action(let f) { return OAuthCall(error: f.reasonWords, state: core.oauthSignInState(accountDraftId: draftId), code: EngineRefusal.owns(f.code) ? f.code : nil) }
        catch CoreError.Invalid(_, let w) { return OAuthCall(error: w, state: core.oauthSignInState(accountDraftId: draftId)) }
        catch { return OAuthCall(error: "\(error)", state: core.oauthSignInState(accountDraftId: draftId)) }
        return OAuthCall(error: nil, state: core.oauthSignInState(accountDraftId: draftId))
    }

    func oauthStarted(_ call: OAuthCall, generation g: Int) {
        guard g == generation else { return }
        oauthState = Self.shown(call.state)
        if let e = call.error {
            if let code = call.code { showEngine(code: code, words: e); return }
            errorText = e; errorLink = ""; errorHost = ""; errorHeader = ""; return
        }
        showEngineIfRefused(call.state)
        changingAppId = false; oauthIdStore = ""
        if case .waiting(let url) = call.state { openAuthorize(url); watchOAuth(generation: g) }
    }

    /// The browser page of the provider's own sign-in (never a web view). Under the fixture core it is recorded, not opened. On the
    /// iPhone it opens in the iPhone's own sign-in sheet, once per authorize URL (a single-tenant fallback reads Waiting on a new one).
    func openAuthorize(_ url: String) {
        #if os(iOS)
        guard !openedLinks.contains(url) else { return }
        let g = generation
        openedLinks.append(url)
        PhoneSignInSheet.shared.present(url) { [weak self] answer in self?.sheetAnswered(answer, generation: g) }
        #else
        openedLinks.append(url)
        #endif
        #if os(macOS)
        // the Rust core opens the browser itself (StartOAuthSignIn: "opens the provider's sign-in in the browser"); opening here too showed the page twice
        if AppModel.shared.host.fixture == nil, AppModel.shared.host.kind != .rust, let u = URL(string: url), u.scheme == "https" { NSWorkspace.shared.open(u) }
        #endif
    }

    /// Polls the state while the browser holds the person: there is no event, the read is the contract.
    func watchOAuth(generation g: Int) {
        pollTask?.cancel()
        guard let id = oauthDraftId else { return }
        let core = AppModel.shared.core
        pollTask = Task { @MainActor [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 500_000_000)
                // a cancelled watch ends here: `try?` swallows the sleep's cancellation, and a read after it wrote the engine's state over
                // the words its canceller had just set (round 19: a closed sheet read "The provider refused the sign-in.")
                if Task.isCancelled { return }
                let s = await Task.detached { core.oauthSignInState(accountDraftId: id) }.value
                if Task.isCancelled { return }
                guard let self, g == self.generation else { return }
                self.oauthState = Self.shown(s)
                switch s {
                case .done: self.oauthDone(generation: g); return
                #if os(iOS)
                case .waiting(let url): self.openAuthorize(url); continue   // a new URL only (a fallback); the same one is never opened twice
                #else
                case .waiting: continue
                #endif
                case .refused: self.showEngineIfRefused(self.oauthState); return   // the shown state: on the iPhone a tagged refusal (Self.shown)
                default: return
                }
            }
        }
    }

    /// Done: the account is saved by AddAccountConfigured on that sign-in (oauth2, no password).
    func oauthDone(generation g: Int) {
        guard g == generation else { return }
        let addr = address.trimmingCharacters(in: .whitespaces).lowercased()
        guard case .success(var config) = draft.config(address: addr) else { oauthState = .refused(words: AddAccountWords.incomingMissing); return }
        config.authMethod = .oauth2
        let saved = config   // a constant copy for the background closure (Swift 6: a captured var is refused there)
        let core = AppModel.shared.core, fixture = AppModel.shared.host.fixture != nil
        let kind = oauthKind ?? .microsoft
        run(hold: false, { Self.saveOAuthAccount(core, addr, saved, kind, fixture) }) { [weak self] r in
            guard let self, g == self.generation else { return }
            if let id = r.id { self.recordAdded(id: id, address: addr, imapHost: saved.imapHost); OAuthLanding.added?() }
            else { self.oauthState = Self.shown(.refused(words: EngineRefusal.tag(r.code, r.words))); self.showEngineIfRefused(self.oauthState) }
        }
    }

    /// The iPhone's sheet came back: its URL goes to the engine (`FinishOAuthSignIn`), which checks it against the started sign-in and
    /// exchanges the code; the watch (`watchOAuth`) then reads Done and adds the account. A person closing the sheet, or a sheet that
    /// failed, ends the sign-in in the engine too (an empty answer) and shows the words here; Sign in stays usable.
    func sheetAnswered(_ answer: PhoneSignInSheet.Answer, generation g: Int) {
        guard g == generation, let id = oauthDraftId else { return }
        let core = AppModel.shared.core
        var url = "", ended: String?
        switch answer {
        case .callback(let u): url = u
        case .cancelled: ended = Words.text(SignInWords.cancelled)
        case .failed(let w): ended = w
        }
        let sent = url, closed = ended   // constants for the closures (Swift 6: a captured var is refused there)
        run(hold: false, { Self.finishOAuth(core, id, sent) }) { [weak self] call in
            guard let self, g == self.generation else { return }
            if let closed { self.pollTask?.cancel(); self.oauthState = .refused(words: closed); return }
            self.oauthState = Self.shown(call.state)
            if let e = call.error {
                if let code = call.code { self.showEngine(code: code, words: e); return }
                self.errorText = e; self.errorLink = ""; self.errorHost = ""; self.errorHeader = ""
            }
        }
    }

    nonisolated static func finishOAuth(_ core: WhooshCore, _ draftId: String, _ callbackURL: String) -> OAuthCall {
        do { _ = try core.run(command: .finishOAuthSignIn(accountDraftId: draftId, callbackUrl: callbackURL)) }
        catch CoreError.Action(let f) { return OAuthCall(error: f.reasonWords, state: core.oauthSignInState(accountDraftId: draftId), code: EngineRefusal.owns(f.code) ? f.code : nil) }
        catch CoreError.Invalid(_, let w) { return OAuthCall(error: w, state: core.oauthSignInState(accountDraftId: draftId)) }
        catch { return OAuthCall(error: "\(error)", state: core.oauthSignInState(accountDraftId: draftId)) }
        return OAuthCall(error: nil, state: core.oauthSignInState(accountDraftId: draftId))
    }

    /// The phone's card waits for the provider's page, not for a password: a Microsoft or Google address with no password typed.
    var waitsForSignIn: Bool { oauthKind != nil && stored(.password).isEmpty }

    /// SEAM(fixture): the fixture core's AddAccountConfigured still checks a password (and answers a tenant by IMAP host alone), so under it the
    /// account is added with the older `addAccount`; the real core takes AddAccountConfigured with an empty password.
    nonisolated static func saveOAuthAccount(_ core: WhooshCore, _ address: String, _ config: AccountConfig, _ kind: OAuthKind, _ fixture: Bool) -> (id: String?, words: String, code: String?) {
        do {
            let command: Command = fixture ? .addAccount(address: address, provider: kind == .microsoft ? .microsoft : .google)
                : .addAccountConfigured(address: address, displayName: nil, config: config, password: SecretText(value: ""))
            let out = try core.run(command: command)
            return (out.createdId, out.createdId == nil ? "The core did not say which account it made." : "", nil)
        } catch CoreError.Action(let f) { return (nil, f.reasonWords, EngineRefusal.owns(f.code) ? f.code : nil) }
        catch CoreError.Invalid(_, let w) { return (nil, w, nil) }
        catch { return (nil, "\(error)", nil) }
    }

    /// The guide: the bundled copy opens in the person's own viewer; under the fixture core the open is recorded, not performed.
    @discardableResult
    func openGuide() -> Bool {
        let name = AddAccountWords.guideFile
        openedLinks.append("guide:" + name)   // par-addaccount reads the link; the in-app guide (A90) replaces the markdown file
        EntraGuideModel.shared.open { [weak self] id in self?.guideSaved(id) }
        return true
    }

    /// The guide's "Save and sign in": the pasted ID goes in the app-ID field, and Sign in runs.
    func guideSaved(_ id: String) {
        setFocus(nil); set(.appId, id)
        _ = signInTapped()
    }
}

/// The phone's landing after a sign-in added the account (A208): the add runner of the quick start (WelcomeAddRunner) sets it, so the
/// card moves on exactly as after a password add. Nil on the Mac.
@MainActor
enum OAuthLanding {
    static var added: (() -> Void)?
}
