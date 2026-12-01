import SwiftUI

/// The iPhone's quick start (screens 1 to 8, 6a, 6b, 8a to 8c of the accepted drawing): the Mac's ten steps on a phone, with screen 6 a
/// WORKING add of a mail account by address and password, and the Mac's code as the second way in. Rows, clicks and the `type` door
/// register here, never in a hub. ax ids follow `iphone-welcome.<region>[.<element>...]` (checks/welcomephone-check.py).
public enum WelcomePhoneFeature: FeatureModule {
    public static let id = "welcomephone"
    static let surface = "iphone-welcome-accounts"
    public static let surfaces: [String] = [surface]

    static var flow: WelcomePhoneFlow { .shared }

    /// The shell's main slot on the phone: the quick start first, the inbox after it. (The Mac's shell claims this slot earlier on a Mac.)
    public static func view(for slot: SurfaceSlot) -> AnyView? {
        #if os(iOS)
        slot == .macMain ? AnyView(WelcomePhoneRoot()) : nil
        #else
        nil
        #endif
    }

    /// The quick start holds the typed code and the keys while it is DRAWN, read from the flow (WelcomePhoneRoot.shows), never from the screen word
    /// alone: another screen's appear can write its own word over the welcome's (round 4: InboxPhoneScreen.swift:60 wrote "iphone-inbox" on every
    /// appear, and the scanner's typed code then had no taker).
    public static func hasFocus(_ m: AppModel) -> Bool { flow.step != .done && WelcomePhoneRoot.shows(m) }

    /// The socket's `type`: on the scanning step a payload as if scanned (a test copy also takes the `fixture:` words). On screen 6 the
    /// text goes to the focused field, which reads the shared buffer (AddAccountModel.text): false passes it on to `AppModel.typed`.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool { hasFocus(m) && flow.typed(text, m) }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] { WelcomePhoneRows.sources() }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        // An act runs only while its control is drawn (flow.controls): the click is the drawn control's, never a shortcut.
        func on(_ c: WelcomeControl, _ act: @escaping (AppModel) -> Void) -> (AppModel) -> Bool {
            { m in guard flow.step != .done, flow.controls.contains(c) else { return false }; act(m); return true }
        }
        let model = { WelcomeAddRunner.shared.model }
        var out: [String: (AppModel) -> Bool] = [
            WelcomeControls.next.ax: on(WelcomeControls.next) { m in _ = flow.next(m) },
            WelcomeControls.back.ax: on(WelcomeControls.back) { _ in _ = flow.back() },
            WelcomeControls.skip.ax: on(WelcomeControls.skip) { _ in _ = flow.skip() },
            WelcomeControls.scan.ax: on(WelcomeControls.scan) { _ in flow.start() },
            WelcomeControls.noMac.ax: on(WelcomeControls.noMac) { _ in flow.noMacYet() },
            WelcomeControls.cancel.ax: on(WelcomeControls.cancel) { _ in _ = flow.back() },
            WelcomeControls.scanAgain.ax: on(WelcomeControls.scanAgain) { _ in flow.start() },
            WelcomeControls.allow.ax: on(WelcomeControls.allow) { m in flow.answerNotify(allow: true, m) },
            WelcomeControls.notNow.ax: on(WelcomeControls.notNow) { m in flow.answerNotify(allow: false, m) },
            WelcomeControls.address.ax: on(WelcomeControls.address) { _ in model().setFocus(.address) },
            WelcomeControls.password.ax: on(WelcomeControls.password) { _ in model().setFocus(.password) },
            WelcomeControls.addContinue.ax: on(WelcomeControls.addContinue) { m in _ = flow.submit(m) },
            WelcomeControls.manual.ax: on(WelcomeControls.manual) { _ in _ = model().toggleManual() },
            WelcomeControls.details.ax: on(WelcomeControls.details) { _ in _ = model().toggleDetails() },
            WelcomeControls.tryField.ax: on(WelcomeControls.tryField) { _ in flow.tryFocused = true },
            WelcomeControls.tryClear.ax: on(WelcomeControls.tryClear) { _ in flow.tryText = "" },
            WelcomeControls.tryDone.ax: on(WelcomeControls.tryDone) { _ in flow.tryFocused = false },
            WelcomeControls.download.ax: on(WelcomeControls.download) { _ in WelcomeAINeeds.download() },
            WelcomeControls.sortingOn.ax: on(WelcomeControls.sortingOn) { _ in WelcomeAINeeds.wayOn("sorting") },
            WelcomeControls.writingKey.ax: on(WelcomeControls.writingKey) { _ in WelcomeAINeeds.wayOn("writing") },
            // The test door for Settings' "Show again" (`iphone-settings.general.quick-start`, the settings part's control) until that part is merged:
            // a test copy replays the quick start from the screen on top. A real phone refuses it.
            "iphone-welcome.test-show-again": { m in
                guard WelcomeTestCopy.on else { return false }
                flow.showAgain(m)
                return true
            },
            // The test door that closes the keyboard (lead, 20 Nov: drawing 6b after a refusal, the keyboard down): the add card resigns its
            // field's focus. Nothing draws it; a real phone refuses it.
            "iphone-welcome.test-keyboard-down": { _ in
                guard WelcomeTestCopy.on, WelcomeAddRunner.shared.editing else { return false }
                WelcomeAddRunner.shared.keyboardDown += 1
                return true
            },
            // The test door: a test copy starts its first launch again (nothing on screen draws it; a real phone refuses it).
            "iphone-welcome.test-restart": { m in
                guard WelcomeTestCopy.on else { return false }
                flow.restartForTest(m)
                return true
            },
        ]
        for f in WelcomeManualFields.ids {
            out["iphone-welcome.add.manual.\(f)"] = { _ in
                guard flow.step == .account, model().manualOpen else { return false }
                model().setFocus(.init(f)); return true
            }
        }
        for (ax, act) in WelcomeAddScreenDoor.clicks() { out[ax] = act }
        for (ax, act) in WelcomeProviderPick.clicks() { out[ax] = act }   // PP1: Change, the sheet's rows, Type my address instead, the close, Google's page (both doors)
        // step 8's pills and their options: each drawn (the options only while their pill is open, WelcomeRepliesRows)
        for c in WelcomeReplies.Choice.allCases {
            out[WelcomeReplies.pillId(c)] = { _ in guard flow.step == .replies else { return false }; flow.toggleChoice(c); return true }
            for o in WelcomeReplies.options(c) {
                out[WelcomeReplies.optionId(c, o.id)] = { _ in
                    guard flow.step == .replies, flow.openChoice == c.rawValue else { return false }
                    flow.pickChoice(c, o.id); return true
                }
            }
        }
        // Test doors for screen 6a while the Mac to iPhone transfer is not built (WelcomeTransfer): registered only on a test copy.
        if WelcomeTestCopy.on {
            out["iphone-welcome.test-transfer-on"] = { _ in WelcomeTransfer.testOpen = true; return true }
            out["iphone-welcome.test-transfer-off"] = { _ in WelcomeTransfer.testOpen = false; return true }
            out["iphone-welcome.test-hold-reads"] = { _ in WelcomeReads.shared.holdForTest(); return true }
            out["iphone-welcome.test-release-reads"] = { _ in WelcomeReads.shared.releaseForTest(); return true }
        }
        return out
    }
}

/// The phone's first window: the quick start until its last step, then the inbox's own root with the veil lifting over it once.
public struct WelcomePhoneRoot: View {
    private let flow = WelcomePhoneFlow.shared
    private let m = AppModel.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    public init() {}

    /// The quick start shows while no account exists and leaves when one does (PhoneRoot.showsWelcome, tested without a screen). Once the
    /// person has started (past step 1), an account added on screen 6 does not end it: steps 7 to 9 follow, as on the Mac. A replay ("Show again")
    /// shows it over a phone that has accounts. A test copy follows the flow alone. Reading `m.counts` redraws this when the core's change stream lands an account.
    private var welcome: Bool {
        _ = m.counts
        return Self.shows(m)
    }

    /// The words the stack under the veil writes for itself (the inbox, its search, Mailboxes): never the screen's word while the quick start is up.
    static let stackWords: Set<String> = ["iphone-inbox", "iphone-search", "iphone-mailboxes"]

    /// The steps drawn over the inbox and its veil (g0.mjs frames 1 and 6: `inbox + veil`, brand.css `.veil{backdrop-filter:blur(7px)}`): the inbox
    /// under them is blurred; the coach steps draw their own ground.
    static func veiled(_ s: WelcomeStep) -> Bool { s == .first || s == .account }

    /// The one rule for "the quick start is on screen": the root draws it and the feature takes the code and the keys by it.
    @MainActor static func shows(_ m: AppModel) -> Bool {
        let flow = WelcomePhoneFlow.shared
        // ruling A1: while the AI settings' page opened from step 7 is up, the quick start stands aside (WelcomeAIWay)
        return !flow.aside && PhoneRoot.showsWelcome(welcomeDone: flow.step == .done, midArrival: flow.step != .first || flow.replaying,
                                      accounts: m.core.accounts().count, testCopy: WelcomeTestCopy.on)
    }

    public var body: some View {
        let showing = welcome
        // The real inbox is always the window's ground: under the veil on screen 1 (g0.mjs frame 1 draws `inbox + veil`), the window itself
        // after the quick start. One instance, so the veil lift uncovers the very inbox it covered. Under the quick start it takes no tap
        // and no accessibility read.
        ZStack {
            InboxPhoneRoot()
                .blur(radius: showing ? WelcomeMetrics.veilBlur : 0)   // under the whole quick start: never sharp while a ground's colour eases
                .allowsHitTesting(PhoneTouchRecord.open("welcome-shown", !showing))
                .accessibilityHidden(showing)
            if flow.aside { WelcomeAsideWatch(flow: flow, m: m) }
            if showing {
                WelcomeStepHost(flow: flow, m: m).transition(.opacity)
            } else if let start = flow.liftStart {
                let id = flow.liftId
                WelcomeLift(start: start, onEnd: { flow.endLift(id) }).id(id)   // mounted for its window only (WelcomeLift ends it)
            }
        }
        .animation(WelcomeCoachContent.motion(reduceMotion), value: flow.step)   // one time and curve for every step change (MOTION_MAX_MS, ease-out)
        // Not showing: the STACK's word (the router: "The stack is the truth"), never the inbox's literal. On a Duo the root is mounted again when
        // the scene moves between the screens; with a mail open, a literal here made the column draw the inbox's keys over the mail (lead, 20 Nov).
        .onAppear { m.surface = showing ? WelcomePhoneFeature.surface : PhoneRouter.shared.nav.surfaceName }
        // the inbox drawn under the quick start writes its own word on appear (InboxPhoneScreen.swift:75): the welcome's word is written after it
        .task { if Self.shows(m) { m.surface = WelcomePhoneFeature.surface }; WelcomeReads.shared.load() }
        // The welcome's word taken back from the stack: WelcomeWordGuard, on the step host. This body never reads the screen word: a read here
        // made every push redraw the stack's parent (round 21).
        // each step on screen writes the welcome's word again, so the word a check reads is the screen's own after a step moved
        .onChange(of: flow.step) { _, s in if s != .done && Self.shows(m) { m.surface = WelcomePhoneFeature.surface } }
    }
}
