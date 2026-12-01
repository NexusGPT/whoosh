import Foundation

/// Screen 6 "Add your mail" WORKS (owner, 19 Nov 2026 08:46): its
/// Continue runs the phone's one add path (WelcomeAddRunner), the engine's own, for the typed address and password. The password lives in
/// the model only while the card is open; no row, log or check output carries it, only its length.
extension WelcomePhoneFlow {
    var runner: WelcomeAddRunner { WelcomeAddRunner.shared }

    /// The controls on screen now: screen 6 adds Details while a refusal has the server's words behind it.
    var controls: [WelcomeControl] {
        var c = WelcomeControls.of(step)
        let a = runner.model
        if step == .account, a.hasProblem, !a.errorDetails.isEmpty { c.insert(WelcomeControls.details, at: 3) }
        if step == .search, !tryText.isEmpty, tryFocused { c.insert(WelcomeControls.tryClear, at: 1) }   // drawn only while the field types (lead r7)
        // while step 2's field holds the keyboard the card (Back, Skip, Continue) is not drawn: only the field's own keys are (round 20)
        if step == .search, tryFocused { c = c.filter { [WelcomeControls.tryField, WelcomeControls.tryClear].contains($0) } + [WelcomeControls.tryDone] }
        if step == .ai, WelcomeAINeeds.keyShown { c.insert(WelcomeControls.download, at: 0) }
        if step == .ai { c.insert(contentsOf: WelcomeAINeeds.waysOn, at: 0) }   // ruling A1: each "off" line's key, top first
        return c
    }

    func enterAccount() { runner.open(fresh: false) }
    func leaveAccount() { runner.stop() }

    /// Screen 6's Continue. With nothing typed and an account already in the engine (a test copy's sample accounts, or one added before)
    /// it goes on, as the Mac's Continue at step 6 does; else it runs the add, and an added account moves the quick start on.
    @discardableResult
    func submit(_ m: AppModel) -> Bool {
        guard step == .account else { return false }
        runner.model.commitFocused()
        let typed = !runner.model.stored(.address).trimmingCharacters(in: .whitespaces).isEmpty
        // Nothing typed, an account already in the engine: step 7, the Mac's step-6 Continue (round 6: never the end of the quick start).
        if !typed, runner.model.stage == .entry, m.core.accounts().count > 0 { go(.ai); return true }
        return runner.submit { [weak self] in self?.landed(m) }
    }

    /// An account exists: screen 7.
    func landed(_ m: AppModel) {
        guard step == .account else { return }
        go(.ai)
    }
}
