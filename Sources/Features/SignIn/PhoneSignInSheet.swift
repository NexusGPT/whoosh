import Foundation
#if os(iOS) && canImport(AuthenticationServices)
import AuthenticationServices
import UIKit
#endif

/// A208: the iPhone's own sign-in sheet for the engine's authorize URL (`StartOAuthSignInInApp`, state Waiting). The provider's page
/// opens in ASWebAuthenticationSession over the app's real window, with the callback scheme `whoosh`; the URL it comes back with goes
/// to the engine's `FinishOAuthSignIn` (AddAccountOAuth.swift). The Mac never uses this: its core opens the browser and waits on the loopback.
/// A test copy (the fixture core, or the hidden rig's socket) opens no sheet and calls no provider: the URL is held, and the test doors
/// (`<screen>.test-sheet-*`, SignInFeature.swift) hand an answer to it as the system sheet would.
@MainActor
final class PhoneSignInSheet {
    static let shared = PhoneSignInSheet()

    /// What the sheet came back with. The callback URL carries a code: it goes to the engine only, never to a row, a log or the screen.
    enum Answer: Sendable {
        case callback(String)
        case cancelled
        case failed(String)
    }

    /// The authorize URL the last sheet was opened on (a test copy holds it instead of opening it).
    private(set) var heldURL = ""
    private var waiting: ((Answer) -> Void)?
    #if os(iOS) && canImport(AuthenticationServices)
    private var session: ASWebAuthenticationSession?
    private let anchor = PhoneSignInAnchor()
    #endif

    private init() {}

    /// The test copies: the fixture core, or the hidden rig (the same reading as the quick start's WelcomeTestCopy).
    static var testCopy: Bool {
        #if os(macOS) || DEBUG   // a Release iPhone build reads no test name (the lead's device check, round 16i)
        let env = ProcessInfo.processInfo.environment
        return CoreHost.shared.kind == .fixture || env["WHOOSH_SOCKET_DIR"] != nil || env["WHOOSH_RIG_HIDDEN"] == "1"
        #else
        return false   // a Release iPhone build never opens the test engine (CoreHost.swift) and is never a test copy
        #endif
    }

    /// True while a sheet (or, in a test copy, a held URL) waits for its answer.
    var isWaiting: Bool { waiting != nil }

    func present(_ url: String, answer: @escaping (Answer) -> Void) {
        waiting = answer
        heldURL = url
        if Self.testCopy { return }
        #if os(iOS) && canImport(AuthenticationServices)
        guard let u = URL(string: url), u.scheme == "https" else {
            answered(.failed(Words.text("The sign-in sheet could not open.")))
            return
        }
        let s = ASWebAuthenticationSession(url: u, callback: .customScheme(Self.scheme)) { back, error in
            let a: Answer
            if let back { a = .callback(back.absoluteString) }
            else if let e = error as? ASWebAuthenticationSessionError, e.code == .canceledLogin { a = .cancelled }
            else { a = .failed(Words.text("The sign-in sheet closed without an answer.")) }
            Task { @MainActor in PhoneSignInSheet.shared.answered(a) }
        }
        s.presentationContextProvider = anchor
        s.prefersEphemeralWebBrowserSession = false
        session = s
        if !s.start() { answered(.failed(Words.text("The sign-in sheet could not open."))) }
        #else
        answered(.failed(Words.text("The sign-in sheet could not open.")))
        #endif
    }

    /// The test door: an answer handed to the held URL as the system sheet would hand it. A real phone refuses it.
    @discardableResult
    func testAnswer(_ a: Answer) -> Bool {
        guard Self.testCopy, waiting != nil else { return false }
        answered(a)
        return true
    }

    /// The callback URL a test door builds from the held authorize URL: `whoosh://oauth/callback` with the given fields, the
    /// held sign-in's own state unless `state` is given. Test copies only; the code is the fixture's word, never a provider's.
    func testCallback(_ fields: [(String, String)], state: String? = nil) -> String {
        var c = URLComponents()
        c.scheme = Self.scheme
        c.host = "oauth"
        c.path = "/callback"
        c.queryItems = fields.map { URLQueryItem(name: $0.0, value: $0.1) } + [URLQueryItem(name: "state", value: state ?? Self.field(heldURL, "state"))]
        return c.url?.absoluteString ?? ""
    }

    /// The scheme of the app's return address (OAuthEndpoints.redirectURI is `whoosh://oauth/callback`; the core's OAUTH_APP_REDIRECT_URI).
    /// Nonisolated: a constant, read from any context.
    nonisolated static let scheme = "whoosh"

    /// One query value of a URL, decoded; "" when absent. Nonisolated: pure (no state of the sheet), so a row or a closure off the main
    /// actor may call it (integration 13: the rows' local function called it from a nonisolated context).
    nonisolated static func field(_ url: String, _ name: String) -> String {
        URLComponents(string: url)?.queryItems?.first { $0.name == name }?.value ?? ""
    }

    private func answered(_ a: Answer) {
        let w = waiting
        waiting = nil
        #if os(iOS) && canImport(AuthenticationServices)
        session = nil
        #endif
        w?(a)
    }
}

#if os(iOS) && canImport(AuthenticationServices)
/// The sheet's anchor: the app's real key window (an empty anchor shows no sheet on the phone).
final class PhoneSignInAnchor: NSObject, ASWebAuthenticationPresentationContextProviding {
    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        MainActor.assumeIsolated {
            let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            let scene = scenes.first { $0.activationState == .foregroundActive } ?? scenes.first
            if let w = scene?.windows.first(where: { $0.isKeyWindow }) ?? scene?.windows.first { return w }
            if let scene { return UIWindow(windowScene: scene) }
            return ASPresentationAnchor()
        }
    }
}
#endif
