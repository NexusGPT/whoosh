import SwiftUI

/// Unit PP1 (the owner, 24 Nov 00:52; the lead's drawing addaccount-provider-r1, P1; his rulings of 29 Nov). The phone's own state of the
/// provider at add account, for both doors of the one card (the quick start's step 6 and the add-account screen). The pick itself is the shared
/// store (AddAccount/AddAccountProviderPick.swift), WRITTEN only here; this file holds the sheet, the kind the card draws from and their acts.
@MainActor @Observable
final class WelcomeProviderPick {
    static let shared = WelcomeProviderPick()
    /// The sheet "Mail provider" is up.
    var sheetOpen = false
    /// "Sign in with Microsoft" was pressed before the servers were found: the sign-in runs once they are (`signInIfAsked`).
    @ObservationIgnored var signInAsked = false

    /// The sheet's rows in the drawing's order (build.mjs:35), each with the kind it sets; `.unknown` is "Another provider": today's card.
    static let rows: [(ProviderKind, String)] = [(.microsoft, "Microsoft 365 or Outlook"), (.google, "Google"), (.icloud, "iCloud"), (.yahoo, "Yahoo"), (.fastmail, "Fastmail"), (.unknown, "Another provider")]

    /// The kind the card draws from: the hand's pick; else, before the servers are found, the address's own table (AddAccountMarks.swift
    /// `of(address:)`: no wait, no network); else the detection's (`headKind`).
    func kind(_ m: AddAccountModel) -> ProviderKind? {
        if let p = AddAccountProviderPick.shared.picked { return p }
        return m.stage == .entry || m.stage == .detecting ? ProviderKind.of(address: m.address) : m.headKind
    }

    /// Who named it (served `provider_by`): the hand, the address, or the detection.
    func origin(_ m: AddAccountModel) -> String {
        AddAccountProviderPick.shared.picked != nil ? "hand" : (m.stage == .entry || m.stage == .detecting ? "address" : "detection")
    }

    /// The found line's words: "Microsoft account" for a Microsoft address typed or picked; a Microsoft 365 the detection found on another domain
    /// says so (P1b); any other named provider its own name; "Another provider" when picked by hand (so its Change stays); nothing for a domain no
    /// table names.
    func lineWords(_ m: AddAccountModel) -> String? {
        guard let k = kind(m) else { return nil }
        if k == .unknown { return AddAccountProviderPick.shared.picked == .unknown ? Words.text("Another provider") : nil }
        if k == .microsoft { return origin(m) == "detection" && ProviderKind.of(address: m.address) != .microsoft ? Words.text("Microsoft 365, found for this domain") : Words.text("Microsoft account") }
        return Words.text(k.name)
    }

    /// P1a: a Microsoft kind before the servers are found, Whoosh's own registration shipped: the one-key form, no password asked.
    func microsoftAtEntry(_ m: AddAccountModel) -> Bool {
        kind(m) == .microsoft && (m.stage == .entry || m.stage == .detecting) && DefaultSignInClients.microsoftInUse != nil
    }

    /// Google named and no sign-in block (a personal address, or Google picked by hand): the field asks for an app password (the drawing's P3c).
    func googleField(_ m: AddAccountModel) -> Bool { kind(m) == .google && m.oauthKind == nil }

    /// "Sign in with Microsoft": the servers found, the sign-in now; else Continue first, and the sign-in once they are found (one press).
    func signIn(_ m: AddAccountModel, submit: () -> Void) {
        if m.stage == .summary { _ = m.signInTapped(); return }
        signInAsked = true; submit()
    }

    /// After each look at the engine's answer (WelcomeAddRunner.step): a sign-in asked before the servers were found runs once, on the one-key form.
    func signInIfAsked(_ m: AddAccountModel) {
        guard signInAsked, m.stage != .detecting else { return }
        signInAsked = false
        if WelcomeAddCard.microsoftOneKey(m) { _ = m.signInTapped() }
    }

    func open() { sheetOpen = true }
    /// A row: its kind becomes the pick ("Another provider": `.unknown`, today's card) and the sheet closes, in the same pass.
    func pick(_ k: ProviderKind) { AddAccountProviderPick.shared.picked = k; sheetOpen = false }
    /// "Type my address instead": the pick goes, the address names the provider again.
    func byAddress() { AddAccountProviderPick.shared.picked = nil; sheetOpen = false }
    /// The sheet's own close: the pick stays as it was.
    func close() { sheetOpen = false }
    /// Every start over of the card and the test copy's reset: no pick, no sheet, no sign-in waiting.
    func reset() { AddAccountProviderPick.shared.picked = nil; sheetOpen = false; signInAsked = false }

    /// The socket's "Sign in with Microsoft" before the servers are found (PhoneSignInActs): the card's own submit for its door, then the sign-in.
    static func entrySignIn(_ p: String, _ m: AppModel) -> Bool {
        #if os(iOS)
        let a = AddAccountModel.shared
        guard shared.microsoftAtEntry(a), a.stage == .entry else { return false }
        shared.signIn(a) { if p == PhoneSignInActs.welcome { _ = WelcomePhoneFlow.shared.submit(m) } else { _ = WelcomeAddScreenDoor.submit() } }
        return true
        #else
        return false   // the Mac: today's answer (the click refused while the block is not drawn)
        #endif
    }

    /// The row word of a kind (for the served tick).
    static func word(_ k: ProviderKind) -> String { rows.first { $0.0 == k }?.1 ?? "Another provider" }

    /// What the card's socket row adds (WelcomeAddRunner.row): the provider's word, who named it, the password field drawn, the sheet.
    func facts(_ m: AddAccountModel) -> ControlRow {
        let k = kind(m)
        return ["provider": k.map { $0 == .unknown ? "" : $0.rawValue } ?? "", "provider_by": k == nil ? "" : origin(m), "provider_line": lineWords(m) ?? "",
                "password_shown": !(WelcomeAddCard.microsoftOneKey(m) || microsoftAtEntry(m)), "google_field": googleField(m),
                "sheet_open": sheetOpen, "sheet_rows": Self.rows.map { Words.text($0.1) }, "sheet_tick": Words.text(Self.word(k ?? .unknown)),
                "sheet_by_address": sheetOpen && AddAccountProviderPick.shared.picked != nil, "picked": AddAccountProviderPick.shared.picked?.rawValue ?? "", "links_opened": m.openedLinks]
    }

    /// The acts of the provider's controls, for the card of `p` (the quick start on step 6, the add-account screen), live only while it is on top.
    static func clicks() -> [String: (AppModel) -> Bool] {
        var out: [String: (AppModel) -> Bool] = [:]
        for p in [PhoneSignInActs.welcome, PhoneSignInActs.addScreen] {
            func on(_ act: @escaping @MainActor () -> Bool) -> (AppModel) -> Bool { { m in PhoneSignInActs.up(p, m) && act() } }
            out["\(p).add.provider.change"] = on { WelcomeProviderPick.shared.open(); return true }
            out["\(p).add.provider.close"] = on { guard WelcomeProviderPick.shared.sheetOpen else { return false }; WelcomeProviderPick.shared.close(); return true }
            out["\(p).add.provider.by-address"] = on { guard WelcomeProviderPick.shared.sheetOpen, AddAccountProviderPick.shared.picked != nil else { return false }; WelcomeProviderPick.shared.byAddress(); return true }
            out["\(p).add.provider.google-link"] = on { let m = AddAccountModel.shared; guard WelcomeProviderPick.shared.googleField(m), let g = AddAccountProvider.of(host: "imap.gmail.com", address: "") else { return false }; return m.open(link: g.link) }
            for (k, _) in rows {
                out["\(p).add.provider.row.\(k.rawValue)"] = on { guard WelcomeProviderPick.shared.sheetOpen else { return false }; WelcomeProviderPick.shared.pick(k); return true }
            }
        }
        return out
    }
}
