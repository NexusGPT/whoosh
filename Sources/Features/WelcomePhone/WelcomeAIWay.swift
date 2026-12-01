import SwiftUI

/// Ruling A1 (lead, 24 Nov; the owner on his iPhone at 11:00): a line of step 7 whose value
/// reads "off" carries its way on, a key on its title line that opens the AI settings' page where it is set. The page opens through the route
/// the app already has (`PhoneRouter.openPart("iphone-settings-ai", argument:)`, as LabelAiPhone.swift:97 opens it). That route pushes on the
/// stack, and the quick start is drawn OVER the stack (WelcomePhoneRoot): so the quick start steps aside while the page is up and comes back
/// on step 7 when the stack is back to its depth before the open. No measure feeds any frame here: the depth is a count of routes.
extension WelcomePhoneFlow {
    /// Main actor (the flow's). Opens the page of `root` over the stack; refused (nothing pushed) leaves the quick start where it was.
    func stepAside(to root: SettingsAIPhoneRoot) {
        guard step == .ai, !aside else { return }
        let router = PhoneRouter.shared
        asideDepth = router.nav.path.count
        aside = true
        if !router.openPart(SettingsAIPhoneState.surface, argument: root.rawValue) || router.nav.path.count <= asideDepth { aside = false }
    }

    /// Main actor (the flow's). The page left the stack: the quick start is back on step 7, its word written again, and the reads start again
    /// off the main thread (the engine may have changed on that page; WelcomeReads.load, round 13).
    func comeBack(_ m: AppModel) {
        guard aside else { return }
        aside = false
        m.surface = WelcomePhoneFeature.surface
        WelcomeReads.shared.load()
    }
}

/// Present only while the quick start stands aside (WelcomePhoneRoot): it watches the stack's depth, so no other view reads the stack.
/// Main actor (a View).
struct WelcomeAsideWatch: View {
    let flow: WelcomePhoneFlow
    let m: AppModel

    var body: some View {
        Color.clear.frame(width: 0, height: 0).accessibilityHidden(true)
            .onChange(of: PhoneRouter.shared.nav.path.count) { _, n in if n <= flow.asideDepth { flow.comeBack(m) } }
    }
}
