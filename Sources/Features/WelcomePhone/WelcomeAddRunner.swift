import Foundation
import Observation

/// The phone's ONE add path, used by screen 6 of the quick start and by the add-account screen the other parts open (`iphone-add-account`):
/// the Mac's model (AddAccountModel) and the engine's own commands (detectProvider, then validateAccount over IMAP and SMTP, then
/// addAccountConfigured, which stores the password in the engine's keychain). The phone's card has one Continue: when detection finds
/// the servers and a password is typed, the check and the add start at once. It never writes the Mac's screen word `mac-add-account`.
@MainActor @Observable
final class WelcomeAddRunner {
    static let shared = WelcomeAddRunner()
    /// how many accounts the card held when it opened: more means one was added
    private(set) var addedAtOpen = 0
    /// A sentence the card shows when the engine has not answered yet (after a quarter of the watch) or never answered (its end): the person
    /// never stays on screen 6 with no words after Continue (lead, round 5). Empty while there is nothing to say.
    private(set) var waitLine = ""
    /// a field of the card holds the keyboard: screen 6 steps its foot line aside so the card's Continue is never cut by it (round 20)
    var editing = false
    /// The test door `iphone-welcome.test-keyboard-down` counts up here; the card resigns its field's focus on each count (a test copy only).
    var keyboardDown = 0
    @ObservationIgnored private var watch: Task<Void, Never>?
    @ObservationIgnored private var onLanded: (() -> Void)?

    /// A sign-in on the provider's page added the account (AddAccountOAuth.swift, A208): the card moves on as after a password add.
    private init() { OAuthLanding.added = { [weak self] in self?.step() } }

    var model: AddAccountModel { AddAccountModel.shared }
    var added: Int { model.added.count - addedAtOpen }

    /// A card opens: an added account empties the fields and joins the card's list (AddAccountModel.recordAdded, inline style).
    func open(fresh: Bool) {
        stop()
        if fresh { model.startOver(); WelcomeProviderPick.shared.reset() }
        model.style = .inline
        addedAtOpen = model.added.count
    }

    func stop() { watch?.cancel(); watch = nil; onLanded = nil; waitLine = "" }

    /// `fixture reset`: the card's typed address and password, a refusal and its Details, an open Manual setup, a wait line and the watch go
    /// (AddAccountModel.startOver: the card only; an account the engine holds stays). The list of accounts added stays counted from here.
    func fixtureReset() {
        stop()
        editing = false
        model.startOver(); WelcomeProviderPick.shared.reset()
        addedAtOpen = model.added.count
    }

    /// Continue: find the servers, or, once found (or typed in Manual setup), check and add. `landed` runs once, when the account exists.
    @discardableResult
    func submit(landed: @escaping () -> Void) -> Bool {
        model.commitFocused()
        let ran: Bool
        switch model.stage {
        case .entry: ran = model.continueTapped()
        case .summary: ran = model.addTapped()
        default: ran = false
        }
        waitLine = ""
        guard ran else { return false }   // the model said why in words (its notice: an address that is not one)
        onLanded = landed
        step()
        if onLanded != nil { start() }
        return true
    }

    /// One look at the engine's answer: add once the servers are found, hand over once the account exists. With no password typed the add is
    /// still asked: the model then says "type the password" in words (AddAccountWords.needPassword), never a silent screen.
    private func step() {
        let a = model
        WelcomeProviderPick.shared.signInIfAsked(a)   // PP1: a "Sign in with Microsoft" pressed before the servers were found runs once they are
        // a Microsoft or Google address with no password typed signs in on the provider's page (the block under the found line): no password add
        if a.stage == .summary, a.mode == .detected, !a.hasProblem, !a.manualOpen, !a.waitsForSignIn { _ = a.addTapped() }
        guard added > 0, let done = onLanded else { return }
        onLanded = nil
        watch?.cancel(); watch = nil
        done()
    }

    /// The real engine answers off the main thread: one bounded watch (WelcomeMetrics.addWatchTicks) takes each answer as it lands.
    /// It ends at a refusal or an open Manual setup, which wait for the person. The fixture core answers inline: `submit` is done first.
    private func start() {
        watch?.cancel()
        watch = Task { [weak self] in
            for tick in 0..<WelcomeMetrics.addWatchTicks {
                try? await Task.sleep(for: .milliseconds(WelcomeMetrics.addWatchMs))
                guard !Task.isCancelled, let self, self.onLanded != nil else { return }
                self.step()
                let a = self.model
                // the sign-in block waits for the person on the provider's page: no wait sentence, the landing stays armed (OAuthLanding)
                if a.stage == .summary, a.waitsForSignIn, !a.hasProblem { self.waitLine = ""; return }
                if a.stage == .entry || (a.stage == .summary && (a.hasProblem || a.manualOpen || a.mode == .manual)) {
                    // detection found only part of the servers and opened Manual setup with no sentence: say what to do, in the Mac's words
                    let silent = a.stage == .summary && !a.hasProblem && a.notice.isEmpty
                    self.waitLine = silent ? AddAccountWords.typedSettingsNote : ""
                    return
                }
                if tick == WelcomeMetrics.addWatchTicks / 4 { self.waitLine = Words.text("Still waiting for the mail server. Nothing is saved yet.") }
            }
            guard let self, !Task.isCancelled, self.onLanded != nil else { return }
            // the watch's end with the engine still busy: say so, and stop a check in flight so nothing is saved behind the person's back
            if self.model.stage == .validating { _ = self.model.stopChecking() }
            self.waitLine = Words.text("The mail server did not answer. Nothing was saved. Try again.")
            self.onLanded = nil
        }
    }

    /// The socket's row for a card: what it shows, never the password (its length only).
    func row(ax: String) -> ControlRow {
        let a = model
        return (["ax": ax, "stage": a.stage.rawValue, "mode": a.mode.rawValue, "manual_open": a.manualOpen,
                "address": a.text(.address), "password_length": a.text(.password).count, "focus": a.focus?.id ?? "", "editing": editing,
                "notice": a.notice, "error_text": a.errorText, "has_details": !a.errorDetails.isEmpty, "details_open": a.detailsOpen,
                "added": added, "engine_accounts": AppModel.shared.core.accounts().count,
                // round 5: what a failure text needs to name the cause (the engine's own words, the check's lines, the runner's state);
                // a check prints them only after removing any typed password
                "error_header": a.errorHeader, "engine_words": a.errorDetails, "lines": a.lines.map { "\($0.text): \($0.state.rawValue)" },
                "detection": a.result.map { "\($0.outcome)" } ?? "", "watching": watch != nil && onLanded != nil, "wait_line": waitLine,
                "keychain_line": WelcomePhoneWords.keychain, "secure_field": true,
                // round 4: ruling M1's one-key form (its state, its sentence and its main key's word) and ruling M2's fold (the scroll's visible
                // end in the window, each part's box top to bottom, the part pushed under the end)
                "microsoft_one_key": WelcomeAddCard.microsoftOneKey(a), "ms_line": AddAccountWords.microsoftSignInPage,
                "main_key": Words.text(WelcomeAddCard.microsoftOneKey(a) || WelcomeProviderPick.shared.microsoftAtEntry(a) ? "Sign in with Microsoft" : "Continue"),
                "fold_end": Double(WelcomeAddFold.shared.visibleEnd), "fold_parts": WelcomeAddFold.shared.served] as ControlRow).merging(WelcomeProviderPick.shared.facts(a)) { old, _ in old }   // PP1: the provider's facts
    }
}
