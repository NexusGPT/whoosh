/// The signin lane: OAuth sign-in for Microsoft, Fastmail, Google (closed behind gmail_api_verified) and ChatGPT.
/// The engine is in Engine/ (pure Foundation, proven alone in _captures/signin/proof); this file registers the
/// controls the Welcome screen presses. Tokens go to the vault seam only, never to the database.
/// A208: it also registers the acts of the sign-in block the iPhone's screen 6 draws (AddAccountOAuthView with a phone prefix), the
/// test doors that answer the iPhone's sign-in sheet in a test copy, and the block's row (PhoneSignInActs below).
public enum SignInFeature: FeatureModule {
    public static let id = "signin"

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var out: [String: (AppModel) -> Bool] = [
            "mac-welcome-accounts.sign-in-microsoft": { m in SignInController.shared.beginMailSignIn(.microsoft, model: m) },
            "mac-welcome-accounts.sign-in": { m in
                let c = SignInController.shared
                switch SignInController.provider(forAddress: c.address) {
                case .fastmail: return c.beginMailSignIn(.fastmail, model: m)
                case .microsoft: return c.beginMailSignIn(.microsoft, model: m)
                case .google: return c.beginMailSignIn(.google, model: m)
                default: return false
                }
            },
        ]
        for (ax, act) in PhoneSignInActs.clicks() { out[ax] = act }
        return out
    }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] { PhoneSignInActs.rows() }
}

/// A208: screen 6's sign-in block on the iPhone. Every control the block draws is an act here, live only while its screen is on top and
/// the block is drawn (a Microsoft or Google address, found); the drawn button runs the same model call. The test doors answer the held
/// sheet of a test copy as the system sheet would (a real phone refuses them): approve (the right state), wrong-state, refuse (the
/// provider's error) and cancel.
@MainActor
enum PhoneSignInActs {
    static let welcome = "iphone-welcome"
    static let addScreen = "iphone-add-account"

    static var model: AddAccountModel { AddAccountModel.shared }

    /// The card of `prefix` is on top: the quick start on screen 6, or the add-account screen.
    static func up(_ prefix: String, _ m: AppModel) -> Bool {
        prefix == welcome ? (WelcomePhoneFeature.hasFocus(m) && WelcomePhoneFlow.shared.step == .account) : m.surface == addScreen
    }

    /// The block is drawn (AddAccountOAuthView's own condition).
    static var drawn: Bool { model.oauthKind != nil && model.stage == .summary }

    static func clicks() -> [String: (AppModel) -> Bool] {
        var out: [String: (AppModel) -> Bool] = [:]
        for p in [welcome, addScreen] {
            func on(_ act: @escaping @MainActor () -> Bool) -> (AppModel) -> Bool { { m in up(p, m) && drawn && act() } }
            out["\(p).add.oauth.sign-in"] = { m in up(p, m) && (drawn ? model.signInTapped() : WelcomeProviderPick.entrySignIn(p, m)) }   // PP1: at entry, a Microsoft address: Continue, then the sign-in
            out["\(p).add.oauth.own-id"] = on { model.openOwnId() }
            out["\(p).add.oauth.change"] = on { model.changeAppId() }
            out["\(p).add.oauth.field"] = on {
                guard !model.usesDefaultClient, let k = model.oauthKind, !model.oauthSaved(k) else { return false }
                model.setFocus(.appId); return true
            }
            let sheet = PhoneSignInSheet.shared
            out["\(p).test-sheet-approve"] = on { sheet.testAnswer(.callback(sheet.testCallback([("code", "fixture-code")]))) }
            out["\(p).test-sheet-wrong-state"] = on { sheet.testAnswer(.callback(sheet.testCallback([("code", "fixture-code")], state: "test-wrong-state"))) }
            out["\(p).test-sheet-refuse"] = on {
                sheet.testAnswer(.callback(sheet.testCallback([("error", "access_denied"), ("error_description", "The person declined the sign-in.")])))
            }
            out["\(p).test-sheet-cancel"] = on { sheet.testAnswer(.cancelled) }
        }
        return out
    }

    /// `rows <prefix>.add.oauth`: what the block shows and what the held sign-in asks the provider for. Never a client ID, a state, a
    /// challenge, a code or a token: their presence only ("present" or "absent"), and the return address, which is public.
    static func rows() -> [String: (AppModel) throws -> [ControlRow]] {
        var out: [String: (AppModel) throws -> [ControlRow]] = [:]
        for p in [welcome, addScreen] {
            out["\(p).add.oauth"] = { m in
                guard up(p, m) else { return [] }
                let url = PhoneSignInSheet.shared.heldURL
                let has = Dictionary(uniqueKeysWithValues: ["state", "code_challenge", "client_id"].map { k in
                    (k, PhoneSignInSheet.field(url, k).isEmpty ? "absent" : "present")
                })
                return [[
                    "ax": "\(p).add.oauth", "shown": drawn, "phase": model.oauthPhase.name, "words": drawn ? model.oauthPhase.words : "",
                    "sign_in_enabled": model.canSignIn, "sheet": PhoneSignInSheet.shared.isWaiting ? "waiting" : "none",
                    "redirect_uri": PhoneSignInSheet.field(url, "redirect_uri"), "code_challenge_method": PhoneSignInSheet.field(url, "code_challenge_method"),
                    "state": has["state"] ?? "absent", "code_challenge": has["code_challenge"] ?? "absent", "client_id": has["client_id"] ?? "absent",
                    "refusal": model.errorText, "accounts": m.core.accounts().count,
                ]]
            }
        }
        return out
    }
}
